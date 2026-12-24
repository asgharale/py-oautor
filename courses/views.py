import json

from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST
from rest_framework import generics, serializers

from .models import Course, Lesson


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

    class Meta(LessonSummarySerializer.Meta):
        fields = LessonSummarySerializer.Meta.fields + ["problems"]

    def get_problems(self, lesson):
        return [
            {
                "id": problem["id"],
                "title": problem.get("title", ""),
                "body": problem.get("body", ""),
                "source": problem.get("oer", ""),
                "license": problem.get("license", ""),
                "steps": [
                    {
                        "id": step["id"],
                        "title": step.get("stepTitle", ""),
                        "body": step.get("stepBody", ""),
                        "type": step.get("problemType", ""),
                        "choices": step.get("choices") or [],
                    }
                    for step in problem.get("steps", [])
                ],
            }
            for problem in lesson.problems
        ]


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
