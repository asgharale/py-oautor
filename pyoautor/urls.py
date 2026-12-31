from django.contrib import admin
from django.urls import path

from courses import views
from courses import canvas
from courses.dashboard import dashboard
from courses import admin_students
from courses import teaching

urlpatterns = [
    path("api/canvas/login/", canvas.initiate),
    path("api/canvas/launch/", canvas.launch),
    path("admin/dashboard/", admin.site.admin_view(dashboard), name="dashboard"),
    path("admin/students/", admin.site.admin_view(admin_students.students), name="staff_students"),
    path("admin/students/create/", admin.site.admin_view(admin_students.create_student), name="staff_student_create"),
    path("admin/students/<int:student_id>/", admin.site.admin_view(admin_students.report), name="student_report"),
    path("admin/", admin.site.urls),
    path("api/session/", views.session),
    path("api/session/login/", views.sign_in),
    path("api/session/logout/", views.sign_out),
    path("api/courses/", views.CourseList.as_view()),
    path("api/courses/<slug:slug>/teaching/", teaching.cycle_list),
    path("api/courses/<slug:slug>/teaching/<int:cycle_id>/", teaching.cycle_work),
    path("api/courses/<slug:course_slug>/lessons/", views.LessonList.as_view()),
    path("api/courses/<slug:course_slug>/lessons/<str:source_id>/", views.LessonDetail.as_view()),
    path("api/courses/<slug:course_slug>/lessons/<str:source_id>/attempts/", views.submit_attempt),
    path("api/courses/<slug:course_slug>/lessons/<str:source_id>/help/", views.step_help),
    path("api/courses/<slug:course_slug>/lessons/<str:source_id>/tutor/", views.tutor),
    path("api/courses/<slug:course_slug>/lessons/<str:source_id>/speech/", views.lesson_speech),
]
