from django.templatetags.static import static
from django.urls import reverse_lazy


def navigation_item(title, icon, url, *permissions):
    return {
        "title": title,
        "icon": icon,
        "link": reverse_lazy(url),
        "permission": lambda request: request.user.has_perms(permissions),
    }


UNFOLD = {
    "SITE_TITLE": "رویش",
    "SITE_HEADER": "مدیریت رویش",
    "SITE_SYMBOL": "functions",
    "BORDER_RADIUS": lambda request: "0.65rem",
    "STYLES": [lambda request: static("courses/staff.css")],
    "COLORS": {
        "primary": {
            "50": "#ecf8f3", "100": "#d3f1e6", "200": "#a9e4cf", "300": "#75d0b4",
            "400": "#43b699", "500": "#238e77", "600": "#176e60", "700": "#145e52",
            "800": "#154c44", "900": "#133f39", "950": "#092924",
        },
    },
    "SIDEBAR": {
        "navigation": [
            {"title": "آموزش", "items": [
                navigation_item("دانش‌آموزان و عملکرد", "school", "staff_students",
                                "auth.view_user", "courses.view_attempt", "courses.view_enrollment"),
                navigation_item("ساخت حساب دانش‌آموز", "person_add", "staff_student_create",
                                "auth.add_user", "courses.add_enrollment"),
                navigation_item("درس‌ها و تمرین‌ها", "menu_book", "admin:courses_lesson_changelist",
                                "courses.view_lesson"),
                navigation_item("آزمون و تمرین کلاس", "assignment", "admin:courses_teachingcycle_changelist",
                                "courses.view_teachingcycle"),
                navigation_item("ساخت درس با هوش مصنوعی", "auto_awesome", "admin:lesson_generate_batch",
                                "courses.add_lesson", "courses.change_lesson"),
                navigation_item("گزارش یادگیری", "monitoring", "dashboard",
                                "courses.view_attempt", "courses.view_tutorevent",
                                "courses.view_enrollment", "courses.view_course"),
            ]},
        ],
    },
}
