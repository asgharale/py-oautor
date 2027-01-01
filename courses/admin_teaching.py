import csv
from collections import Counter
from datetime import timedelta

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html
from unfold.admin import ModelAdmin

from .models import TeachingCycle
from .sequences import sequence_csv
from .teaching import CSV_FIELDS, CSV_PHASE_ALIASES, analyze, current_phase, import_bank, needs_practice, public_state


PHASE_LABELS = {
    "individual": "پیش‌آزمون و تمرین فردی",
    "waiting": "در انتظار پیش‌آزمون", "pre": "پیش‌آزمون", "practice": "تمرین شخصی",
    "post": "پس‌آزمون", "finished": "پایان‌یافته",
}


class BankForm(forms.Form):
    bank = forms.FileField(label="فایل سؤال‌ها", widget=forms.ClearableFileInput(attrs={"accept": ".csv,text/csv"}))


@admin.register(TeachingCycle)
class TeachingCycleAdmin(ModelAdmin):
    fields = ("course", "title", "pretest_at", "practice_at", "posttest_at", "ends_at", "tools")
    list_display = ("title", "course", "stage", "tools")
    list_filter = ("published", "course")
    list_select_related = ("course",)
    actions = None

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        instructions = {
            "course": "دوره‌ای را انتخاب کنید که دانش‌آموزان کلاس در آن ثبت‌نام شده‌اند.",
            "practice_at": "خالی بگذارید تا هر دانش‌آموز بلافاصله بعد از پیش‌آزمون تمرین کند. با تعیین زمان، پیش‌آزمون برای همه در همان ساعت بسته و تمرین آغاز می‌شود.",
            "posttest_at": "در این زمان تمرین بسته می‌شود و آزمون دوم شروع می‌شود.",
        }
        for field, instruction in instructions.items():
            if field in form.base_fields:
                form.base_fields[field].help_text = instruction
        return form

    def get_readonly_fields(self, request, obj=None):
        return self.fields if obj and obj.published else ("tools",)

    def has_delete_permission(self, request, obj=None):
        return super().has_delete_permission(request, obj) and not (obj and obj.published)

    def get_changeform_initial_data(self, request):
        tomorrow = timezone.localtime().replace(hour=8, minute=0, second=0, microsecond=0) + timedelta(days=1)
        return super().get_changeform_initial_data(request) | {
            "pretest_at": tomorrow,
            "posttest_at": tomorrow + timedelta(days=7), "ends_at": tomorrow + timedelta(days=8),
        }

    def response_add(self, request, obj, post_url_continue=None):
        if "_save" in request.POST and "_popup" not in request.POST:
            messages.success(request, "چرخه ذخیره شد. حالا فایل سؤال‌ها را وارد کنید.")
            return redirect("admin:teaching_workspace", obj.pk)
        return super().response_add(request, obj, post_url_continue)

    @admin.display(description="مرحله")
    def stage(self, obj):
        return PHASE_LABELS[current_phase(obj, timezone.now())] if obj.published else "پیش‌نویس"

    @admin.display(description="بانک سؤال و گزارش")
    def tools(self, obj):
        if not obj or not obj.pk:
            return "ابتدا چرخه را ذخیره کنید."
        return format_html('<a href="{}">{}</a>', reverse("admin:teaching_workspace", args=[obj.pk]),
                           "دیدن گزارش" if obj.published else "ادامهٔ آماده‌سازی")

    def get_urls(self):
        return [
            path("template/", self.admin_site.admin_view(self.template), name="teaching_template"),
            path("sequences/", self.admin_site.admin_view(self.sequences), name="teaching_sequences"),
            path("<int:pk>/workspace/", self.admin_site.admin_view(self.workspace), name="teaching_workspace"),
        ] + super().get_urls()

    def sequences(self, request):
        if not self.has_view_or_change_permission(request):
            raise PermissionDenied
        response = HttpResponse(sequence_csv(), content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="royesh-sequences.csv"'
        return response

    def template(self, request):
        if not self.has_view_or_change_permission(request):
            raise PermissionDenied
        response = HttpResponse("\ufeff", content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="royesh-teaching-bank.csv"'
        writer = csv.writer(response)
        writer.writerow(CSV_FIELDS)
        examples = [
            ["pre", "اختلاف مشترک", "در دنبالهٔ ۲، ۵، ۸ اختلاف مشترک چند است؟", "3", "", "arithmetic"],
            ["pre", "اختلاف مشترک", "در دنبالهٔ ۱۱، ۹، ۷ اختلاف مشترک چند است؟", "-2", "", "arithmetic"],
            ["pre", "نسبت مشترک", "نسبت مشترک دنبالهٔ ۲، ۶، ۱۸ را پیدا کنید.", "3", "", "arithmetic"],
            ["pre", "نسبت مشترک", "نسبت مشترک دنبالهٔ ۱۶، ۸، ۴ را پیدا کنید.", "1/2", "", "arithmetic"],
            ["practice", "اختلاف مشترک", "در دنبالهٔ ۷، ۱۲، ۱۷ اختلاف مشترک چند است؟", "5",
             "جملهٔ اول را از جملهٔ دوم کم کنید.", "arithmetic"],
            ["practice", "اختلاف مشترک", "در دنبالهٔ ۲۰، ۱۴، ۸ اختلاف مشترک چند است؟", "-6",
             "ترتیب تفریق بر علامت جواب اثر دارد.", "arithmetic"],
            ["practice", "نسبت مشترک", "نسبت مشترک دنبالهٔ ۳، ۱۲، ۴۸ را پیدا کنید.", "4",
             "جملهٔ دوم را بر جملهٔ اول تقسیم کنید.", "arithmetic"],
            ["practice", "نسبت مشترک", "نسبت مشترک دنبالهٔ ۲۷، ۹، ۳ را پیدا کنید.", "1/3",
             "با کوچک شدن جمله‌ها، انتظار چه نسبتی دارید؟", "arithmetic"],
            ["post", "اختلاف مشترک", "در دنبالهٔ ۱۰، ۱۴، ۱۸ اختلاف مشترک چند است؟", "4", "", "arithmetic"],
            ["post", "اختلاف مشترک", "در دنبالهٔ ۱۹، ۱۶، ۱۳ اختلاف مشترک چند است؟", "-3", "", "arithmetic"],
            ["post", "نسبت مشترک", "نسبت مشترک دنبالهٔ ۴، ۲۰، ۱۰۰ را پیدا کنید.", "5", "", "arithmetic"],
            ["post", "نسبت مشترک", "نسبت مشترک دنبالهٔ ۲۵، ۵، ۱ را پیدا کنید.", "1/5", "", "arithmetic"],
        ]
        phase_names = {code: label for label, code in CSV_PHASE_ALIASES.items()}
        writer.writerows([phase_names[phase], skill, question, answer, hint, "ریاضی"]
                         for phase, skill, question, answer, hint, _ in examples)
        return response

    def workspace(self, request, pk):
        cycle = get_object_or_404(self.get_queryset(request), pk=pk)
        if not self.has_view_or_change_permission(request, cycle):
            raise PermissionDenied
        editable = self.has_change_permission(request, cycle) and not cycle.published
        form = BankForm(request.POST or None, request.FILES or None)
        enrollments = cycle.course.enrollments.filter(student__is_staff=False, student__is_superuser=False)
        if request.method == "POST":
            if not editable:
                raise PermissionDenied
            if request.POST.get("action") == "sequences":
                bank = import_bank(ContentFile(sequence_csv()))
                updated = TeachingCycle.objects.filter(pk=pk, published=False, bank=[]).update(bank=bank)
                if updated:
                    messages.success(request, "بانک دنباله‌ها آماده است. زمان‌بندی و فهرست کلاس را بررسی کنید.")
                else:
                    messages.error(request, "بانک سؤال قبلی حفظ شد. صفحه را دوباره بررسی کنید.")
                return redirect("admin:teaching_workspace", pk)
            if request.POST.get("action") == "publish":
                with transaction.atomic():
                    locked = TeachingCycle.objects.select_for_update().get(pk=pk)
                    if locked.published:
                        raise PermissionDenied
                    if not locked.bank or not enrollments.filter(student__is_active=True).exists():
                        messages.error(request, "برای شروع، فایل سؤال‌ها را وارد کنید و حداقل یک دانش‌آموز فعال در کلاس داشته باشید.")
                    elif locked.ends_at <= timezone.now():
                        messages.error(request, "زمان پایان آزمون گذشته است. زمان‌بندی را اصلاح کنید.")
                    else:
                        locked.published = True
                        locked.save(update_fields=["published"])
                        messages.success(request, "چرخه برای دانش‌آموزان فعال شد.")
                return redirect("admin:teaching_workspace", pk)
            if form.is_valid():
                try:
                    bank = import_bank(form.cleaned_data["bank"])
                except ValidationError as error:
                    form.add_error("bank", error)
                else:
                    with transaction.atomic():
                        updated = TeachingCycle.objects.filter(pk=pk, published=False).update(bank=bank)
                    if not updated:
                        raise PermissionDenied
                    messages.success(request, "بانک سؤال ذخیره شد.")
                    return redirect("admin:teaching_workspace", pk)
        progress = {record.student_id: record.responses for record in cycle.records.all()}
        students = []
        query = request.GET.get("q", "").strip()[:100]
        counts = Counter(item["phase"] for item in cycle.bank)
        practice_counts = Counter(item["skill"] for item in cycle.bank if item["phase"] == "practice")
        active_count = enrollments.filter(student__is_active=True).count()
        comparisons = {}
        now = timezone.now()
        if cycle.published and cycle.bank:
            for enrollment in enrollments.select_related("student").order_by("student__first_name", "student__username"):
                student = enrollment.student
                responses = progress.get(enrollment.student_id, [])
                skills = analyze(cycle, responses)
                rows = []
                for name, result in skills.items():
                    pre, post = result["pre"], result["post"]
                    complete = pre["answered"] == pre["total"] and post["answered"] == post["total"]
                    gain = round(100 * (post["right"] - pre["right"]) / pre["total"]) if complete else None
                    if complete:
                        comparisons.setdefault(name, []).append((pre["right"], post["right"], pre["total"]))
                    if needs_practice(result):
                        status = "نیازمند تمرین"
                    elif pre["answered"] < 2 or pre["answered"] < pre["total"]:
                        status = "شواهد ناکافی"
                    else:
                        status = "نقطهٔ قوت"
                    rows.append({"name": name, "gain": gain, "status": status, "available": practice_counts[name],
                                 "status_tone": (
                                     "low" if status == "نیازمند تمرین" else
                                     "high" if status == "نقطهٔ قوت" else "neutral"), **result,
                                 "mastery": round(result["mastery"] * 100)})
                if query.casefold() in f"{student.get_full_name()} {student.get_username()}".casefold():
                    plan = public_state(cycle, responses, now, skills=skills)
                    students.append((student, rows, plan))
        chart = []
        for name, scores in comparisons.items():
            before, after, total = map(sum, zip(*scores))
            chart.append({
                "name": name, "before": round(100 * before / total), "after": round(100 * after / total),
                "gain": round(100 * (after - before) / total), "learners": len(scores),
            })
        return TemplateResponse(request, "courses/teaching_workspace.html", {
            **self.admin_site.each_context(request), "title": cycle.title, "cycle": cycle,
            "form": form, "editable": editable, "students": students, "query": query,
            "phase": self.stage(cycle), "active_count": active_count,
            "chart": chart,
            "practice_counts": list(practice_counts.items()),
            "counts": [(PHASE_LABELS[name], counts[name]) for name in ("pre", "practice", "post")],
        })
