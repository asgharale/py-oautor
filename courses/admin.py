from django.contrib import admin

from .models import Course, Enrollment, Lesson

admin.site.register(Course)
admin.site.register(Enrollment)
admin.site.register(Lesson)
