import csv
import json
from urllib.parse import urlencode

from django.contrib import admin
from django.db.models import Count, Q
from django.http import HttpResponse
from django.utils import timezone

from .adaptive import lesson_progress
from .models import Course, Enrollment, ExperimentAssignment, Lesson, LessonExperiment, TutorEvent


admin.site.site_header = "مدیریت پایوتور"
admin.site.site_title = "پایوتور"
admin.site.index_title = "مدیریت آموزش"
admin.site.index_template = "courses/admin_home.html"


def export_csv(name, headings, rows):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{name}.csv"'
    response.write("\ufeff")
    writer = csv.writer(response)
    writer.writerow(headings)
    for row in rows:
        writer.writerow([
            "'" + value if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")) else value
            for value in row
        ])
    return response


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    search_fields = ("title", "slug")


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ("title", "course", "position")
    list_filter = ("course",)
    search_fields = ("title", "source_id")
    list_select_related = ("course",)


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("student", "course")
    list_filter = ("course",)
    search_fields = ("student__username", "course__title")
    list_select_related = ("student", "course")
    actions = ("export_progress",)

    @admin.action(description="خروجی CSV پیشرفت دانش‌آموزان", permissions=["view"])
    def export_progress(self, request, queryset):
        enrollments = queryset.select_related("student", "course").prefetch_related("course__lessons")

        def rows():
            for enrollment in enrollments:
                for lesson in enrollment.course.lessons.all():
                    progress = lesson_progress(enrollment.student, lesson)
                    status = {"learning": "در حال تمرین", "mastered": "تسلط یافته", "exhausted": "تمرین‌ها پایان یافته"}
                    yield (
                        enrollment.student.get_username(), enrollment.course.title, lesson.title,
                        progress["mastery_percent"], status[progress["status"]],
                    )

        return export_csv("student-progress", ("دانش‌آموز", "دوره", "درس", "درصد تسلط", "وضعیت"), rows())


@admin.register(LessonExperiment)
class LessonExperimentAdmin(admin.ModelAdmin):
    list_display = ("name", "enabled", "treatment_percent", "group_a", "group_b")
    list_filter = ("enabled",)
    autocomplete_fields = ("control", "treatment")
    readonly_fields = ("lesson_link",)

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            count_a=Count("assignments", filter=Q(assignments__treatment=False)),
            count_b=Count("assignments", filter=Q(assignments__treatment=True)),
        )

    @admin.display(description="تعداد گروه A")
    def group_a(self, experiment):
        return experiment.count_a

    @admin.display(description="تعداد گروه B")
    def group_b(self, experiment):
        return experiment.count_b

    @admin.display(description="پیوند مشترک درس")
    def lesson_link(self, experiment):
        if experiment and experiment.control_id:
            return "/?" + urlencode({"course": experiment.control.course.slug, "lesson": experiment.control.source_id})
        return "—"


class EventReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ExperimentAssignment)
class ExperimentAssignmentAdmin(EventReadOnlyAdmin):
    list_display = ("experiment", "student", "branch", "assigned_at")
    list_filter = ("experiment", "treatment")
    list_select_related = ("experiment", "student")
    search_fields = ("student__username",)

    @admin.display(description="گروه")
    def branch(self, assignment):
        return "B" if assignment.treatment else "A"


@admin.register(TutorEvent)
class TutorEventAdmin(EventReadOnlyAdmin):
    list_display = ("recorded_at", "student", "lesson", "kind")
    list_filter = ("kind", "lesson__course")
    list_select_related = ("student", "lesson")
    search_fields = ("student__username", "lesson__title")
    date_hierarchy = "recorded_at"
    actions = ("export_events",)

    @admin.action(description="خروجی CSV رویدادهای انتخاب‌شده", permissions=["view"])
    def export_events(self, request, queryset):
        rows = (
            (timezone.localtime(event.recorded_at).isoformat(), event.student.get_username(),
             event.lesson.title, event.get_kind_display(), json.dumps(event.payload, ensure_ascii=False))
            for event in queryset.select_related("student", "lesson").iterator()
        )
        return export_csv("tutor-events", ("زمان", "دانش‌آموز", "درس", "رویداد", "جزئیات"), rows)
