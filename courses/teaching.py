import csv
import io
from collections import Counter
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.exceptions import ValidationError as ApiValidationError
from rest_framework.response import Response

from .adaptive import DEFAULT_PARAMETERS, update_mastery
from .assessment import grade_answer, normalize
from .models import Enrollment, TeachingCycle, TeachingProgress


PHASES = ("pre", "practice", "post")
DAILY_LIMIT = 3
CSV_FIELDS = ("phase", "skill", "question", "answer", "hint", "grading")
CSV_PHASE_ALIASES = {"پیش‌آزمون": "pre", "تمرین": "practice", "پس‌آزمون": "post"}
CSV_GRADING_ALIASES = {"ریاضی": "arithmetic", "متنی": "string"}


def import_bank(upload):
    if upload.size > 4_000_000:
        raise ValidationError("حجم فایل باید کمتر از ۴ مگابایت باشد.")
    try:
        rows = csv.DictReader(io.StringIO(upload.read().decode("utf-8-sig"), newline=""), strict=True)
        if not rows.fieldnames or set(rows.fieldnames) != set(CSV_FIELDS) or len(rows.fieldnames) != len(CSV_FIELDS):
            raise ValidationError("ستون‌های فایل با الگو یکسان نیستند.")
        bank, seen = [], set()
        counts = {name: Counter() for name in PHASES}
        for row in rows:
            data = {key: (row.get(key) or "").strip() for key in CSV_FIELDS}
            data["phase"] = CSV_PHASE_ALIASES.get(data["phase"], data["phase"])
            data["grading"] = CSV_GRADING_ALIASES.get(data["grading"], data["grading"])
            phase, skill, prompt, answer, hint, grading = (data[key] for key in CSV_FIELDS)
            if (None in row or not skill or not prompt or not answer or len(skill) > 100 or len(prompt) > 1200
                    or len(answer) > 200 or len(hint) > 700 or phase not in PHASES
                    or grading not in ("arithmetic", "string") or normalize(prompt) in seen):
                raise ValidationError(f"ردیف {rows.line_num} نامعتبر یا تکراری است.")
            if len(bank) >= 3000:
                raise ValidationError("بانک هر چرخه حداکثر ۳۰۰۰ سؤال دارد.")
            seen.add(normalize(prompt))
            counts[phase][skill] += 1
            bank.append({"id": len(bank) + 1, **data})
    except (UnicodeError, csv.Error) as error:
        raise ValidationError("فایل CSV را با کدگذاری UTF-8 و بر اساس الگو ذخیره کنید.") from error
    if not bank or counts["pre"] != counts["post"] or set(counts["pre"]) != set(counts["practice"]):
        raise ValidationError("هر مهارت باید تمرین داشته باشد و تعداد سؤال‌های دو آزمون برای آن یکسان باشد.")
    return bank


def current_phase(cycle, now):
    if now < cycle.pretest_at:
        return "waiting"
    if now < cycle.practice_at:
        return "pre"
    if now < cycle.posttest_at:
        return "practice"
    if now < cycle.ends_at:
        return "post"
    return "finished"


def analyze(cycle, responses):
    items = {item["id"]: item for item in cycle.bank}
    skills = {}
    for item in items.values():
        skills.setdefault(item["skill"], {
            "mastery": DEFAULT_PARAMETERS["probMastery"],
            "pre": {"right": 0, "answered": 0, "total": 0},
            "post": {"right": 0, "answered": 0, "total": 0},
            "practice": 0,
        })
        if item["phase"] != "practice":
            skills[item["skill"]][item["phase"]]["total"] += 1
    for response in responses:
        item = items[response["id"]]
        skill = skills[item["skill"]]
        phase = item["phase"]
        if phase != "practice":
            skill[phase]["right"] += response["correct"]
            skill[phase]["answered"] += 1
        else:
            skill["practice"] += 1
        if phase != "post" and not response.get("help"):
            skill["mastery"] = update_mastery(skill["mastery"], response["correct"], DEFAULT_PARAMETERS)
    return skills


def next_item(cycle, phase, responses, skills):
    answered = {entry["id"] for entry in responses}
    options = (item for item in cycle.bank if item["phase"] == phase and item["id"] not in answered)
    if phase == "practice":
        # Do not silently substitute a strong topic when the weak topic runs out.
        weak = {name for name, result in skills.items()
                if result["pre"]["right"] < result["pre"]["answered"]}
        return min(
            (item for item in options if skills[item["skill"]]["mastery"] < .95
             and (not weak or item["skill"] in weak)),
            key=lambda item: skills[item["skill"]]["mastery"], default=None,
        )
    return next(options, None)


