import json
from hashlib import sha256

from django.contrib.auth import authenticate, login, logout
from django.core import signing
from django.shortcuts import get_object_or_404
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST
from rest_framework import generics, serializers, status
from rest_framework.decorators import api_view
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .adaptive import lesson_progress
from .assessment import choose_variables, grade_answer, substitute
from .models import Attempt, Course, Lesson


def session_response(request):
    username = request.user.get_username() if request.user.is_authenticated else None
    return JsonResponse({"username": username, "csrfToken": get_token(request)})


@require_GET
@never_cache
def session(request):
    return session_response(request)


@require_POST
@csrf_protect
@never_cache
def sign_in(request):
    try:
        credentials = json.loads(request.body)
    except (ValueError, UnicodeError):
        credentials = None
    if not isinstance(credentials, dict) or not all(
        isinstance(credentials.get(field), str) and credentials[field]
        for field in ("username", "password")
    ):
        return JsonResponse({"detail": "Enter a username and password."}, status=400)
    user = authenticate(request, username=credentials["username"], password=credentials["password"])
    if user is None:
        return JsonResponse({"detail": "Invalid username or password."}, status=401)
    login(request, user)
    return session_response(request)


@require_POST
@csrf_protect
@never_cache
def sign_out(request):
    logout(request)
    return session_response(request)


class CourseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Course
        fields = ["slug", "title", "description"]


class CourseList(generics.ListAPIView):
    serializer_class = CourseSerializer

    def get_queryset(self):
        return Course.objects.filter(enrollments__student=self.request.user).order_by("title", "slug")


class LessonSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Lesson
        fields = ["source_id", "title", "topics"]


class LessonSerializer(LessonSummarySerializer):
    problems = serializers.SerializerMethodField()
    progress = serializers.SerializerMethodField()

    class Meta(LessonSummarySerializer.Meta):
        fields = LessonSummarySerializer.Meta.fields + ["problems", "progress"]

    def get_progress(self, lesson):
        return lesson_progress(self.context["request"].user, lesson)

    def get_problems(self, lesson):
        student = self.context["request"].user
        variant = self.context["variant"]
        seed = f"{student.pk}:{lesson.pk}:{variant}"
        problems = []
        for problem in lesson.problems:
            variables = choose_variables(problem.get("variabilization"), seed)
            steps = []
            for step in problem.get("steps", []):
                step_variables = variables | choose_variables(step.get("variabilization"), seed)
                steps.append({
                    "id": step["id"],
                    "title": substitute(step.get("stepTitle"), step_variables),
                    "body": substitute(step.get("stepBody"), step_variables),
                    "type": step.get("problemType", ""),
                    "choices": [substitute(choice, step_variables) for choice in step.get("choices") or []],
                    "gradable": bool(step.get("stepAnswer")),
                })
            problems.append({
                "id": problem["id"],
                "title": substitute(problem.get("title"), variables),
                "body": substitute(problem.get("body"), variables),
                "source": problem.get("oer", ""),
                "license": problem.get("license", ""),
                "has_variants": any(
                    len(values) > 1 for item in [problem, *problem.get("steps", [])]
                    for values in (item.get("variabilization") or {}).values()
                ),
                "variant_token": signing.dumps(
                    [student.pk, lesson.pk, problem["id"], variant, problem_version(problem)],
                    salt="lesson-variant",
                ),
                "steps": steps,
            })
        return problems


def problem_version(problem):
    return sha256(json.dumps(problem, sort_keys=True).encode()).hexdigest()


class EnrolledLessons:
    def get_queryset(self):
        return Lesson.objects.filter(
            course__slug=self.kwargs["course_slug"],
            course__enrollments__student=self.request.user,
        )


class LessonList(EnrolledLessons, generics.ListAPIView):
    serializer_class = LessonSummarySerializer


class LessonDetail(EnrolledLessons, generics.RetrieveAPIView):
    serializer_class = LessonSerializer
    lookup_field = "source_id"

    def get_serializer_context(self):
        context = super().get_serializer_context()
        field = serializers.IntegerField(min_value=0, max_value=1_000_000)
        context["variant"] = field.run_validation(self.request.query_params.get("variant", "0"))
        return context


class AttemptSubmission(serializers.Serializer):
    request_id = serializers.UUIDField()
    variant_token = serializers.CharField(max_length=1024)
    step_id = serializers.CharField(max_length=100)
    answer = serializers.CharField(max_length=200)


@api_view(["POST"])
def submit_attempt(request, course_slug, source_id):
    lesson = get_object_or_404(
        Lesson, course__slug=course_slug, source_id=source_id,
        course__enrollments__student=request.user,
    )
    submission = AttemptSubmission(data=request.data)
    submission.is_valid(raise_exception=True)
    data = submission.validated_data
    try:
        student_id, lesson_id, problem_id, variant, version = signing.loads(
            data["variant_token"], salt="lesson-variant",
        )
    except signing.BadSignature as error:
        raise ValidationError({"variant_token": "Load the problem again before answering."}) from error
    if student_id != request.user.pk or lesson_id != lesson.pk:
        raise ValidationError({"variant_token": "This variant does not belong to your lesson."})
    problem = next((item for item in lesson.problems if item["id"] == problem_id), None)
    if problem is None or problem_version(problem) != version:
        return Response({"detail": "The problem changed. Reload the lesson."}, status=status.HTTP_409_CONFLICT)
    step = next((item for item in problem.get("steps", []) if item["id"] == data["step_id"]), None)
    if step is None or not step.get("stepAnswer"):
        raise ValidationError({"step_id": "This step cannot be graded."})
    seed = f"{request.user.pk}:{lesson.pk}:{variant}"
    variables = choose_variables(problem.get("variabilization"), seed) | choose_variables(
        step.get("variabilization"), seed,
    )
    answers = [substitute(answer, variables) for answer in step["stepAnswer"]]
    fields = {
        "lesson": lesson, "problem_id": problem_id, "step_id": step["id"],
        "variant": variant, "answer": data["answer"],
    }
    attempt, _ = Attempt.objects.get_or_create(
        student=request.user, request_id=data["request_id"],
        defaults=fields | {"correct": grade_answer(data["answer"], answers, step.get("answerType"))},
    )
    if any(getattr(attempt, key) != value for key, value in fields.items()):
        return Response({"detail": "This submission ID has already been used."}, status=status.HTTP_409_CONFLICT)
    return Response({"correct": attempt.correct, "progress": lesson_progress(request.user, lesson)})
