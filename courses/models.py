from django.conf import settings
from django.db import models


class Course(models.Model):
    slug = models.SlugField(unique=True)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.title


class Enrollment(models.Model):
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    course = models.ForeignKey(Course, related_name="enrollments", on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["student", "course"], name="unique_course_enrollment"),
        ]


class Lesson(models.Model):
    course = models.ForeignKey(Course, related_name="lessons", on_delete=models.CASCADE)
    source_id = models.CharField(max_length=100)
    title = models.CharField(max_length=200)
    topics = models.TextField(blank=True)
    position = models.PositiveIntegerField()
    learning_objectives = models.JSONField(default=dict)
    skill_parameters = models.JSONField(default=dict, blank=True)
    problems = models.JSONField(default=list)

    class Meta:
        ordering = ["position", "source_id"]
        constraints = [
            models.UniqueConstraint(fields=["course", "source_id"], name="unique_course_lesson"),
        ]

    def __str__(self):
        return self.title


class Attempt(models.Model):
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE)
    request_id = models.UUIDField()
    problem_id = models.CharField(max_length=100)
    step_id = models.CharField(max_length=100)
    variant = models.PositiveIntegerField()
    answer = models.TextField()
    correct = models.BooleanField()
    used_help = models.BooleanField(default=False)
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["student", "request_id"], name="unique_attempt_request"),
        ]


class StepHelp(models.Model):
    enrollment = models.ForeignKey(Enrollment, on_delete=models.CASCADE)
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE)
    problem_id = models.CharField(max_length=100)
    step_id = models.CharField(max_length=100)
    variant = models.PositiveIntegerField()
    version = models.CharField(max_length=64)
    opened = models.JSONField(default=list)
    completed = models.JSONField(default=list)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["enrollment", "lesson", "problem_id", "step_id", "variant", "version"],
                name="unique_step_help_variant",
            ),
        ]
