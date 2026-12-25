import json
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Attempt, Course, Enrollment, Lesson


class StaffWorkflowsTests(TestCase):
    def setUp(self):
        self.course = Course.objects.create(slug="math", title="ریاضی دهم")
        self.staff = get_user_model().objects.create_superuser("teacher", password="Staff-test-#####7")
        self.client.force_login(self.staff)

    def test_admin_login_opened_directly_returns_to_dashboard(self):
        self.client.logout()
        response = self.client.post(reverse("admin:login"), {
            "username": "teacher", "password": "Staff-test-#####7",
        })
        self.assertRedirects(response, reverse("admin:index"))

    def test_create_student_enroll_and_report_first_unaided_answers(self):
        password = "Learner-test-#####8"
        response = self.client.post(reverse("staff_student_create"), {
            "username": "learner", "first_name": "مریم", "password1": password, "password2": password,
            "courses": [self.course.pk],
        })
        student = get_user_model().objects.get(username="learner")
        self.assertTrue(student.check_password(password))
        self.assertFalse(student.is_staff)
        self.assertTrue(Enrollment.objects.filter(student=student, course=self.course).exists())
        report = reverse("student_report", args=[student.pk])
        self.assertRedirects(response, report)
        lesson = Lesson.objects.create(course=self.course, source_id="arith", title="دنباله", position=0)
        for index, correct in enumerate([True] * 3 + [False] * 3):
            skill = "جملهٔ اول" if index < 3 else "قدر نسبت"
            problem_id = f"p-{index}"
            lesson.problems.append({"id": problem_id, "steps": [{
                "id": "s", "stepAnswer": ["5"], "knowledgeComponents": [skill],
            }]})
            for attempt_correct, used_help in [(correct, False), (True, True)]:
                Attempt.objects.create(student=student, lesson=lesson, problem_id=problem_id, step_id="s",
                                       request_id=uuid4(), variant=0, answer="5", correct=attempt_correct,
                                       used_help=used_help)
        lesson.save(update_fields=["problems"])
        html = self.client.get(report)
        self.assertContains(html, "نقطهٔ قوت")
        self.assertContains(html, "نیازمند تمرین")
        self.client.force_login(student)
        self.assertEqual(self.client.get(report).status_code, 302)

    @patch("courses.ai.complete")
    def test_review_draft_then_publish_edit_and_remove_questions(self, complete):
        complete.return_value = (
            '[{"title":"تفاضل مشترک","prompt":"تفاضل مشترک ۲، ۵، ۸ چیست؟",'
            '"answers":"۳","hints":"از ۵ عدد ۲ را کم کنید.","skills":"قدر تفاضل",'
            '"explanation":"اختلاف دو جملهٔ متوالی برابر ۳ است."}]'
        )
        self.client.post(reverse("admin:courses_lesson_add"), {
            "course": self.course.pk, "title": "دنبالهٔ حسابی", "position": 1,
        })
        lesson = Lesson.objects.get(course=self.course)
        self.assertFalse(lesson.published)
        self.assertTrue(lesson.source_id.startswith("author-"))
        student = get_user_model().objects.create_user("student")
        Enrollment.objects.create(student=student, course=self.course)
        root = reverse("admin:lesson_questions", args=[lesson.pk])
        self.assertRedirects(self.client.post(root, {"topic": "ریاضی دهم", "count": 1}), root)
        draft = lesson.question_drafts.get()
        self.assertEqual(lesson.problems, [])
        review = reverse("admin:lesson_draft_review", args=[lesson.pk, draft.pk])
        content = draft.content | {"version": self.client.get(review).context["form"].initial["version"]}
        saved = self.client.post(review, content | {"save_draft": "1"})
        self.assertRedirects(saved, review)
        lesson.refresh_from_db()
        self.assertEqual(lesson.problems, [])

        draft.refresh_from_db()
        content["version"] = self.client.get(review).context["form"].initial["version"]
        self.assertRedirects(self.client.post(review, content | {"publish": "1"}), root)
        self.assertFalse(lesson.question_drafts.exists())
        lesson.refresh_from_db()
        problem = lesson.problems[0]
        step = problem["steps"][0]
        edit = reverse("admin:lesson_question_edit", args=[lesson.pk, problem["id"], step["id"]])
        form = self.client.get(edit).context["form"]
        self.assertRedirects(self.client.post(edit, form.initial | {"prompt": "قدر تفاضل را بیابید."}), root)
        path = f"/api/courses/math/lessons/{lesson.source_id}/"
        self.client.force_login(student)
        self.assertEqual(self.client.get(path).status_code, 404)
        Lesson.objects.filter(pk=lesson.pk).update(published=True)
        public = self.client.get(path).json()["problems"][0]
        self.assertEqual(public["steps"][0]["title"], "قدر تفاضل را بیابید.")
        self.assertNotIn("stepAnswer", public["steps"][0])
        scope = {"step_id": step["id"], "variant_token": public["variant_token"]}
        self.assertContains(self.client.post(path + "help/", scope | {"action": "start"}, content_type="application/json"), "عدد")
        self.assertTrue(self.client.post(path + "attempts/", scope | {
            "request_id": str(uuid4()), "answer": "3",
        }, content_type="application/json").json()["correct"])
        self.client.force_login(self.staff)
        remove = reverse("admin:lesson_question_delete", args=[lesson.pk, problem["id"]])
        self.assertContains(self.client.get(remove), "تأیید حذف")
        self.assertRedirects(self.client.post(remove), root)
        lesson.refresh_from_db()
        self.assertEqual(lesson.problems, [])

    @patch("courses.ai.complete")
    def test_staff_chooses_lesson_and_question_counts_with_one_bounded_call(self, complete):
        path = reverse("admin:lesson_generate_batch")
        data = {"course": self.course.pk, "topic": "دنبالهٔ حسابی", "lessons": 4, "count": 8}
        invalid = self.client.post(path, data)
        self.assertIn("count", invalid.context["form"].errors)
        complete.assert_not_called()
        question = {"title": "تمرین", "prompt": "قدر تفاضل ۲، ۵، ۸ چیست؟", "answers": "۳",
                    "hints": "از جملهٔ دوم جملهٔ اول را کم کنید.", "skills": "قدر تفاضل",
                    "explanation": "۵ منهای ۲ برابر ۳ است."}
        complete.return_value = json.dumps([
            {"title": "قاعدهٔ دنباله", "questions": [question, question]},
            {"title": "جملهٔ عمومی", "questions": [question, question]},
        ], ensure_ascii=False)
        self.assertRedirects(self.client.post(path, data | {"lessons": 2, "count": 2}),
                             reverse("admin:courses_lesson_changelist"))
        complete.assert_called_once()
        self.assertEqual(complete.call_args.kwargs["max_tokens"], 1720)
        lessons = list(self.course.lessons.all())
        self.assertEqual(len(lessons), 2)
        for lesson in lessons:
            self.assertFalse(lesson.published)
            self.assertEqual(lesson.problems, [])
            self.assertEqual(lesson.question_drafts.count(), 2)
