import json
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings

from .adaptive import DEFAULT_PARAMETERS, update_mastery
from .assessment import grade_answer, original_choice
from .models import Attempt, Course, Enrollment, ExperimentAssignment, Lesson, LessonExperiment, TutorEvent, TutorTurn
from .persian import display_help


class StudentSessionTests(TestCase):
    def test_sign_in_only_exposes_enrolled_courses_and_sign_out_revokes_access(self):
        student = get_user_model().objects.create_user("student", password="test-pass")
        course = Course.objects.create(slug="algebra", title="Elementary Algebra")
        Course.objects.create(slug="statistics", title="Statistics")
        Enrollment.objects.create(student=student, course=course)
        client = Client(enforce_csrf_checks=True)

        self.assertEqual(client.get("/api/courses/").status_code, 403)

        token = client.get("/api/session/").json()["csrfToken"]
        credentials = json.dumps({"username": "student", "password": "test-pass"})
        self.assertEqual(client.post("/api/session/login/", credentials, "application/json").status_code, 403)
        signed_in = client.post(
            "/api/session/login/", credentials, "application/json", headers={"X-CSRFToken": token},
        )
        self.assertEqual(signed_in.status_code, 200)
        self.assertEqual(signed_in.json()["username"], "student")
        self.assertEqual([item["slug"] for item in client.get("/api/courses/").json()], ["algebra"])

        signed_out = client.post(
            "/api/session/logout/", headers={"X-CSRFToken": signed_in.json()["csrfToken"]},
        )
        self.assertEqual(signed_out.status_code, 200)
        self.assertIsNone(signed_out.json()["username"])
        self.assertEqual(client.get("/api/courses/").status_code, 403)

    def test_only_enrolled_students_can_view_lesson_without_answer_keys(self):
        student = get_user_model().objects.create_user("lesson-student")
        course = Course.objects.create(slug="algebra", title="Elementary Algebra")
        lesson = Lesson.objects.create(
            course=course, source_id="reference", title="Whole Numbers", position=0,
            problems=[{
                "id": "problem",
                "steps": [{"id": "step", "stepTitle": "Round 23,658.", "stepAnswer": ["23700"]}],
            }],
        )
        self.client.force_login(student)
        path = f"/api/courses/{course.slug}/lessons/{lesson.source_id}/"
        self.assertEqual(self.client.get(path).status_code, 404)
        Enrollment.objects.create(student=student, course=course)
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        step = response.json()["problems"][0]["steps"][0]
        self.assertEqual(step["title"], "Round 23,658.")
        self.assertNotIn("stepAnswer", step)

    def test_submit_uses_displayed_variant_and_retries_do_not_duplicate_attempt(self):
        student = get_user_model().objects.create_user("variant-student")
        course = Course.objects.create(slug="variants", title="Variants")
        Enrollment.objects.create(student=student, course=course)
        Lesson.objects.create(
            course=course, source_id="variant", title="Variants", position=0,
            problems=[{
                "id": "p1",
                "steps": [{
                    "id": "s1", "stepTitle": "Calculate @{n} + 1.",
                    "variabilization": {"n": ["2", "5"], "answer": ["3", "6"]},
                    "stepAnswer": ["@{answer}"], "answerType": "arithmetic",
                }],
            }],
        )
        self.client.force_login(student)
        path = "/api/courses/variants/lessons/variant/"
        problem = self.client.get(path + "?variant=4").json()["problems"][0]
        self.assertEqual(self.client.get(path + "?variant=4").json()["problems"][0]["steps"], problem["steps"])
        displayed = int(problem["steps"][0]["title"].split()[1])
        request = {
            "variant_token": problem["variant_token"], "step_id": "s1",
            "request_id": str(uuid4()), "answer": str(displayed + 1),
        }
        for _ in range(2):
            self.assertTrue(self.client.post(path + "attempts/", request, content_type="application/json").json()["correct"])
        self.assertEqual(Attempt.objects.count(), 1)
        event = TutorEvent.objects.get(kind=TutorEvent.Kind.ANSWER)
        self.assertNotIn("answer", event.payload)
        self.assertTrue(event.payload["correct"])
        request["answer"] = "999"
        self.assertEqual(self.client.post(path + "attempts/", request, content_type="application/json").status_code, 409)
        request["request_id"] = str(uuid4())
        self.assertFalse(self.client.post(path + "attempts/", request, content_type="application/json").json()["correct"])

    def test_bkt_reference_observations(self):
        first = update_mastery(0.1, True, DEFAULT_PARAMETERS)
        self.assertAlmostEqual(first, 0.55)
        self.assertAlmostEqual(update_mastery(first, True, DEFAULT_PARAMETERS), 0.925)
        wrong = update_mastery(0.1, False, DEFAULT_PARAMETERS)
        self.assertAlmostEqual(wrong, 0.11097560975609756)
        self.assertAlmostEqual(update_mastery(wrong, True, DEFAULT_PARAMETERS), 0.5761627906976745)

    def test_persian_help_preserves_math_and_figure_references(self):
        _, text = display_help({
            "id": "test", "title": "Rewriting the Number",
            "text": "7,218 can be rewritten as 7,000+200+10+8.",
        })
        self.assertIn(r"$$7{,}000+200+10+8$$", text)
        _, text = display_help({
            "id": "test", "title": "Writing Each Number as a Product of Primes",
            "text": "Refer to the image for the first step.\\n##figure1.gif##",
        })
        self.assertIn("##figure1.gif##", text)
        _, text = display_help({
            "id": "test", "title": "Divisibility",
            "text": "Is 5,625 divisible by $$2$$ based on the information above?",
        })
        self.assertIn("۵٬۶۲۵ بر ۲", text)

    def test_authored_help_unlocks_in_order_and_marks_the_first_attempt_as_assisted(self):
        student = get_user_model().objects.create_user("help-student")
        course = Course.objects.create(slug="help", title="Help")
        Enrollment.objects.create(student=student, course=course)
        Lesson.objects.create(
            course=course, source_id="rounding", title="Rounding", position=0,
            learning_objectives={"rounding": 0.95},
            problems=[{"id": "p1", "steps": [{
                "id": "s1", "stepAnswer": ["23700"], "answerType": "arithmetic",
                "knowledgeComponents": ["rounding"], "hints": {"DefaultPathway": [
                    {"id": "h1", "type": "hint", "text": "Find the hundreds place."},
                    {"id": "h2", "type": "scaffold", "dependencies": ["h1"],
                     "text": "Which digit is in the hundreds place?", "hintAnswer": ["6"],
                     "answerType": "arithmetic"},
                    {"id": "h3", "type": "hint", "dependencies": ["h2"], "text": "Check the tens digit."},
                ]},
            }]}],
        )
        self.client.force_login(student)
        path = "/api/courses/help/lessons/rounding/"
        problem = self.client.get(path).json()["problems"][0]
        payload = {"variant_token": problem["variant_token"], "step_id": "s1"}

        def help_request(**fields):
            return self.client.post(path + "help/", payload | fields, content_type="application/json")

        self.assertNotContains(help_request(action="list"), "hundreds place")
        self.assertEqual(help_request(action="open", hint_id="h2").status_code, 400)
        for _ in range(2):
            started = help_request(action="start").json()["hints"]
            self.assertTrue(started[0]["opened"])
            self.assertTrue(started[1]["available"])
            self.assertFalse(started[1]["opened"])
        self.assertEqual(TutorEvent.objects.filter(kind=TutorEvent.Kind.HINT).count(), 1)
        self.assertNotContains(help_request(action="open", hint_id="h2"), "hintAnswer")
        self.assertFalse(help_request(action="answer", hint_id="h2", answer="5").json()["hints"][2]["available"])
        self.assertTrue(help_request(action="answer", hint_id="h2", answer="۶").json()["hints"][2]["available"])
        self.assertTrue(help_request(action="list").json()["hints"][1]["completed"])
        result = self.client.post(path + "attempts/", payload | {
            "request_id": str(uuid4()), "answer": "23700",
        }, content_type="application/json").json()
        self.assertTrue(result["correct"])
        self.assertTrue(Attempt.objects.get(student=student).used_help)
        self.assertAlmostEqual(result["progress"]["mastery"]["rounding"], 0.11097560975609756)
        self.assertEqual(TutorEvent.objects.filter(kind=TutorEvent.Kind.HINT).count(), 2)
        self.assertEqual(TutorEvent.objects.filter(kind=TutorEvent.Kind.SCAFFOLD).count(), 1)

    def test_shared_experiment_link_preserves_assignment_and_blocks_other_branch(self):
        user = get_user_model()
        students = [user.objects.create_user(name) for name in ("assigned-b", "assigned-a")]
        course = Course.objects.create(slug="exp", title="آزمایش")
        for student in students:
            Enrollment.objects.create(student=student, course=course)
        control = Lesson.objects.create(course=course, source_id="control", title="گروه A", position=0)
        treatment = Lesson.objects.create(course=course, source_id="treatment", title="گروه B", position=1)
        experiment = LessonExperiment.objects.create(
            name="آزمایش نمونه", control=control, treatment=treatment, treatment_percent=100, enabled=True,
        )
        path = "/api/courses/exp/lessons/"
        self.client.force_login(students[0])
        self.assertEqual([lesson["source_id"] for lesson in self.client.get(path).json()], ["control"])
        self.assertEqual(self.client.get(path + "treatment/").status_code, 404)
        self.assertEqual(self.client.get(path + "control/").json()["source_id"], "treatment")
        experiment.treatment_percent = 0
        experiment.save(update_fields=["treatment_percent"])
        self.assertEqual(self.client.get(path + "control/").json()["source_id"], "treatment")
        self.client.force_login(students[1])
        self.assertEqual(self.client.get(path + "control/").json()["source_id"], "control")
        self.assertEqual(self.client.get(path + "treatment/").status_code, 404)
        self.assertEqual(ExperimentAssignment.objects.count(), 2)
        self.assertEqual(TutorEvent.objects.filter(kind=TutorEvent.Kind.ASSIGNMENT).count(), 2)

    def test_persian_staff_event_export_requires_staff_permission(self):
        user = get_user_model()
        student = user.objects.create_user("=csv")
        course = Course.objects.create(slug="csv", title="دوره")
        lesson = Lesson.objects.create(course=course, source_id="lesson", title="درس", position=0)
        event = TutorEvent.objects.create(student=student, lesson=lesson, kind=TutorEvent.Kind.LESSON_OPEN)
        path = "/admin/courses/tutorevent/"
        self.client.force_login(student)
        self.assertEqual(self.client.get(path).status_code, 302)
        self.client.force_login(user.objects.create_superuser("staff"))
        self.assertContains(self.client.get(path), 'dir="rtl"')
        response = self.client.post(path, {"action": "export_events", "_selected_action": str(event.pk)})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Content-Disposition"], 'attachment; filename="tutor-events.csv"')
        self.assertIn("'=csv", response.content.decode("utf-8-sig"))

    @override_settings(PYOAUTOR_AI_KEY="test-key", PYOAUTOR_AI_MODEL="test-model")
    @patch("courses.ai.reply", return_value="به رقم دهگان توجه کنید.")
    def test_ai_uses_visible_context_and_keeps_history_private(self, reply):
        user = get_user_model()
        student = user.objects.create_user("ai-student")
        other = user.objects.create_user("other-ai-student")
        course = Course.objects.create(slug="ai", title="جبر")
        for learner in (student, other):
            Enrollment.objects.create(student=learner, course=course)
        Lesson.objects.create(
            course=course, source_id="rounding", title="گرد کردن", position=0,
            learning_objectives={"rounding": 0.95},
            problems=[{"id": "p1", "steps": [{
                "id": "s1", "stepTitle": "Round 23,658.", "stepAnswer": ["23700"],
                "answerType": "arithmetic", "knowledgeComponents": ["rounding"],
            }, {
                "id": "s2", "stepTitle": "Round 14,209.", "stepAnswer": ["14200"],
                "answerType": "arithmetic", "knowledgeComponents": ["rounding"],
            }]}],
        )
        self.client.force_login(student)
        path = "/api/courses/ai/lessons/rounding/"
        lesson = self.client.get(path).json()
        self.assertTrue(lesson["ai_available"])
        scope = {"variant_token": lesson["problems"][0]["variant_token"], "step_id": "s1"}
        request = scope | {"action": "starter"}
        for _ in range(2):
            response = self.client.post(path + "tutor/", request, content_type="application/json")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["turns"][0]["reply"], "به رقم دهگان توجه کنید.")
        reply.assert_called_once()
        self.assertEqual(reply.call_args.args[0]["step"], "Round 23,658.")
        self.assertNotIn("23700", str(reply.call_args))
        self.assertNotIn("ai-student", str(reply.call_args))
        chat = scope | {"action": "chat", "request_id": str(uuid4()), "message": "چرا؟"}
        self.assertEqual(self.client.post(path + "tutor/", chat, content_type="application/json").status_code, 200)
        self.assertEqual(len(reply.call_args.args[1]), 2)
        self.assertEqual(TutorTurn.objects.count(), 2)
        self.assertEqual(TutorEvent.objects.filter(kind=TutorEvent.Kind.AI_CHAT).count(), 1)
        self.assertEqual(self.client.post(path + "tutor/", request, content_type="application/json").status_code, 200)
        self.assertEqual(reply.call_count, 2)
        self.assertEqual(self.client.post(path + "tutor/", request | {"step_id": "s2"}, content_type="application/json").status_code, 200)
        self.assertEqual(reply.call_args.args[0]["step"], "Round 14,209.")
        self.assertEqual(TutorTurn.objects.count(), 3)
        result = self.client.post(path + "attempts/", scope | {
            "request_id": str(uuid4()), "answer": "23700",
        }, content_type="application/json").json()
        self.assertTrue(result["correct"])
        self.assertTrue(Attempt.objects.get(student=student).used_help)
        self.client.force_login(other)
        self.assertEqual(self.client.post(path + "tutor/", scope | {"action": "history"}, content_type="application/json").status_code, 400)
        other_token = self.client.get(path).json()["problems"][0]["variant_token"]
        response = self.client.post(path + "tutor/", {
            "action": "history", "step_id": "s1", "variant_token": other_token,
        }, content_type="application/json")
        self.assertEqual(response.json(), {"turns": []})
        with override_settings(PYOAUTOR_AI_KEY=""):
            self.assertFalse(self.client.get(path).json()["ai_available"])

    @patch("courses.tts.voice_path", return_value="test-voice.onnx")
    @patch("courses.tts.synthesize", return_value=b"RIFF-test-wave")
    def test_speech_uses_persian_prompt_and_gates_unopened_hint(self, synthesize, voice_path):
        student = get_user_model().objects.create_user("speech-student")
        course = Course.objects.create(slug="speech", title="جبر")
        Enrollment.objects.create(student=student, course=course)
        Lesson.objects.create(
            course=course, source_id="2WuEiR1X-8H3f-DqjgOgrf33", title="Whole numbers", position=0,
            problems=[{"id": "a53b893whole1", "steps": [{
                "id": "a53b893whole1a", "stepTitle": "Round 23,658.", "stepAnswer": ["23700"],
                "hints": {"DefaultPathway": [{"id": "a53b893whole1a-h1", "type": "hint", "text": "Find the digit."}]},
            }]}],
        )
        self.client.force_login(student)
        path = "/api/courses/speech/lessons/2WuEiR1X-8H3f-DqjgOgrf33/"
        lesson = self.client.get(path).json()
        self.assertTrue(lesson["speech_available"])
        scope = {"variant_token": lesson["problems"][0]["variant_token"], "step_id": "a53b893whole1a"}
        response = self.client.post(path + "speech/", scope | {"part": "prompt"}, content_type="application/json")
        self.assertEqual(response.headers["Content-Type"], "audio/wav")
        self.assertIn("۲۳٬۶۵۸", synthesize.call_args.args[0])
        hint = {"hint_id": "a53b893whole1a-h1"}
        self.assertEqual(self.client.post(path + "speech/", scope | hint | {"part": "hint"}, content_type="application/json").status_code, 400)
        self.client.post(path + "help/", scope | hint | {"action": "open"}, content_type="application/json")
        self.assertEqual(self.client.post(path + "speech/", scope | hint | {"part": "hint"}, content_type="application/json").status_code, 200)
        self.assertEqual(synthesize.call_args.args[0], "رقم صدگان عدد را پیدا کنید.")

    def test_arithmetic_and_original_variant_reference_values(self):
        self.assertTrue(grade_answer("(x+۲)/۳", [r"$$\frac{x+2}{3}$$"], "arithmetic"))
        self.assertFalse(grade_answer("x+۲/۳", [r"$$\frac{x+2}{3}$$"], "arithmetic"))
        self.assertTrue(grade_answer("۳x + ۶", ["3(x+2)"], "arithmetic"))
        self.assertTrue(grade_answer("y² + ۲xy + x²", ["(x+y)^2"], "arithmetic"))
        self.assertTrue(grade_answer("x/۳+۲/۳", [r"\frac{x+2}{3}"], "arithmetic"))
        self.assertFalse(grade_answer("x + ۶", ["3(x+2)"], "arithmetic"))
        self.assertFalse(grade_answer("x(x+1)/x", ["x+1"], "arithmetic"))
        self.assertFalse(grade_answer("x^99999", ["x"], "arithmetic"))
        self.assertFalse(grade_answer("۳x + ۶", ["3(x+2)"], "string"))
        self.assertFalse(grade_answer("۳x + ۶", ["3(x+2)"], "arithmetic", symbolic=False))
        self.assertTrue(grade_answer("۲x + ۶ = ۱۰", ["2(x+3)=10"], "arithmetic"))
        self.assertFalse(grade_answer("x = ۲", ["2(x+3)=10"], "arithmetic"))
        self.assertTrue(grade_answer("23,700", ["$$23700$$"], "arithmetic"))
        self.assertTrue(grade_answer("۲۳٬۷۰۰", ["$$23700$$"], "arithmetic"))
        self.assertTrue(grade_answer("٠٫٥", ["0.5"], "arithmetic"))
        self.assertTrue(grade_answer("237 * 100", ["$$23700$$"], "arithmetic"))
        self.assertTrue(grade_answer(r"\frac{1}{2}", ["0.5"], "arithmetic"))
        self.assertFalse(grade_answer("23600", ["$$23700$$"], "arithmetic"))
        self.assertFalse(grade_answer("2**999", ["8"], "arithmetic"))
        self.assertTrue(grade_answer("2*2*3", [r"$$2\times2\times3$$"], "string"))
        self.assertFalse(grade_answer("12", [r"$$2\times2\times3$$"], "string"))
        self.assertEqual([original_choice(seed, 12) for seed in ("phase4", "42", "abc", "")], [7, 3, 6, 7])