def public_state(cycle, responses, now):
    phase = current_phase(cycle, now)
    skills = analyze(cycle, responses)
    item = next_item(cycle, phase, responses, skills)
    today = timezone.localdate(now).isoformat()
    done = sum(entry.get("practice_day") == today for entry in responses)
    daily_complete = phase == "practice" and done >= DAILY_LIMIT and item is not None
    if daily_complete:
        item = None
    pre_complete = all(s["pre"]["answered"] == s["pre"]["total"] for s in skills.values())
    diagnosis = []
    if pre_complete or phase in ("practice", "post", "finished"):
        for name, result in skills.items():
            pre = result["pre"]
            status = "ارزیابی نشده"
            if pre["answered"]:
                status = "نیاز به تمرین" if pre["right"] < pre["answered"] else "پاسخ‌های درست"
            diagnosis.append({"name": name, "right": pre["right"], "answered": pre["answered"], "status": status})
        diagnosis.sort(key=lambda row: row["status"] != "نیاز به تمرین")
    next_at = None
    if phase == "waiting":
        next_at = cycle.pretest_at
    elif phase == "pre" and not item:
        next_at = cycle.practice_at
    elif phase == "practice" and not item:
        next_at = cycle.posttest_at
        if daily_complete:
            tomorrow = timezone.localtime(now).replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
            next_at = min(tomorrow, next_at)
    question = {"id": item["id"], "text": item["question"], "skill": item["skill"]} if item else None
    return {
        "phase": phase, "question": question,
        "diagnosis": diagnosis, "daily_done": done, "daily_limit": DAILY_LIMIT,
        "daily_complete": daily_complete, "next_at": next_at,
        "hint_available": bool(phase == "practice" and item and item["hint"]),
        "completed": sum(skill[phase]["answered"] for skill in skills.values()) if phase in ("pre", "post") else None,
        "total": sum(skill[phase]["total"] for skill in skills.values()) if phase in ("pre", "post") else None,
    }


@api_view(["GET"])
def cycle_list(request, slug):
    enrollment = get_object_or_404(Enrollment, course__slug=slug, student=request.user)
    now = timezone.now()
    cycles = TeachingCycle.objects.filter(course=enrollment.course, published=True).order_by("-pretest_at", "-pk")
    return Response([{"id": cycle.pk, "title": cycle.title, "phase": current_phase(cycle, now)}
                     for cycle in cycles.defer("bank")])


class TeachingAction(serializers.Serializer):
    question = serializers.IntegerField(min_value=1)
    action = serializers.ChoiceField(choices=("hint", "answer"))
    answer = serializers.CharField(required=False, max_length=200)


@api_view(["GET", "POST"])
@transaction.atomic
def cycle_work(request, slug, cycle_id):
    enrollments = Enrollment.objects.select_for_update() if request.method == "POST" else Enrollment.objects
    enrollment = get_object_or_404(enrollments, course__slug=slug, student=request.user)
    cycle = get_object_or_404(TeachingCycle, pk=cycle_id, course=enrollment.course, published=True)
    record = cycle.records.filter(student=request.user).first()
    responses = record.responses if record else []
    now = timezone.now()
    state = public_state(cycle, responses, now)
    phase = state["phase"]
    if request.method == "GET":
        return Response(state)

    action = TeachingAction(data=request.data)
    action.is_valid(raise_exception=True)
    data = action.validated_data
    if not state["question"] or state["question"]["id"] != data["question"]:
        raise ApiValidationError("این سؤال دیگر فعال نیست. صفحه را تازه کنید.")
    item = next(entry for entry in cycle.bank if entry["id"] == data["question"])
    if data["action"] == "hint":
        if phase != "practice" or not item["hint"]:
            raise ApiValidationError("راهنما برای این سؤال در دسترس نیست.")
        # A separate event records that help was shown before the answer.
        if not record:
            record = TeachingProgress.objects.create(cycle=cycle, student=request.user)
        pending = record.hinted
        if item["id"] not in pending:
            pending.append(item["id"])
            record.save(update_fields=["hinted"])
        return Response({"hint": item["hint"]})

    if not data.get("answer"):
        raise ApiValidationError("پاسخ را وارد کنید.")
    correct = grade_answer(data["answer"], [item["answer"]], item["grading"])
    response = {"id": item["id"], "correct": correct, "help": bool(record and item["id"] in record.hinted)}
    if phase == "practice":
        response["practice_day"] = timezone.localdate(now).isoformat()
    responses.append(response)
    if record:
        record.responses = responses
        record.save(update_fields=["responses"])
    else:
        TeachingProgress.objects.create(cycle=cycle, student=request.user, responses=responses)
    state = public_state(cycle, responses, now)
    if phase == "practice":
        state["feedback"] = {"correct": correct, "answer": item["answer"]}
    return Response(state)
