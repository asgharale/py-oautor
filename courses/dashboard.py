from datetime import datetime, time, timedelta

from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.template.response import TemplateResponse
from django.utils import timezone

from .models import Attempt, Course, Enrollment, TutorEvent
from .persian import DIGITS


def fa(value):
    return str(value).translate(DIGITS)


def dashboard(request):
    if not request.user.has_perms(["courses.view_attempt", "courses.view_tutorevent",
                                   "courses.view_enrollment", "courses.view_course"]):
        raise PermissionDenied

    days = 30 if request.GET.get("days") == "30" else 7
    today = timezone.localdate()
    first = today - timedelta(days=days - 1)
    start = timezone.make_aware(datetime.combine(first, time.min))
    courses = list(Course.objects.order_by("title"))
    selected = next((c for c in courses if c.slug == request.GET.get("course")), None)
    students = Q(student__is_active=True, student__is_staff=False)
    attempts = Attempt.objects.filter(students, submitted_at__gte=start)
    events = TutorEvent.objects.filter(students, recorded_at__gte=start)
    enrollments = Enrollment.objects.filter(students)
    if selected:
        attempts = attempts.filter(lesson__course=selected)
        events = events.filter(lesson__course=selected)
        enrollments = enrollments.filter(course=selected)

    counts = dict(total=Count("pk"), right=Count("pk", filter=Q(correct=True)))
    rows = attempts.annotate(day=TruncDate("submitted_at")).values("day").annotate(**counts)
    daily = {r["day"]: r for r in rows}
    peak = max((r["total"] for r in daily.values()), default=1)
    total = sum(r["total"] for r in daily.values())
    right = sum(r["right"] for r in daily.values())
    chart = []
    for offset in range(days):
        day = first + timedelta(days=offset)
        row = daily.get(day, {"total": 0, "right": 0})
        wrong = row["total"] - row["right"]
        chart.append({
            "date": fa(day.strftime("%m/%d")), "total": fa(row["total"]),
            "right": fa(row["right"]), "wrong": fa(wrong),
            "good_height": round(100 * row["right"] / peak),
            "bad_height": round(100 * wrong / peak),
        })

    issues = attempts.values("lesson__title", "lesson__course__title", "problem_id").annotate(
        errors=Count("pk", filter=Q(correct=False)), submissions=Count("pk"),
    ).filter(errors__gt=0).order_by("-errors", "problem_id")[:6]
    for row in issues:
        code = row["problem_id"]
        row["label"] = fa(code.removeprefix("a53b893whole"))
        row["ratio"] = round(100 * row["errors"] / row["submissions"])
        row["summary"] = f'{fa(row["errors"])} خطا از {fa(row["submissions"])} پاسخ'

    metrics = [
        ("دانش‌آموزان ثبت‌نام‌شده", enrollments.values("student").distinct().count()),
        ("دانش‌آموزان پاسخ‌دهنده", attempts.values("student").distinct().count()),
        ("پاسخ‌های ثبت‌شده", total),
        ("درصد پاسخ درست", f"{round(100 * right / total)}٪" if total else "—"),
        ("راهنمایی‌های بازشده", events.filter(kind=TutorEvent.Kind.HINT).count()),
        ("موارد رسیدن به تسلط در درس", events.filter(kind=TutorEvent.Kind.MASTERY).count()),
    ]
    return TemplateResponse(request, "courses/dashboard.html", {
        **admin.site.each_context(request), "title": "گزارش یادگیری",
        "courses": courses, "selected": selected, "days": days, "chart": chart,
        "metrics": [(label, fa(value)) for label, value in metrics],
        "issues": issues, "total": total, "right": fa(right), "wrong": fa(total - right),
    })
