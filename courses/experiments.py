from hashlib import sha256

from django.db import transaction
from django.db.models import Q
from django.http import Http404

from .models import ExperimentAssignment, LessonExperiment, TutorEvent


@transaction.atomic
def assigned_lesson(student, lesson):
    experiment = LessonExperiment.objects.select_related("control", "treatment").filter(
        Q(control=lesson) | Q(treatment=lesson), enabled=True,
    ).first()
    if experiment is None:
        return lesson
    key = f"lesson-experiment:{experiment.pk}:{student.pk}".encode()
    bucket = int.from_bytes(sha256(key).digest()[:8], "big") % 100
    if lesson.pk == experiment.treatment_id:
        assignment = ExperimentAssignment.objects.filter(experiment=experiment, student=student).first()
        if assignment is None or not assignment.treatment:
            raise Http404
        return lesson
    assignment, created = ExperimentAssignment.objects.get_or_create(
        experiment=experiment, student=student,
        defaults={"treatment": bucket < experiment.treatment_percent},
    )
    selected = experiment.treatment if assignment.treatment else experiment.control
    if not selected.published:
        raise Http404
    if created:
        TutorEvent.objects.create(
            student=student, lesson=selected, kind=TutorEvent.Kind.ASSIGNMENT,
            payload={"experiment_id": experiment.pk, "branch": "B" if assignment.treatment else "A"},
        )
    return selected