class TutorBudgetTests(TestCase):
    @override_settings(PYOAUTOR_AI_KEY="test-key", PYOAUTOR_AI_MODEL="gpt-4.1-mini-official",
                       PYOAUTOR_AI_BASE_URL="https://api.toapis.com/v1")
    @patch("courses.ai.build_opener")
    def test_completion_budget(self, opener):
        from .ai import reply

        request = opener.return_value.open
        request.return_value.__enter__.return_value.read.return_value = json.dumps({
            "choices": [{"message": {"content": "به رقم دهگان توجه کنید."}}],
        }).encode()
        self.assertEqual(reply({}, [], "چرا؟"), "به رقم دهگان توجه کنید.")
        sent = request.call_args.args[0]
        self.assertEqual(sent.full_url, "https://api.toapis.com/v1/chat/completions")
        self.assertEqual(json.loads(sent.data)["max_completion_tokens"], 400)


class DashboardTests(TestCase):
    def test_staff_permissions_filters_and_corrected_grades(self):
        staff = get_user_model().objects.create_user("teacher", is_staff=True)
        self.client.force_login(staff)
        self.assertEqual(self.client.get("/admin/dashboard/").status_code, 403)
        staff.is_superuser = True
        staff.save()
        self.assertContains(self.client.get("/admin/"), "/admin/dashboard/")
        student = get_user_model().objects.create_user("learner")
        course = Course.objects.create(slug="math", title="جبر")
        Course.objects.create(slug="empty", title="هندسه")
        lesson = Lesson.objects.create(course=course, title="درس", position=1, source_id="example")
        Enrollment.objects.create(student=student, course=course)
        for user, correct in [(student, False), (student, True), (staff, True)]:
            Attempt.objects.create(
                lesson=lesson, student=user, request_id=uuid4(), problem_id="a53b893whole26",
                step_id="a53b893whole26a", variant=0, answer="billions", correct=correct,
            )
        page = self.client.get("/admin/dashboard/?course=math&days=30")
        self.assertContains(page, "۵۰٪")
        self.assertContains(page, "۱ خطا از ۲ پاسخ")
        self.assertEqual(len(page.context["chart"]), 30)
        self.assertContains(self.client.get("/admin/dashboard/?course=empty"), "پاسخی ثبت نشده")
