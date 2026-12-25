import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from courses import persian
from courses.chapter_two_errata import HINT_ANSWERS, HINT_TEXT_REPLACEMENTS
from courses.equation_inequality_errata import correct_equation_inequality_step
from courses.models import Course, Lesson
from courses.place_value_erratum import LESSON_ID, correct_place_value


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise CommandError(f"Cannot read {path}: {error}") from error


def prepare_chapter_step(problem, step):
    """Keep the original identifiers while resolving known source errata."""
    correct_equation_inequality_step(step)
    key = step["id"]
    if key == "a4d2b33use16a":
        step["stepAnswer"] = [step["stepAnswer"][0].replace("$$8^2$$", "$$8x^2$$")]
    elif key == "ad4e7e2decimals6a":
        step["stepAnswer"] = ["negative two and $$five-hundred-thirty-one$$ ten thousandth"]
    elif key == "ac3d94dProperties15a":
        # The worked solution distributes a minus sign across the second group.
        step["stepTitle"] = "$$6(7y+8)-(30y-15)$$"
    elif key == "ac3d94dProperties12a":
        step["stepTitle"] = r"$$15\times\frac{3}{5}(4d+10)$$"
    elif key == "a453be6realnumbers30a":
        step["stepTitle"] = "-7.31_-7.3"
    elif key == "a1a1ee1measure20a":
        # Two options in the pool differ only by a full stop.
        step["choices"] = [c.replace("$$8$$ lb. $$13$$ oz", "$$8$$ lb. $$12$$ oz")
                           if c == "$$8$$ lb. $$13$$ oz" else c for c in step["choices"]]
    elif key == "ab1ad7fGenStr25l":
        # The worked solution combines 15 and -8 to obtain 7.
        step["stepTitle"] = step["stepTitle"].replace("+8", "-8")

    hints = step.get("hints", {}).get("DefaultPathway", [])
    for hint in hints:
        hint_id = hint["id"]
        if hint_id in HINT_ANSWERS:
            hint["hintAnswer"] = [HINT_ANSWERS[hint_id]]
        if hint_id in HINT_TEXT_REPLACEMENTS:
            before, after = HINT_TEXT_REPLACEMENTS[hint_id]
            hint["text"] = hint["text"].replace(before, after)
        if hint["id"] == "ac3d94dProperties28a-h2":
            hint["hintAnswer"] = ["$$4x-32-x+3$$"]
        elif hint["id"] == "ab1ad7fGenStr25l-h2":
            hint["text"] = "Combine the constant terms on the left side."
        elif hint["id"] == "ab1ad7fGenStr25l-h8":
            hint["text"] = hint["text"].replace("+8", "-8")
    for item in [problem, step, *hints]:
        translation = persian.TRANSLATIONS.get(item["id"])
        if not translation:
            raise CommandError(f"Missing Persian translation for {item['id']}")
        choices = item.get("choices") or []
        if choices and not set(choices).intersection(item.get("stepAnswer") or item.get("hintAnswer") or []):
            raise CommandError(f"Unknown answer for {item['id']}")
        if "choices" in translation and len(translation["choices"]) != len(choices):
            raise CommandError(f"Check translated choices for {item['id']}")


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
                if source_id in persian.LESSONS and source_id != LESSON_ID:
                    prepare_chapter_step(problem, step)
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
