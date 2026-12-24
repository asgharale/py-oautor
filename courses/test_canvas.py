from time import time
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from django.test import TestCase, override_settings

from .canvas import CLAIM
from .models import CanvasIdentity, Course, Enrollment, Lesson


CONFIG = {
    "issuer": "https://canvas.example", "authorization": "https://canvas.example/authorize",
    "jwks": "https://canvas.example/jwks", "launch": "https://balochat.ir/api/canvas/launch/",
    "client_id": "42", "deployment": "test-deployment", "course": "elementary-algebra",
    "lesson": "2WuEiR1X-8H3f-DqjgOgrf33",
}


@override_settings(PYOAUTOR_CANVAS=CONFIG)
class CanvasLaunchTests(TestCase):
    def test_signed_launch_opens_persian_lesson_and_rejects_replay(self):
        course = Course.objects.create(slug=CONFIG["course"], title="OpenStax: Elementary Algebra")
        Lesson.objects.create(course=course, source_id=CONFIG["lesson"], title="Lesson 1.1", position=0)
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        wrong_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        start = self.client.post("/api/canvas/login/", {
            "iss": CONFIG["issuer"], "target_link_uri": CONFIG["launch"], "login_hint": "opaque",
        })
        self.assertEqual(start.status_code, 302)
        query = parse_qs(urlsplit(start.url).query)
        now = int(time())
        claims = {
            "iss": CONFIG["issuer"], "aud": CONFIG["client_id"], "sub": "student-01",
            "exp": now + 60, "iat": now, "nonce": query["nonce"][0],
            CLAIM + "deployment_id": CONFIG["deployment"], CLAIM + "version": "1.3.0",
            CLAIM + "message_type": "LtiResourceLinkRequest", CLAIM + "target_link_uri": CONFIG["launch"],
            CLAIM + "roles": ["http://purl.imsglobal.org/vocab/lis/v2/membership#Learner"],
            CLAIM + "resource_link": {"id": "assignment-1"},
        }

        def finish(signing_key, fields):
            token = jwt.encode(fields, signing_key, algorithm="RS256", headers={"kid": "test"})
            return self.client.post("/api/canvas/launch/", {"state": query["state"][0], "id_token": token})

        with patch("courses.canvas.jwt.PyJWKClient") as jwks:
            jwks.return_value.get_signing_key_from_jwt.return_value.key = key.public_key()
            self.assertEqual(finish(wrong_key, claims).status_code, 400)
            self.assertEqual(finish(key, claims | {CLAIM + "deployment_id": "unregistered"}).status_code, 403)
            response = finish(key, claims)
            self.assertEqual(response.status_code, 302)
            self.assertIn("lesson=" + CONFIG["lesson"], response.url)
            identity = CanvasIdentity.objects.get()
            self.assertFalse(identity.student.has_usable_password())
            self.assertFalse(identity.student.is_staff)
            self.assertTrue(Enrollment.objects.filter(student=identity.student, course=course).exists())
            self.assertEqual(self.client.get("/api/courses/elementary-algebra/lessons/" + CONFIG["lesson"] + "/").json()[
                "translation_fa"
            ]["topics"], "آشنایی با اعداد طبیعی")
            self.client.cookies["pyoautor_canvas_state"] = query["state"][0]
            self.assertEqual(finish(key, claims).status_code, 400)
