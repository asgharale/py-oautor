from django.db import migrations

from courses.place_value_erratum import LESSON_ID, PROBLEM_ID, STEP_ID, correct_place_value


def apply_erratum(apps, schema_editor):
    alias = schema_editor.connection.alias
    lessons = apps.get_model("courses", "Lesson").objects.using(alias)
    attempts = apps.get_model("courses", "Attempt").objects.using(alias)
    for lesson in lessons.filter(source_id=LESSON_ID).select_for_update():
        for problem in lesson.problems:
            if problem.get("id") != PROBLEM_ID:
                continue
            correct_place_value(problem)
            lesson.save(update_fields=["problems"])
            for attempt in attempts.filter(lesson=lesson, problem_id=PROBLEM_ID, step_id=STEP_ID):
                correct = "".join(attempt.answer.split()).replace("$", "") == "billions"
                if attempt.correct != correct:
                    attempt.correct = correct
                    attempt.save(update_fields=["correct"])
            break


class Migration(migrations.Migration):
    dependencies = [("courses", "0008_canvaslaunch_canvasidentity")]
    operations = [migrations.RunPython(apply_erratum, migrations.RunPython.noop)]
