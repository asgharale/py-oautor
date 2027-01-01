from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Course, Enrollment, TeachingCycle
from .teaching import import_bank


class TeachingWorkflowTests(TestCase):
    def test_class_cycle_changes_practice_by_student_and_reports_gain(self):
        course = Course.objects.create(title="ریاضی دهم", slug="grade-ten")
        User = get_user_model()
        students = [User.objects.create_user(name) for name in ("first", "second")]
        for student in students:
            Enrollment.objects.create(student=student, course=course)
        outsider = User.objects.create_user("outsider")
        staff = User.objects.create_superuser("teacher", password="Example-only-password")
        start = timezone.now()
        cycle = TeachingCycle.objects.create(
            title="دنباله‌ها", course=course, pretest_at=start, practice_at=start + timedelta(days=1),
            posttest_at=start + timedelta(days=7), ends_at=start + timedelta(days=8),
        )
        self.client.force_login(staff)
        workspace = reverse("admin:teaching_workspace", args=[cycle.pk])
        template = self.client.get(reverse("admin:teaching_template"))
        sequence = self.client.get(reverse("admin:teaching_sequences"))
        self.assertEqual(len(import_bank(SimpleUploadedFile("means.csv", sequence.content))), 22)
        upload = SimpleUploadedFile("bank.csv", template.content)
        self.assertRedirects(self.client.post(workspace, {"bank": upload}), workspace)
        cycle.refresh_from_db()
        self.assertEqual(len(cycle.bank), 12)
        self.assertRedirects(self.client.post(workspace, {"action": "publish"}), workspace)
        cycle.refresh_from_db()
        self.assertTrue(cycle.published)
        url = f"/api/courses/{course.slug}/teaching/{cycle.pk}/"
        self.client.force_login(outsider)
        self.assertEqual(self.client.get(url).status_code, 404)

        def action(item, name, answer=None):
            payload = {"question": item["id"], "action": name}
            if answer is not None:
                payload["answer"] = answer
            return self.client.post(url, payload, content_type="application/json")

        for student, weak_skill in zip(students, ("اختلاف مشترک", "نسبت مشترک")):
            self.client.force_login(student)
            items = {item["id"]: item for item in cycle.bank}
            with patch("courses.teaching.timezone.now", return_value=start):
                before = self.client.get(url).json()
                self.assertNotContains(self.client.get(url), '"answer"')
                self.assertEqual(action(before["question"], "hint").status_code, 400)
                while item := before["question"]:
                    key = items[item["id"]]["answer"] if item["skill"] != weak_skill else "0"
                    response = action(item, "answer", key)
                    self.assertEqual(response.status_code, 200)
                    self.assertNotIn("feedback", response.json())
                    self.assertEqual(action(item, "answer", key).status_code, 400)
                    before = response.json()
            with patch("courses.teaching.timezone.now", return_value=start + timedelta(days=2)):
                practice = self.client.get(url).json()["question"]
                self.assertEqual(practice["skill"], weak_skill)
                self.assertIn("hint", action(practice, "hint").json())
                self.assertTrue(action(practice, "answer", items[practice["id"]]["answer"]).json()["feedback"]["correct"])
            with patch("courses.teaching.timezone.now", return_value=start + timedelta(days=7)):
                after = self.client.get(url).json()
                while item := after["question"]:
                    after = action(item, "answer", items[item["id"]]["answer"]).json()
                self.assertEqual(after["completed"], 4)

        self.client.force_login(staff)
        report = self.client.get(workspace)
        self.assertEqual([(row["before"], row["after"], row["learners"]) for row in report.context["chart"]],
                         [(50, 100, 2), (50, 100, 2)])
        self.assertContains(report, 'id="pre-1" min="0" max="100" value="50"')
        self.assertContains(report, "نقطهٔ قوت")
        self.assertContains(report, "نیازمند تمرین")
        self.assertContains(report, "<td>100</td>", html=True)
        self.assertContains(report, "<td>0</td>", html=True)
        filtered = self.client.get(workspace, {"q": "first"})
        self.assertEqual(filtered.context["chart"], report.context["chart"])
        self.assertContains(filtered, "<bdi>first</bdi>", html=True)
        self.assertNotContains(filtered, "<bdi>second</bdi>", html=True)
        self.assertEqual(self.client.post(workspace, {"bank": SimpleUploadedFile("bank.csv", template.content)}).status_code, 403)

    def test_import_rejects_mismatched_skills(self):
        upload = SimpleUploadedFile("bank.csv", b"phase,skill,question,answer,hint,grading\npre,a,2+2,4,,arithmetic")
        with self.assertRaises(ValidationError):
            import_bank(upload)

    def test_daily_practice_for_arithmetic_means(self):
        course = Course.objects.create(title="ریاضی", slug="math")
        student = get_user_model().objects.create_user("daily")
        Enrollment.objects.create(student=student, course=course)
        self.client.force_login(student)
        start = timezone.now()
        rows = ["phase,skill,question,answer,hint,grading"]
        for i in range(8):
            phase = "pre" if i == 0 else "post" if i == 7 else "practice"
            rows.append(f"{phase},واسطهٔ حسابی,میان {i} و {i+2},{i+1},,arithmetic")
        bank = import_bank(SimpleUploadedFile("bank.csv", "\n".join(rows).encode()))
        cycle = TeachingCycle.objects.create(
            course=course, title="دنباله", published=True, bank=bank, pretest_at=start,
            practice_at=start + timedelta(hours=1), posttest_at=start + timedelta(days=6),
            ends_at=start + timedelta(days=7),
        )
        url = f"/api/courses/math/teaching/{cycle.pk}/"

        def submit(number):
            return self.client.post(url, {"question": number, "action": "answer", "answer": "0"},
                                    content_type="application/json")

        with patch("courses.teaching.timezone.now", return_value=start):
            state = submit(1).json()
            self.assertEqual(state["diagnosis"][0]["status"], "نیاز به تمرین")
            self.assertEqual(state["next_at"], cycle.practice_at.isoformat().replace("+00:00", "Z"))
        with patch("courses.teaching.timezone.now", return_value=start + timedelta(days=1)):
            for number in (2, 3, 4):
                state = submit(number).json()
            self.assertTrue(state["daily_complete"])
            self.assertIsNone(self.client.get(url).json()["question"])
            self.assertEqual(submit(5).status_code, 400)
        with patch("courses.teaching.timezone.now", return_value=start + timedelta(days=2)):
            state = self.client.get(url).json()
            self.assertEqual(state["daily_done"], 0)
            self.assertEqual(state["question"]["id"], 5)
            self.assertEqual(state["question"]["skill"], "واسطهٔ حسابی")
