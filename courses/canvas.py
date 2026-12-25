import secrets
from urllib.parse import urlencode, urlsplit

import jwt
from django.conf import settings
from django.contrib.auth import get_user_model, login
from django.core import signing
from django.db import IntegrityError, transaction
from django.http import HttpResponse, HttpResponseRedirect
from django.utils import timezone
from datetime import timedelta
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_POST

from .models import CanvasIdentity, CanvasLaunch, Enrollment, Lesson


CLAIM = "https://purl.imsglobal.org/spec/lti/claim/"
SALT = "canvas-oidc"
COOKIE = "pyoautor_canvas_state"


def configuration():
    config = settings.PYOAUTOR_CANVAS
    if not all(config.values()):
        return None
    for key in ("issuer", "authorization", "jwks", "launch"):
        url = urlsplit(config[key])
        if url.scheme != "https" or not url.hostname or url.username or url.password or url.fragment:
            return None
    return config


def failure(message, status=400):
    return HttpResponse(
        '<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8">'
        '<title>ورود از کانواس</title><main><h1>ورود از کانواس</h1><p>' + message + '</p></main>',
        status=status,
    )


@csrf_exempt
@require_http_methods(["GET", "POST"])
@never_cache
def initiate(request):
    config = configuration()
    if config is None:
        return failure("اتصال کانواس هنوز پیکربندی نشده است.", 503)
    data = request.POST if request.method == "POST" else request.GET
    if (
        data.get("iss") != config["issuer"]
        or data.get("client_id", config["client_id"]) != config["client_id"]
        or data.get("target_link_uri") != config["launch"]
        or not 0 < len(data.get("login_hint", "")) <= 4096
        or len(data.get("lti_message_hint", "")) > 4096
    ):
        return failure("درخواست ورود معتبر نیست.")
    nonce = secrets.token_urlsafe(32)
    state = signing.dumps(nonce, salt=SALT)
    query = {
        "scope": "openid", "response_type": "id_token", "response_mode": "form_post",
        "prompt": "none", "client_id": config["client_id"], "redirect_uri": config["launch"],
        "login_hint": data["login_hint"], "state": state, "nonce": nonce,
    }
    if data.get("lti_message_hint"):
        query["lti_message_hint"] = data["lti_message_hint"]
    response = HttpResponseRedirect(config["authorization"] + "?" + urlencode(query))
    response.set_cookie(COOKIE, state, max_age=300, secure=True, httponly=True, samesite="None", path="/api/canvas/")
    return response


def verified_claims(token, config):
    key = jwt.PyJWKClient(config["jwks"], timeout=5).get_signing_key_from_jwt(token)
    return jwt.decode(
        token, key.key, algorithms=["RS256"], issuer=config["issuer"], audience=config["client_id"],
        options={"require": ["iss", "aud", "sub", "exp", "iat", "nonce"]},
    )


@csrf_exempt
@require_POST
@never_cache
def launch(request):
    config = configuration()
    if config is None:
        return failure("اتصال کانواس هنوز پیکربندی نشده است.", 503)
    state, token = request.POST.get("state", ""), request.POST.get("id_token", "")
    if not state or state != request.COOKIES.get(COOKIE) or not 0 < len(token) <= 48000:
        return failure("نشست ورود معتبر نیست. درس را دوباره از کانواس باز کنید.")
    try:
        nonce = signing.loads(state, salt=SALT, max_age=300)
        claims = verified_claims(token, config)
    except (signing.BadSignature, jwt.PyJWTError, ValueError):
        return failure("امضای درخواست کانواس معتبر نیست.")
    roles = claims.get(CLAIM + "roles")
    resource = claims.get(CLAIM + "resource_link")
    subject = claims["sub"]
    if (
        claims["nonce"] != nonce
        or claims.get("azp", config["client_id"]) != config["client_id"]
        or (isinstance(claims["aud"], list) and len(claims["aud"]) > 1 and claims.get("azp") != config["client_id"])
        or claims.get(CLAIM + "deployment_id") != config["deployment"]
        or claims.get(CLAIM + "target_link_uri") != config["launch"]
        or claims.get(CLAIM + "message_type") != "LtiResourceLinkRequest"
        or claims.get(CLAIM + "version") != "1.3.0"
        or not isinstance(roles, list)
        or "http://purl.imsglobal.org/vocab/lis/v2/membership#Learner" not in roles
        or not isinstance(resource, dict) or not isinstance(resource.get("id"), str) or not resource["id"]
        or not isinstance(subject, str) or not 0 < len(subject) <= 255
    ):
        return failure("این پیوند یا نقش کاربری برای ورود به درس مجاز نیست.", 403)
    lesson = Lesson.objects.select_related("course").filter(
        course__slug=config["course"], source_id=config["lesson"], published=True,
    ).first()
    if lesson is None:
        return failure("درس تنظیم‌شده در دسترس نیست.", 503)
    try:
        with transaction.atomic():
            CanvasLaunch.objects.filter(created_at__lt=timezone.now() - timedelta(minutes=10)).delete()
            CanvasLaunch.objects.create(nonce=nonce)
            identity, _ = CanvasIdentity.objects.get_or_create(
                issuer=config["issuer"], client_id=config["client_id"], subject=subject,
            )
            if identity.student_id is None:
                identity = CanvasIdentity.objects.select_for_update().get(pk=identity.pk)
                if identity.student_id is None:
                    identity.student = get_user_model().objects.create_user("canvas-" + secrets.token_hex(18))
                    identity.save(update_fields=["student"])
            if not identity.student.is_active:
                return failure("این حساب غیرفعال است.", 403)
            Enrollment.objects.get_or_create(student=identity.student, course=lesson.course)
            login(request, identity.student, backend="django.contrib.auth.backends.ModelBackend")
    except IntegrityError:
        return failure("این درخواست ورود قبلاً استفاده شده است.")
    response = HttpResponseRedirect("/?" + urlencode({"course": lesson.course.slug, "lesson": lesson.source_id}))
    response.delete_cookie(COOKIE, path="/api/canvas/", samesite="None")
    return response
