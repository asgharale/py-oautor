from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Course, Enrollment, TeachingCycle
from .sequences import sequence_csv
from .teaching import analyze, import_bank, public_state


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
        self.assertEqual(len(import_bank(SimpleUploadedFile("means.csv", sequence.content))), 75)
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


class SequenceCycleTests(TestCase):
    skill = "واسطهٔ حسابی"

    def setUp(self):
        self.course = Course.objects.create(title="ریاضی", slug="sequences")
        self.student = get_user_model().objects.create_user("test-sequences")
        Enrollment.objects.create(student=self.student, course=self.course)
        self.client.force_login(self.student)
        self.start = timezone.localtime().replace(hour=23, minute=58, second=0, microsecond=0)
        self.bank = import_bank(SimpleUploadedFile("sequences.csv", sequence_csv()))
        self.cycle = TeachingCycle.objects.create(
            course=self.course, title="دنباله‌ها", bank=self.bank, published=True, pretest_at=self.start,
            posttest_at=self.start + timedelta(days=6, minutes=2), ends_at=self.start + timedelta(days=8),
        )
        self.url = f"/api/courses/sequences/teaching/{self.cycle.pk}/"
        self.responses = [{"id": q["id"], "correct": q["skill"] != self.skill}
                          for q in self.bank if q["phase"] == "pre"]

    def submit(self, state, answer):
        response = self.client.post(self.url, {
            "question": state["question"]["id"], "action": "answer", "answer": answer,
        }, content_type="application/json")
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_from_diagnosis_to_seven_days_and_posttest(self):
        self.cycle.full_clean()
        self.assertTrue(self.client.get("/api/courses/").json()[0]["has_cycles"])
        self.assertEqual(public_state(self.cycle, [], self.start - timedelta(seconds=1))["phase"], "waiting")
        with patch("courses.teaching.timezone.now", return_value=self.start):
            state = self.client.get(self.url).json()
            for answer in ["۲", "۰", "۲", "−۳", "۰", "۱/۳"]:
                self.assertEqual(state["diagnosis"], [])
                self.assertEqual(state["phase"], "pre")
                state = self.submit(state, answer)
            self.assertEqual([r["right"] for r in state["diagnosis"]], [0, 2, 2])
            self.assertEqual(state["diagnosis"][0]["name"], self.skill)
            self.assertEqual(state["phase"], "practice")
        seen = set()
        midnight = self.start + timedelta(minutes=2)
        for day in range(7):
            now = self.start if not day else midnight + timedelta(days=day-1)
            with patch("courses.teaching.timezone.now", return_value=now):
                state = self.client.get(self.url).json()
                for count in range(3):
                    self.assertEqual(state["daily_done"], count)
                    self.assertEqual(state["question"]["skill"], self.skill)
                    self.assertTrue(state["hint_available"])
                    seen.add(state["question"]["id"])
                    state = self.submit(state, "۰")
                self.assertIsNone(state["question"])
                self.assertEqual(state["next_phase"], "practice" if day < 6 else "post")
                self.assertIsNone(self.client.get(self.url).json()["question"])
        self.assertEqual(len(seen), 21)
        with patch("courses.teaching.timezone.now", return_value=self.cycle.posttest_at):
            state = self.client.get(self.url).json()
            self.assertEqual(state["phase"], "post")
            while state["question"]:
                self.assertFalse(state["hint_available"])
                self.assertIsNone(state["diagnosis"][0]["post_right"])
                state = self.submit(state, self.bank[state["question"]["id"] - 1]["answer"])
                self.assertNotIn("feedback", state)
            self.assertEqual([row["post_right"] for row in state["diagnosis"]], [2, 2, 2])
        self.assertEqual(public_state(self.cycle, [], self.cycle.ends_at)["phase"], "finished")

    def test_hint_no_credit_and_daily_review_after_mastery(self):
        before = analyze(self.cycle, self.responses)[self.skill]["mastery"]
        for i in range(4):
            day = self.start + timedelta(days=i)
            state = public_state(self.cycle, self.responses, day)
            self.assertEqual(state["question"]["skill"], self.skill)
            self.responses.append({"id": state["question"]["id"], "correct": True, "help": i == 0,
                                   "practice_day": day.date().isoformat()})
            if not i:
                self.assertEqual(analyze(self.cycle, self.responses)[self.skill]["mastery"], before)
        self.assertTrue(public_state(self.cycle, self.responses, day)["daily_complete"])
        day += timedelta(days=1)
        state = public_state(self.cycle, self.responses, day)
        self.assertTrue(state["review"])
        self.assertEqual(state["daily_limit"], 1)
        self.assertEqual(state["question"]["skill"], self.skill)
        self.responses.append({"id": state["question"]["id"], "correct": True, "practice_day": day.date().isoformat()})
        self.assertIsNone(public_state(self.cycle, self.responses, day)["question"])

    def test_independent_start_and_priority_among_multiple_weak_skills(self):
        self.responses[0]["correct"] = False
        state = public_state(self.cycle, self.responses, self.start)
        self.assertEqual(state["question"]["skill"], self.skill)
        self.assertEqual(public_state(self.cycle, [], self.start + timedelta(days=2))["phase"], "pre")
        for response in self.responses:
            response["correct"] = True
        state = public_state(self.cycle, self.responses, self.start)
        self.assertTrue(state["review"])
        self.assertFalse(any(row["status"] == "نیاز به تمرین" for row in state["diagnosis"]))

    def test_invalid_schedule_without_group_start(self):
        self.cycle.posttest_at = self.start
        with self.assertRaises(ValidationError):
            self.cycle.full_clean()

    def test_teacher_can_seed_only_an_empty_draft(self):
        self.client.force_login(get_user_model().objects.create_superuser("teacher"))
        workspace = reverse("admin:teaching_workspace", args=[self.cycle.pk])
        self.assertEqual(self.client.post(workspace, {"action": "sequences"}).status_code, 403)
        self.cycle.published = False
        self.cycle.bank = []
        self.cycle.save()
        self.assertRedirects(self.client.post(workspace, {"action": "sequences"}), workspace)
        self.cycle.refresh_from_db()
        self.assertEqual(self.cycle.bank, self.bank)
        self.cycle.bank[0]["question"] = "سؤال معلم"
        self.cycle.save()
        self.assertRedirects(self.client.post(workspace, {"action": "sequences"}), workspace)
        self.cycle.refresh_from_db()
        self.assertEqual(self.cycle.bank[0]["question"], "سؤال معلم")
