from django.contrib import admin
from django.urls import path

from courses import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/session/", views.session),
    path("api/session/login/", views.sign_in),
    path("api/session/logout/", views.sign_out),
    path("api/courses/", views.CourseList.as_view()),
]
