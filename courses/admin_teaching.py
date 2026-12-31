import csv

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.html import format_html
from unfold.admin import ModelAdmin

from .models import TeachingCycle
from .teaching import CSV_FIELDS, analyze, import_bank


class BankForm(forms.Form):
    bank = forms.FileField(label="بانک سؤال CSV")


@admin.register(TeachingCycle)
class TeachingCycleAdmin(ModelAdmin):
    fields = ("course", "title", "pretest_at", "practice_at", "posttest_at", "ends_at", "published", "tools")
    list_display = ("title", "course", "pretest_at", "published", "tools")
    list_filter = ("published", "course")
    list_select_related = ("course",)
    actions = None

    def get_readonly_fields(self, request, obj=None):
        return self.fields if obj and obj.published else ("tools",)

    def has_delete_permission(self, request, obj=None):
        return super().has_delete_permission(request, obj) and not (obj and obj.published)

    @admin.display(description="بانک سؤال و گزارش")
    def tools(self, obj):
        if not obj or not obj.pk:
            return "ابتدا چرخه را ذخیره کنید."
        return format_html('<a href="{}">باز کردن ({})</a>',
                           reverse("admin:teaching_workspace", args=[obj.pk]), len(obj.bank))

    def get_urls(self):
        return [
            path("template/", self.admin_site.admin_view(self.template), name="teaching_template"),
            path("<int:pk>/workspace/", self.admin_site.admin_view(self.workspace), name="teaching_workspace"),
        ] + super().get_urls()

    def template(self, request):
        if not self.has_view_or_change_permission(request):
            raise PermissionDenied
        response = HttpResponse("\ufeff", content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="royesh-teaching-bank.csv"'
        writer = csv.writer(response)
        writer.writerow(CSV_FIELDS)
        writer.writerows([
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
        ])
        return response

    def workspace(self, request, pk):
        cycle = get_object_or_404(self.get_queryset(request), pk=pk)
        if not self.has_view_or_change_permission(request, cycle):
            raise PermissionDenied
        editable = self.has_change_permission(request, cycle) and not cycle.published
        form = BankForm(request.POST or None, request.FILES or None)
        if request.method == "POST":
            if not editable:
                raise PermissionDenied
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
        if cycle.bank:
            for enrollment in cycle.course.enrollments.filter(student__is_staff=False).select_related("student"):
                skills = analyze(cycle, progress.get(enrollment.student_id, []))
                rows = []
                for name, result in skills.items():
                    pre, post = result["pre"], result["post"]
                    complete = pre["answered"] == pre["total"] and post["answered"] == post["total"]
                    gain = round(100 * (post["right"] - pre["right"]) / pre["total"]) if complete else None
                    ratio = pre["right"] / pre["answered"] if pre["answered"] else 0
                    if pre["answered"] < 2:
                        status = "شواهد ناکافی"
                    elif ratio >= .8:
                        status = "نقطهٔ قوت"
                    elif ratio < .6:
                        status = "نیازمند تمرین"
                    else:
                        status = "در حال پیشرفت"
                    rows.append({"name": name, "gain": gain, "status": status, **result,
                                 "mastery": round(result["mastery"] * 100)})
                students.append((enrollment.student, rows))
        return TemplateResponse(request, "courses/teaching_workspace.html", {
            **self.admin_site.each_context(request), "title": cycle.title, "cycle": cycle,
            "form": form, "editable": editable, "students": students,
        })
