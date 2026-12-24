import json

from django.contrib.auth import get_user_model
from django.test import Client, TestCase

from .models import Course, Enrollment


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
