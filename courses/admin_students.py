from collections import defaultdict

from django import forms
from django.contrib import admin, messages
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse

from .adaptive import lesson_progress
from .models import Attempt, Course, Enrollment, Lesson
from .persian import lesson_labels


User = get_user_model()
READ_PERMS = ("auth.view_user", "courses.view_attempt", "courses.view_enrollment")
CREATE_PERMS = ("auth.add_user", "courses.add_enrollment")


class NewStudentForm(UserCreationForm):
    courses = forms.ModelMultipleChoiceField(label="دوره‌ها", queryset=Course.objects.order_by("title"), required=False)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "last_name")


def render(request, name, **context):
    return TemplateResponse(request, f"courses/{name}.html", {
        **admin.site.each_context(request), **context,
    })


def students(request):
    if not request.user.has_perms(READ_PERMS):
        raise PermissionDenied
    term = request.GET.get("q", "").strip()[:150]
    items = User.objects.filter(is_staff=False, is_superuser=False)
    if term:
        items = items.filter(Q(username__icontains=term) | Q(first_name__icontains=term) | Q(last_name__icontains=term))
    page = Paginator(items.order_by("username"), 40).get_page(request.GET.get("page"))
    return render(request, "student_list", title="دانش‌آموزان", page=page, query=term,
                  can_create=request.user.has_perms(CREATE_PERMS))


def create_student(request):
    if not request.user.has_perms(CREATE_PERMS):
        raise PermissionDenied
    form = NewStudentForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                student = form.save()
                Enrollment.objects.bulk_create(Enrollment(student=student, course=course) for course in form.cleaned_data["courses"])
        except IntegrityError:
            form.add_error(None, "حساب ساخته نشد. نام کاربری و دوره‌ها را دوباره بررسی کنید.")
        else:
            messages.success(request, "حساب دانش‌آموز ساخته شد.")
            return redirect("student_report", student.pk) if request.user.has_perms(READ_PERMS) else redirect("admin:index")
    return render(request, "student_create", title="ساخت حساب دانش‌آموز", form=form)


def report(request, student_id):
    if not request.user.has_perms(READ_PERMS):
        raise PermissionDenied
    student = get_object_or_404(User, pk=student_id, is_staff=False, is_superuser=False)
    courses = list(Course.objects.filter(enrollments__student=student).order_by("title"))
    attempts = list(Attempt.objects.filter(student=student).order_by("pk").values(
        "lesson_id", "problem_id", "step_id", "correct", "used_help", "submitted_at",
    ))
    by_lesson = defaultdict(list)
    for attempt in attempts:
        by_lesson[attempt["lesson_id"]].append(attempt)
    topics = []
    for lesson in Lesson.objects.filter(pk__in=by_lesson).select_related("course"):
        steps = {(p["id"], s["id"]): s for p in lesson.problems for s in p.get("steps", [])}
        skill_counts = defaultdict(lambda: [0, 0])
        observed = set()
        rows = by_lesson[lesson.pk]
        for attempt in rows:
            key = attempt["problem_id"], attempt["step_id"]
            if key in observed:
                continue
            observed.add(key)
            if attempt["used_help"] or key not in steps:
                continue
            for skill in set(steps[key].get("knowledgeComponents") or []):
                skill_counts[skill][0] += 1
                skill_counts[skill][1] += attempt["correct"]
        progress = lesson_progress(student, lesson)
        skills = []
        for skill, (total, correct) in sorted(skill_counts.items()):
            ratio = correct / total
            label = "دادهٔ ناکافی" if total < 3 else (
                "نقطهٔ قوت" if ratio >= .8 else "نیازمند تمرین" if ratio < .6 else "در حال پیشرفت"
            )
            mastery = progress["mastery"].get(skill)
            skills.append({"name": skill.replace("_", " "), "label": label, "total": total, "right": correct,
                           "mastery": round(mastery * 100) if mastery is not None else None})
        localized = lesson_labels(lesson)
        topics.append({"title": localized["title"], "topic": localized["topics"],
                       "course": lesson.course.title, "count": len(rows), "right": sum(a["correct"] for a in rows),
                       "helped": sum(a["used_help"] for a in rows), "mastery": progress["mastery_percent"], "skills": skills})
    return render(request, "student_report", title="تحلیل عملکرد دانش‌آموز", student=student, courses=courses,
                  topics=topics, attempts=len(attempts), correct=sum(a["correct"] for a in attempts),
                  helped=sum(a["used_help"] for a in attempts))
