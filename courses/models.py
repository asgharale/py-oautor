from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator
from django.db import models
from django.db.models import Q


class Course(models.Model):
    slug = models.SlugField(unique=True)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)

    class Meta:
        verbose_name = "دوره"
        verbose_name_plural = "دوره‌ها"

    def __str__(self):
        return self.title


class Enrollment(models.Model):
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    course = models.ForeignKey(Course, related_name="enrollments", on_delete=models.CASCADE)

    class Meta:
        verbose_name = "ثبت‌نام"
        verbose_name_plural = "ثبت‌نام‌ها"
        constraints = [
            models.UniqueConstraint(fields=["student", "course"], name="unique_course_enrollment"),
        ]


class TeachingCycle(models.Model):
    course = models.ForeignKey(Course, verbose_name="کلاس (دوره)", on_delete=models.PROTECT)
    title = models.CharField("عنوان", max_length=200)
    pretest_at = models.DateTimeField("شروع پیش‌آزمون")
    practice_at = models.DateTimeField("شروع تمرین گروهی", null=True, blank=True)
    posttest_at = models.DateTimeField("شروع پس‌آزمون")
    ends_at = models.DateTimeField("پایان پس‌آزمون")
    published = models.BooleanField("فعال", default=False)
    bank = models.JSONField(default=list, blank=True)

    class Meta:
        verbose_name = "چرخهٔ یادگیری کلاس"
        verbose_name_plural = "چرخه‌های یادگیری کلاس"

    def __str__(self):
        return self.title

    def clean(self):
        super().clean()
        dates = [self.pretest_at, self.posttest_at, self.ends_at]
        if self.practice_at:
            dates.insert(1, self.practice_at)
        if all(dates) and any(a >= b for a, b in zip(dates, dates[1:])):
            raise ValidationError("زمان‌ها باید به ترتیب پیش‌آزمون، تمرین، پس‌آزمون و پایان باشند.")
        if self.published and not self.bank:
            raise ValidationError("پیش از فعال کردن چرخه، بانک سؤال را بارگذاری کنید.")


class TeachingProgress(models.Model):
    cycle = models.ForeignKey(TeachingCycle, on_delete=models.CASCADE, related_name="records")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    responses = models.JSONField(default=list)
    hinted = models.JSONField(default=list, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["cycle", "student"], name="unique_teaching_cycle_student"),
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
    published = models.BooleanField("نمایش به دانش‌آموز", default=True)
    introduction = models.TextField("مقدمهٔ درس", blank=True, max_length=700)
    persian_title = models.CharField("عنوان فارسی", max_length=200, blank=True)
    persian_topics = models.CharField("موضوع فارسی", max_length=200, blank=True)

    class Meta:
        verbose_name = "درس"
        verbose_name_plural = "درس‌ها"
        ordering = ["position", "source_id"]
        constraints = [
            models.UniqueConstraint(fields=["course", "source_id"], name="unique_course_lesson"),
        ]

    def __str__(self):
        return self.title


class QuestionDraft(models.Model):
    lesson = models.ForeignKey(Lesson, related_name="question_drafts", on_delete=models.CASCADE)
    content = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)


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


