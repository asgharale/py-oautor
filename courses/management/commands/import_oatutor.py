import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from courses.models import Course, Lesson
from courses.place_value_erratum import LESSON_ID, correct_place_value


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise CommandError(f"Cannot read {path}: {error}") from error


class Command(BaseCommand):
    help = "Import an OATutor course from a checkout and its generated problem pool."

    def add_arguments(self, parser):
        parser.add_argument("checkout", type=Path)
        parser.add_argument("--course", required=True, help="Exact OATutor course name.")
        parser.add_argument("--slug", required=True, help="Target course slug.")
        parser.add_argument("--lesson", help="Import only this OATutor lesson ID.")

    @transaction.atomic
    def handle(self, *args, **options):
        checkout = options["checkout"]
        source = checkout / "src/content-sources/oatutor"
        plans = read_json(source / "coursePlans.json")
        skills = read_json(source / "skillModel.json")
        parameter_file = source / "bkt-params/defaultBKTParams.json"
        parameters = read_json(parameter_file) if parameter_file.is_file() else {}
        pool = read_json(checkout / "generated/processed-content-pool/oatutor.json")
        matching = [plan for plan in plans if plan["courseName"] == options["course"]]
        if len(matching) != 1:
            raise CommandError("Expected exactly one course plan with that name.")
        lessons = [
            (position, lesson)
            for position, lesson in enumerate(matching[0]["lessons"])
            if not options["lesson"] or lesson["id"] == options["lesson"]
        ]
        if not lessons:
            raise CommandError("No matching lessons in this course plan.")
        selected_ids = {lesson["id"] for _, lesson in lessons}
        by_lesson = {source_id: [] for source_id in selected_ids}
        for problem in pool:
            source_id = problem.get("lessonId")
            if source_id not in by_lesson or problem.get("courseName") != options["course"]:
                continue
            if source_id == LESSON_ID:
                correct_place_value(problem)
            for step in problem.get("steps", []):
                step["knowledgeComponents"] = skills.get(step["id"], [])
            by_lesson[source_id].append(problem)
        if not any(by_lesson.values()):
            raise CommandError("The processed pool has no problems assigned to the selected lessons.")
        course, _ = Course.objects.update_or_create(
            slug=options["slug"], defaults={"title": options["course"]},
        )
        for position, lesson in lessons:
            lesson_skills = set(lesson.get("learningObjectives") or {})
            lesson_skills.update(
                skill for problem in by_lesson[lesson["id"]] for step in problem.get("steps", [])
                for skill in step["knowledgeComponents"]
            )
            Lesson.objects.update_or_create(
                course=course,
                source_id=lesson["id"],
                defaults={
                    "title": lesson["name"],
                    "topics": lesson.get("topics") or "",
                    "position": position,
                    "learning_objectives": lesson.get("learningObjectives") or {},
                    "problems": by_lesson[lesson["id"]],
                    "skill_parameters": {skill: parameters[skill] for skill in lesson_skills if skill in parameters},
                },
            )
        count = sum(map(len, by_lesson.values()))
        self.stdout.write(self.style.SUCCESS(f"Imported {len(lessons)} lessons and {count} problems."))
