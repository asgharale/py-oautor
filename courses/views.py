import json
from datetime import timedelta
from hashlib import sha256
from uuid import NAMESPACE_URL, uuid5

from django.contrib.auth import authenticate, login, logout
from django.core import signing
from django.db import transaction
from django.db.models import Exists, OuterRef
from django.shortcuts import get_object_or_404
from django.http import HttpResponse, JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST
from django.utils import timezone
from rest_framework import generics, serializers, status
from rest_framework.decorators import api_view
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response

from . import ai, persian, tts
from .adaptive import lesson_progress
from .assessment import choose_variables, grade_answer, substitute
from .experiments import assigned_lesson
from .models import Attempt, Course, Enrollment, Lesson, LessonExperiment, StepHelp, TeachingCycle, TutorEvent, TutorTurn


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
    title_fa = serializers.SerializerMethodField()
    has_cycles = serializers.BooleanField(read_only=True)

    class Meta:
        model = Course
        fields = ["slug", "title", "description", "title_fa", "has_cycles"]

    def get_title_fa(self, course):
        return "جبر مقدماتی اوپن‌استکس" if course.title == "OpenStax: Elementary Algebra" else None


class CourseList(generics.ListAPIView):
    serializer_class = CourseSerializer

    def get_queryset(self):
        cycles = TeachingCycle.objects.filter(course=OuterRef("pk"), published=True)
        return Course.objects.filter(enrollments__student=self.request.user).annotate(
            has_cycles=Exists(cycles),
        ).order_by("title", "slug")


class LessonSummarySerializer(serializers.ModelSerializer):
    translation_fa = serializers.SerializerMethodField()

    class Meta:
        model = Lesson
        fields = ["source_id", "title", "topics", "translation_fa"]

    def get_translation_fa(self, lesson):
        return persian.lesson_labels(lesson)


class LessonSerializer(LessonSummarySerializer):
    problems = serializers.SerializerMethodField()
    progress = serializers.SerializerMethodField()
    ai_available = serializers.SerializerMethodField()
    speech_available = serializers.SerializerMethodField()

    class Meta(LessonSummarySerializer.Meta):
        fields = LessonSummarySerializer.Meta.fields + ["problems", "progress", "ai_available", "speech_available", "introduction"]

    def get_ai_available(self, lesson):
        return ai.provider_ready()

    def get_speech_available(self, lesson):
        return (lesson.source_id in persian.LESSONS or lesson.source_id.startswith("author-")) and tts.voice_path() is not None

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
                    "has_help": bool((step.get("hints") or {}).get("DefaultPathway")),
                })
                if lesson.source_id in persian.LESSONS:
                    title, choices = persian.display_step(step)
                    steps[-1]["translation_fa"] = {
                        "title": substitute(title, step_variables),
                        "choices": [substitute(choice, step_variables) for choice in choices],
                    }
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
            if lesson.source_id in persian.LESSONS:
                title, body = persian.display_problem(problem)
                problems[-1]["translation_fa"] = {
                    "title": substitute(title, variables), "body": substitute(body, variables),
                }
        return problems


def problem_version(problem):
    return sha256(json.dumps(problem, sort_keys=True).encode()).hexdigest()


class EnrolledLessons:
    def get_queryset(self):
        return Lesson.objects.filter(
            published=True,
            course__slug=self.kwargs["course_slug"],
            course__enrollments__student=self.request.user,
        )


class LessonList(EnrolledLessons, generics.ListAPIView):
    serializer_class = LessonSummarySerializer

    def get_queryset(self):
        treatment_ids = LessonExperiment.objects.filter(enabled=True).values("treatment_id")
        return super().get_queryset().exclude(pk__in=treatment_ids)


class LessonDetail(EnrolledLessons, generics.RetrieveAPIView):
    serializer_class = LessonSerializer
    lookup_field = "source_id"

    def retrieve(self, request, *args, **kwargs):
        lesson = assigned_lesson(request.user, self.get_object())
        data = self.get_serializer(lesson).data
        TutorEvent.objects.create(student=request.user, lesson=lesson, kind=TutorEvent.Kind.LESSON_OPEN)
        return Response(data)

    def get_serializer_context(self):
        context = super().get_serializer_context()
        field = serializers.IntegerField(min_value=0, max_value=1_000_000)
        context["variant"] = field.run_validation(self.request.query_params.get("variant", "0"))
        return context


class StepRequest(serializers.Serializer):
    variant_token = serializers.CharField(max_length=1024)
    step_id = serializers.CharField(max_length=100)


class AttemptSubmission(StepRequest):
    request_id = serializers.UUIDField()
    answer = serializers.CharField(max_length=200)