class LessonExperiment(models.Model):
    name = models.CharField("نام آزمایش", max_length=160)
    control = models.ForeignKey(Lesson, verbose_name="درس گروه A", on_delete=models.PROTECT, related_name="+")
    treatment = models.ForeignKey(Lesson, verbose_name="درس گروه B", on_delete=models.PROTECT, related_name="+")
    treatment_percent = models.PositiveSmallIntegerField("درصد تخصیص B", default=50, validators=[MaxValueValidator(100)])
    enabled = models.BooleanField("فعال", default=False)

    class Meta:
        verbose_name = "آزمایش A/B"
        verbose_name_plural = "آزمایش‌های A/B"
        constraints = [
            models.CheckConstraint(condition=~Q(control=models.F("treatment")), name="experiment_distinct_lessons"),
            models.CheckConstraint(condition=Q(treatment_percent__lte=100), name="experiment_max_percentage"),
        ]

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        if not self.control_id or not self.treatment_id:
            return
        if self.control.course_id != self.treatment.course_id:
            raise ValidationError("هر دو نسخه باید در یک دوره باشند.")
        if self.enabled and LessonExperiment.objects.filter(enabled=True).exclude(pk=self.pk).filter(
            Q(control_id__in=[self.control_id, self.treatment_id])
            | Q(treatment_id__in=[self.control_id, self.treatment_id])
        ).exists():
            raise ValidationError("یکی از درس‌ها در آزمایش فعال دیگری استفاده شده است.")
        if self.enabled and not (self.control.published and self.treatment.published):
            raise ValidationError("برای فعال کردن آزمایش، هر دو درس باید منتشر شده باشند.")
        if self.pk and self.assignments.exists() and LessonExperiment.objects.filter(pk=self.pk).exclude(
            control_id=self.control_id, treatment_id=self.treatment_id,
        ).exists():
            raise ValidationError("پس از تخصیص دانش‌آموز، درس‌های آزمایش قابل تغییر نیستند.")


class ExperimentAssignment(models.Model):
    experiment = models.ForeignKey(LessonExperiment, on_delete=models.CASCADE, related_name="assignments")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    treatment = models.BooleanField()
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "تخصیص‌های آزمایش"
        constraints = [
            models.UniqueConstraint(fields=["experiment", "student"], name="unique_student_experiment"),
        ]


class TutorEvent(models.Model):
    class Kind(models.TextChoices):
        LESSON_OPEN = "lesson_open", "باز کردن درس"
        ANSWER = "answer", "ثبت پاسخ"
        HINT = "hint", "باز کردن راهنما"
        SCAFFOLD = "scaffold", "تکمیل گام راهنما"
        MASTERY = "mastery", "تسلط بر درس"
        ASSIGNMENT = "assignment", "تخصیص آزمایش"
        AI_HINT = "ai_hint", "راهنمایی هوش مصنوعی"
        AI_CHAT = "ai_chat", "گفت‌وگو با معلم هوش مصنوعی"

    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE)
    kind = models.CharField(max_length=16, choices=Kind.choices)
    payload = models.JSONField(default=dict, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name_plural = "رویدادهای آموزشی"
        constraints = [
            models.UniqueConstraint(
                fields=["student", "lesson", "kind"], condition=Q(kind="mastery"),
                name="unique_lesson_mastery_event",
            ),
        ]


class TutorTurn(models.Model):
    class State(models.TextChoices):
        PENDING = "pending", "در انتظار"
        COMPLETE = "complete", "تکمیل شده"
        FAILED = "failed", "ناموفق"

    enrollment = models.ForeignKey(Enrollment, on_delete=models.CASCADE)
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE)
    problem_id = models.CharField(max_length=100)
    step_id = models.CharField(max_length=100)
    variant = models.PositiveIntegerField()
    version = models.CharField(max_length=64)
    request_id = models.UUIDField()
    kind = models.CharField(max_length=4, choices=[("hint", "راهنمایی"), ("chat", "گفت‌وگو")])
    message = models.TextField(blank=True)
    reply = models.TextField(blank=True)
    state = models.CharField(max_length=8, choices=State.choices, default=State.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["enrollment", "request_id"], name="unique_tutor_request"),
        ]
        indexes = [models.Index(fields=["enrollment", "created_at"], name="tutor_turn_recent")]


class CanvasIdentity(models.Model):
    issuer = models.URLField(max_length=255)
    client_id = models.CharField(max_length=255)
    subject = models.CharField(max_length=255)
    student = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["issuer", "client_id", "subject"], name="unique_canvas_identity"),
        ]


class CanvasLaunch(models.Model):
    nonce = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
