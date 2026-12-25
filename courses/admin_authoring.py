from uuid import uuid4

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Max, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.html import format_html
from unfold.admin import ModelAdmin

from . import ai, persian
from .authoring import (
    GenerationForm, LessonBatchForm, QuestionForm, edit_question, generate_lessons, generate_questions,
    initial_question, remove_unused_skills,
)
from .models import Course, Lesson, LessonExperiment, QuestionDraft
from .views import problem_version


class LessonForm(forms.ModelForm):
    class Meta:
        model = Lesson
        fields = ("course", "title", "topics", "persian_title", "persian_topics", "introduction", "position", "published")
        labels = {"course": "دوره", "title": "عنوان", "topics": "موضوع", "position": "ترتیب"}

    def clean_published(self):
        published = self.cleaned_data["published"]
        if not published and self.instance.pk and LessonExperiment.objects.filter(enabled=True).filter(
            Q(control=self.instance) | Q(treatment=self.instance)
        ).exists():
            raise forms.ValidationError("ابتدا آزمایش فعال این درس را غیرفعال کنید.")
        return published


class LessonAdmin(ModelAdmin):
    form = LessonForm
    list_display = ("title", "course", "position", "published", "question_link")
    list_filter = ("course", "published")
    search_fields = ("title", "source_id", "topics")
    list_select_related = ("course",)
    readonly_fields = ("question_link",)
    fields = (*LessonForm.Meta.fields, "question_link")
    change_list_template = "courses/lesson_changelist.html"

    def get_changeform_initial_data(self, request):
        return super().get_changeform_initial_data(request) | {"published": False}

    def save_model(self, request, obj, form, change):
        if change:
            # Question operations update these JSON fields independently.
            obj.save(update_fields=LessonForm.Meta.fields)
        else:
            obj.source_id = "author-" + uuid4().hex
            super().save_model(request, obj, form, change)

    @admin.display(description="تمرین‌ها")
    def question_link(self, lesson):
        if not lesson or not lesson.pk:
            return "ابتدا درس را ذخیره کنید."
        return format_html('<a href="{}">مدیریت تمرین‌ها ({})</a>',
                           reverse("admin:lesson_questions", args=[lesson.pk]), len(lesson.problems))

    def get_urls(self):
        return [
            path("generate/", self.admin_site.admin_view(self.generate_batch), name="lesson_generate_batch"),
            path("<int:lesson_id>/questions/", self.admin_site.admin_view(self.questions), name="lesson_questions"),
            path("<int:lesson_id>/questions/add/", self.admin_site.admin_view(self.editor), name="lesson_question_add"),
            path("<int:lesson_id>/questions/<slug:problem_id>/delete/", self.admin_site.admin_view(self.remove), name="lesson_question_delete"),
            path("<int:lesson_id>/questions/<slug:problem_id>/<slug:step_id>/", self.admin_site.admin_view(self.editor), name="lesson_question_edit"),
            path("<int:lesson_id>/drafts/<int:draft_id>/", self.admin_site.admin_view(self.editor), name="lesson_draft_review"),
            path("<int:lesson_id>/drafts/<int:draft_id>/delete/", self.admin_site.admin_view(self.remove), name="lesson_draft_delete"),
        ] + super().get_urls()

    def generate_batch(self, request):
        if not self.has_add_permission(request) or not self.has_change_permission(request):
            raise PermissionDenied
        form = LessonBatchForm(request.POST if request.method == "POST" else None)
        created = []
        if request.method == "POST" and form.is_valid():
            fields = form.cleaned_data
            try:
                batch = generate_lessons(fields["topic"], fields["lessons"], fields["count"])
            except ai.ProviderUnavailable:
                form.add_error(None, "پیش‌نویس ساخته نشد. اتصال هوش مصنوعی را بررسی کنید یا تعداد کمتری درخواست کنید.")
            else:
                with transaction.atomic():
                    course = get_object_or_404(Course.objects.select_for_update(), pk=fields["course"].pk)
                    position = course.lessons.aggregate(last=Max("position"))["last"] or 0
                    for offset, entry in enumerate(batch, 1):
                        lesson = Lesson.objects.create(
                            course=course, position=position + offset, source_id="author-" + uuid4().hex,
                            title=entry["title"], published=False,
                        )
                        QuestionDraft.objects.bulk_create(
                            QuestionDraft(lesson=lesson, content=draft) for draft in entry["questions"]
                        )
                        created.append(lesson)
                messages.success(request, "درس‌ها و سؤال‌های پیش‌نویس ساخته شدند.")
                return redirect("admin:lesson_questions", created[0].pk) if len(created) == 1 else redirect(
                    "admin:courses_lesson_changelist"
                )
        return TemplateResponse(request, "courses/lesson_batch.html", {
            **self.admin_site.each_context(request), "title": "ساخت درس و سؤال با هوش مصنوعی",
            "form": form, "ai_ready": ai.provider_ready(),
        })

    def lesson_for(self, request, lesson_id, *, edit=False, lock=False):
        queryset = self.get_queryset(request)
        if lock:
            queryset = queryset.select_for_update(of=("self",))
        lesson = get_object_or_404(queryset, pk=lesson_id)
        allowed = self.has_change_permission(request, lesson) if edit else self.has_view_or_change_permission(request, lesson)
        if not allowed:
            raise PermissionDenied
        return lesson

    def render(self, request, template, lesson, **context):
        return TemplateResponse(request, f"courses/{template}.html", {
            **self.admin_site.each_context(request), "lesson": lesson,
            "question_url": reverse("admin:lesson_questions", args=[lesson.pk]), **context,
        })

    def questions(self, request, lesson_id):
        lesson = self.lesson_for(request, lesson_id, edit=request.method == "POST")
        form = GenerationForm(request.POST or None)
        if request.method == "POST" and form.is_valid():
            try:
                drafts = generate_questions(form.cleaned_data["topic"], form.cleaned_data["count"])
            except ai.ProviderUnavailable:
                form.add_error(None, "پیش‌نویس ساخته نشد. اتصال معلم هوش مصنوعی را بررسی کنید یا تعداد کمتری درخواست کنید.")
            else:
                with transaction.atomic():
                    lesson = self.lesson_for(request, lesson_id, edit=True, lock=True)
                    QuestionDraft.objects.bulk_create(QuestionDraft(lesson=lesson, content=draft) for draft in drafts)
                messages.success(request, "پیش‌نویس‌ها ذخیره شدند. هر سؤال را بازبینی و جداگانه منتشر کنید.")
                return redirect("admin:lesson_questions", lesson_id)
        rows = [(p, persian.display_problem(p)[0] or p["id"]) for p in lesson.problems]
        return self.render(request, "question_list", lesson, title="مدیریت تمرین‌ها", rows=rows,
                           drafts=lesson.question_drafts.order_by("-pk"), generation=form,
                           can_edit=self.has_change_permission(request, lesson), ai_ready=ai.provider_ready())

    @transaction.atomic
    def editor(self, request, lesson_id, problem_id=None, step_id=None, draft_id=None):
        posting = request.method == "POST"
        lesson = self.lesson_for(request, lesson_id, edit=True, lock=posting)
        problem = next((p for p in lesson.problems if p["id"] == problem_id), None)
        step = next((s for s in (problem or {}).get("steps", []) if s["id"] == step_id), None)
        if problem_id and step is None:
            raise Http404
        draft = get_object_or_404(lesson.question_drafts, pk=draft_id) if draft_id else None
        initial = initial_question(problem, step) | {"version": problem_version(problem)} if step else (
            draft.content | {"version": problem_version(draft.content)} if draft else {"grading": "arithmetic"}
        )
        form = QuestionForm(request.POST if posting else None, initial=initial)
        if posting and form.is_valid():
            if (step or draft) and form.cleaned_data["version"] != initial["version"]:
                form.add_error(None, "تمرین تغییر کرده است. برای دیدن نسخهٔ تازه صفحه را دوباره باز کنید.")
            elif draft and "save_draft" in request.POST:
                fields = {key: "\n".join(value) if isinstance(value, list) else value
                          for key, value in form.cleaned_data.items() if key != "version"}
                draft.content = draft.content | fields
                draft.save(update_fields=["content"])
                messages.success(request, "پیش‌نویس ذخیره شد.")
                return redirect("admin:lesson_draft_review", lesson_id, draft.pk)
            elif draft and "publish" not in request.POST:
                form.add_error(None, "برای افزودن پیش‌نویس به درس، دکمهٔ تأیید را بزنید.")
            elif edit_question(lesson, problem, step, form):
                lesson.save(update_fields=["problems", "learning_objectives"])
                if draft:
                    draft.delete()
                messages.success(request, "تمرین ذخیره شد.")
                return redirect("admin:lesson_questions", lesson_id)
        return self.render(request, "question_edit", lesson, title="بازبینی تمرین" if draft else "ویرایش تمرین",
                           form=form, draft=draft)

    @transaction.atomic
    def remove(self, request, lesson_id, problem_id=None, draft_id=None):
        posting = request.method == "POST"
        lesson = self.lesson_for(request, lesson_id, edit=True, lock=posting)
        draft = get_object_or_404(lesson.question_drafts, pk=draft_id) if draft_id else None
        problem = next((p for p in lesson.problems if p["id"] == problem_id), None)
        if draft is None and problem is None:
            raise Http404
        if posting:
            if draft:
                draft.delete()
            else:
                lesson.problems = [p for p in lesson.problems if p["id"] != problem_id]
                remove_unused_skills(lesson, (skill for step in problem.get("steps", [])
                                              for skill in step.get("knowledgeComponents") or []))
                lesson.save(update_fields=["problems", "learning_objectives"])
            messages.success(request, "حذف شد.")
            return redirect("admin:lesson_questions", lesson_id)
        return self.render(request, "question_delete", lesson, title="تأیید حذف",
                           item_title=draft.content["title"] if draft else persian.display_problem(problem)[0])