class ProblemChanged(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "The problem changed. Reload the lesson."


def resolve_step(request, course_slug, source_id, data):
    enrollment = get_object_or_404(
        Enrollment.objects.select_for_update(), student=request.user, course__slug=course_slug,
    )
    lesson = get_object_or_404(
        Lesson, course=enrollment.course, source_id=source_id, published=True,
    )
    lesson = assigned_lesson(request.user, lesson)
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
        raise ProblemChanged()
    step = next((item for item in problem.get("steps", []) if item["id"] == data["step_id"]), None)
    if step is None:
        raise ValidationError({"step_id": "This step does not exist."})
    seed = f"{request.user.pk}:{lesson.pk}:{variant}"
    variables = choose_variables(problem.get("variabilization"), seed) | choose_variables(
        step.get("variabilization"), seed,
    )
    help_key = {
        "enrollment": enrollment, "lesson": lesson, "problem_id": problem_id,
        "step_id": step["id"], "variant": variant, "version": version,
    }
    return lesson, step, seed, variables, help_key


@api_view(["POST"])
@transaction.atomic
def submit_attempt(request, course_slug, source_id):
    submission = AttemptSubmission(data=request.data)
    submission.is_valid(raise_exception=True)
    data = submission.validated_data
    lesson, step, _, variables, help_key = resolve_step(request, course_slug, source_id, data)
    if not step.get("stepAnswer"):
        raise ValidationError({"step_id": "This step cannot be graded."})
    answers = [substitute(answer, variables) for answer in step["stepAnswer"]]
    fields = {
        "lesson": lesson, "problem_id": help_key["problem_id"], "step_id": step["id"],
        "variant": help_key["variant"], "answer": data["answer"],
    }
    used_help = (
        StepHelp.objects.filter(**help_key).exclude(opened=[]).exists()
        or TutorTurn.objects.filter(**help_key, state=TutorTurn.State.COMPLETE).exists()
    )
    attempt, created = Attempt.objects.get_or_create(
        student=request.user, request_id=data["request_id"],
        defaults=fields | {
            "correct": grade_answer(data["answer"], answers, step.get("answerType"), symbolic=not step.get("choices")),
            "used_help": used_help,
        },
    )
    if any(getattr(attempt, key) != value for key, value in fields.items()):
        return Response({"detail": "This submission ID has already been used."}, status=status.HTTP_409_CONFLICT)
    progress = lesson_progress(request.user, lesson)
    if created:
        TutorEvent.objects.create(
            student=request.user, lesson=lesson, kind=TutorEvent.Kind.ANSWER,
            payload={
                "attempt_id": attempt.pk, "problem_id": attempt.problem_id, "step_id": attempt.step_id,
                "correct": attempt.correct, "used_help": attempt.used_help, "mastery_percent": progress["mastery_percent"],
            },
        )
        if progress["status"] == "mastered":
            TutorEvent.objects.get_or_create(student=request.user, lesson=lesson, kind=TutorEvent.Kind.MASTERY)
    return Response({"correct": attempt.correct, "progress": progress})


class HelpRequest(StepRequest):
    action = serializers.ChoiceField(choices=["list", "start", "open", "answer"])
    hint_id = serializers.CharField(max_length=100, required=False)
    answer = serializers.CharField(max_length=200, required=False)


@api_view(["POST"])
@transaction.atomic
def step_help(request, course_slug, source_id):
    submission = HelpRequest(data=request.data)
    submission.is_valid(raise_exception=True)
    data = submission.validated_data
    _, step, seed, variables, help_key = resolve_step(request, course_slug, source_id, data)
    pathway = (step.get("hints") or {}).get("DefaultPathway") or []
    progress = StepHelp.objects.filter(**help_key).first()
    opened = set(progress.opened if progress else [])
    completed = set(progress.completed if progress else [])
    original_opened, original_completed = opened.copy(), completed.copy()
    correct = None
    action = data["action"]
    hint = None
    if action == "start" and not opened:
        hint = next((item for item in pathway if not item.get("dependencies")), None)
        action = "open"
    elif action in ("open", "answer"):
        hint = next((item for item in pathway if item["id"] == data.get("hint_id")), None)
        if hint is None or not set(hint.get("dependencies") or []) <= completed:
            raise ValidationError({"hint_id": "This hint is unavailable."})
    if hint is not None:
        hint_id = hint["id"]
        if action == "open":
            opened.add(hint_id)
            if hint.get("type") != "scaffold":
                completed.add(hint_id)
        else:
            if hint_id not in opened or hint.get("type") != "scaffold" or "answer" not in data:
                raise ValidationError({"answer": "Open the scaffold before answering."})
            selected = variables | choose_variables(hint.get("variabilization"), seed)
            answers = [substitute(answer, selected) for answer in hint.get("hintAnswer") or []]
            correct = grade_answer(data["answer"], answers, hint.get("answerType"), symbolic=not hint.get("choices"))
            if correct:
                completed.add(hint_id)
        StepHelp.objects.update_or_create(
            **help_key, defaults={"opened": sorted(opened), "completed": sorted(completed)},
        )
        kind = None
        if hint_id in opened - original_opened:
            kind = TutorEvent.Kind.HINT
        elif hint_id in completed - original_completed:
            kind = TutorEvent.Kind.SCAFFOLD
        if kind is not None:
            TutorEvent.objects.create(
                student=request.user, lesson=help_key["lesson"], kind=kind,
                payload={"problem_id": help_key["problem_id"], "step_id": step["id"], "hint_id": hint_id},
            )
    hints = []
    for hint in pathway:
        hint_id = hint["id"]
        item = {
            "id": hint_id, "type": hint.get("type", "hint"), "opened": hint_id in opened,
            "completed": hint_id in completed,
            "available": set(hint.get("dependencies") or []) <= completed,
        }
        if item["opened"]:
            selected = variables | choose_variables(hint.get("variabilization"), seed)
            item.update(
                title=substitute(hint.get("title"), selected),
                text=substitute(hint.get("text"), selected),
                choices=[substitute(choice, selected) for choice in hint.get("choices") or []],
            )
            if help_key["lesson"].source_id in persian.LESSONS or help_key["lesson"].source_id.startswith("author-"):
                translated = persian.display_help(hint)
                if translated is None and help_key["lesson"].source_id.startswith("author-"):
                    translated = (item["title"], item["text"])
                item["translation_fa"] = {
                    "choices": persian.TRANSLATIONS.get(hint_id, {}).get("choices")
                    or [persian.display_choice(choice) for choice in item["choices"]],
                }
                if translated is not None:
                    item["translation_fa"].update(title=translated[0], text=translated[1])
        hints.append(item)
    return Response({"hints": hints, "correct": correct})


class TutorRequest(StepRequest):
    action = serializers.ChoiceField(choices=["history", "starter", "hint", "chat"])
    request_id = serializers.UUIDField(required=False)
    message = serializers.CharField(max_length=1000, required=False)

    def validate(self, data):
        if data["action"] in ("hint", "chat") and not data.get("request_id"):
            raise ValidationError({"request_id": "Provide a request ID."})
        if data["action"] == "chat" and not data.get("message"):
            raise ValidationError({"message": "Enter a message."})
        return data


def recent_tutor_turns(scope, limit):
    turns = TutorTurn.objects.filter(**scope, state=TutorTurn.State.COMPLETE).order_by("-pk")[:limit]
    return list(reversed(list(turns.values("kind", "message", "reply"))))


def unavailable_tutor():
    return Response({"detail": "AI tutor is unavailable."}, status=status.HTTP_503_SERVICE_UNAVAILABLE)


@api_view(["POST"])
def tutor(request, course_slug, source_id):
    submission = TutorRequest(data=request.data)
    submission.is_valid(raise_exception=True)
    data = submission.validated_data
    action = data["action"]
    with transaction.atomic():
        lesson, step, _, variables, scope = resolve_step(request, course_slug, source_id, data)
        if action == "history":
            return Response({"turns": recent_tutor_turns(scope, 12)})
        if action == "starter":
            turns = recent_tutor_turns(scope, 12)
            if turns:
                return Response({"turns": turns})
            # A stable ID prevents reopening a panel from generating duplicate hints.
            request_id = uuid5(NAMESPACE_URL, json.dumps([
                "pyoautor-starter", scope["enrollment"].pk, lesson.pk,
                scope["problem_id"], scope["step_id"], scope["variant"], scope["version"],
            ]))
            action = "hint"
        else:
            request_id = data["request_id"]
        if not ai.provider_ready():
            return unavailable_tutor()
        message = data.get("message", "") if action == "chat" else ""
        enrollment = scope["enrollment"]
        existing = TutorTurn.objects.filter(enrollment=enrollment, request_id=request_id).first()
        if existing:
            if (
                any(getattr(existing, key) != value for key, value in scope.items())
                or existing.kind != action or existing.message != message
            ):
                return Response({"detail": "This submission ID has already been used."}, status=409)
            if existing.state == TutorTurn.State.COMPLETE:
                return Response({"turns": recent_tutor_turns(scope, 12)})
            if existing.state == TutorTurn.State.FAILED:
                return unavailable_tutor()
            return Response({"detail": "The tutor is already answering."}, status=409)

        recent = TutorTurn.objects.filter(enrollment=enrollment)
        if recent.filter(created_at__gte=timezone.now() - timedelta(hours=1)).count() >= 12:
            return Response({"detail": "AI tutor request limit reached."}, status=429)
        if recent.filter(
            state=TutorTurn.State.PENDING, created_at__gte=timezone.now() - timedelta(seconds=45),
        ).exists():
            return Response({"detail": "The tutor is already answering."}, status=409)
        turn = TutorTurn.objects.create(**scope, kind=action, message=message, request_id=request_id)
        history = recent_tutor_turns(scope, 2) if action == "chat" else []
        problem = next(item for item in lesson.problems if item["id"] == scope["problem_id"])
        if lesson.source_id in persian.LESSONS:
            title, body = persian.display_problem(problem)
            prompt, _ = persian.display_step(step)
        else:
            title, body = problem.get("title"), problem.get("body")
            prompt = step.get("stepTitle")
        context = {
            "lesson": persian.lesson_labels(lesson)["topics"][:300],
            "problem": substitute(title, variables)[:300],
            "body": substitute(body, variables)[:1200],
            "step": substitute(prompt, variables)[:1200],
            "step_detail": substitute(step.get("stepBody"), variables)[:800],
            "mastery_percent": lesson_progress(request.user, lesson)["mastery_percent"],
        }

    messages = []
    for previous in history:
        messages.extend([
            {"role": "user", "content": previous["message"] or "یک راهنمایی کوتاه بده."},
            {"role": "assistant", "content": previous["reply"]},
        ])
    try:
        output = ai.reply(context, messages, message or "فقط یک راهنمایی کوتاه برای گام بعد بده.")
    except ai.ProviderUnavailable:
        TutorTurn.objects.filter(pk=turn.pk).update(state=TutorTurn.State.FAILED)
        return unavailable_tutor()

    with transaction.atomic():
        Enrollment.objects.select_for_update().get(pk=enrollment.pk)
        turn.reply = output
        turn.state = TutorTurn.State.COMPLETE
        turn.save(update_fields=["reply", "state"])
        TutorEvent.objects.create(
            student=request.user, lesson=lesson,
            kind=TutorEvent.Kind.AI_HINT if action == "hint" else TutorEvent.Kind.AI_CHAT,
            payload={"turn_id": turn.pk, "problem_id": scope["problem_id"], "step_id": scope["step_id"]},
        )
    return Response({"turns": recent_tutor_turns(scope, 12)})


class SpeechRequest(StepRequest):
    part = serializers.ChoiceField(choices=["intro", "prompt", "hint"])
    hint_id = serializers.CharField(max_length=100, required=False)


@api_view(["POST"])
def lesson_speech(request, course_slug, source_id):
    submission = SpeechRequest(data=request.data)
    submission.is_valid(raise_exception=True)
    data = submission.validated_data
    with transaction.atomic():
        lesson, step, seed, variables, scope = resolve_step(request, course_slug, source_id, data)
        if (lesson.source_id not in persian.LESSONS and not lesson.source_id.startswith("author-")) or tts.voice_path() is None:
            return Response({"detail": "Persian audio is unavailable."}, status=503)
        if data["part"] == "intro":
            text = lesson.introduction or persian.INTRO.get(lesson.source_id) or lesson.topics or lesson.title
        elif data["part"] == "prompt":
            problem = next(item for item in lesson.problems if item["id"] == scope["problem_id"])
            title, body = persian.display_problem(problem)
            prompt, labels = persian.display_step(step)
            options = " گزینه‌ها: " + "؛ ".join(labels) if labels else ""
            text = substitute(" ".join(filter(None, [body or title, prompt, options])), variables)
        else:
            progress = StepHelp.objects.filter(**scope).first()
            hint_id = data.get("hint_id")
            pathway = (step.get("hints") or {}).get("DefaultPathway") or []
            hint = next((item for item in pathway if item["id"] == hint_id), None)
            if not progress or hint_id not in progress.opened or hint is None:
                raise ValidationError({"hint_id": "Open the hint before listening."})
            translated = persian.display_help(hint)
            if translated is None and lesson.source_id.startswith("author-"):
                translated = (hint.get("title"), hint.get("text"))
            if translated is None:
                return Response({"detail": "Persian audio is unavailable."}, status=503)
            selected = variables | choose_variables(hint.get("variabilization"), seed)
            text = substitute(translated[1], selected)
    try:
        audio = tts.synthesize(text)
    except tts.SpeechUnavailable:
        return Response({"detail": "Persian audio is unavailable."}, status=503)
    return HttpResponse(audio, content_type="audio/wav", headers={"Cache-Control": "private, no-store"})
