import re
import time

import pytest
from django.core import mail
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import OneTimeToken, User, UserSession
from apps.audit.models import AuditLog
from apps.security import services as mfa

from .conftest import STRONG, enable_totp, login_as, make_user

pytestmark = pytest.mark.django_db


def register(client, **overrides):
    data = {"first_name": "Ana", "last_name": "Rivera", "email": "new@example.com", "password": STRONG,
            "password_confirm": STRONG, "accept_terms": True}
    data.update(overrides)
    return client.post("/api/auth/register/", data, format="json")


def token_from_last_email(path):
    body = mail.outbox[-1].body
    return re.search(rf"{path}\?token=([\w\-]+)", body).group(1)


class TestRegistration:
    def test_valid_registration_sends_verification(self, api):
        r = register(api)
        assert r.status_code == 201
        user = User.objects.get(email="new@example.com")
        assert not user.email_verified and user.role == "CUSTOMER"
        assert user.password.startswith("argon2$argon2id$")
        assert "Verifica" in mail.outbox[-1].subject

    @pytest.mark.parametrize("pw,code", [
        ("short1!A", "password_too_short"), ("alllowercase123!", "complexity"), ("NoNumbers!!abcdef", "complexity"),
        ("NoSpecial12345abc", "complexity"),
    ])
    def test_weak_passwords_rejected(self, api, pw, code):
        r = register(api, password=pw, password_confirm=pw)
        assert r.status_code == 400
        assert not User.objects.filter(email="new@example.com").exists()

    def test_common_password_rejected(self, api):
        r = register(api, password="Password123!", password_confirm="Password123!")
        assert r.status_code == 400

    def test_too_long_password_is_explicit_error_not_truncated(self, api):
        pw = "Aa1!" * 70  # 280 chars
        assert register(api, password=pw, password_confirm=pw).status_code == 400

    def test_long_password_manager_password_accepted(self, api):
        pw = "Xy9#" + "q" * 120
        assert register(api, password=pw, password_confirm=pw).status_code == 201

    def test_mismatch_and_terms(self, api):
        assert register(api, password_confirm=STRONG + "x").status_code == 400
        assert register(api, accept_terms=False).status_code == 400

    def test_honeypot_blocks_bots(self, api):
        assert register(api, website="http://spam").status_code == 400

    def test_duplicate_email_does_not_enumerate(self, api, customer):
        r = register(api, email=customer.email.upper())
        assert r.status_code == 201  # identical response to a new registration
        assert User.objects.filter(email__iexact=customer.email).count() == 1
        assert "Ayuda para entrar" in mail.outbox[-1].subject


class TestVerification:
    def test_verify_email_single_use(self, api):
        register(api)
        token = token_from_last_email("/verify-email")
        assert api.post("/api/auth/verify-email/", {"token": token}).status_code == 200
        assert User.objects.get(email="new@example.com").email_verified
        assert api.post("/api/auth/verify-email/", {"token": token}).status_code == 400  # reused

    def test_unverified_cannot_login(self, api):
        make_user("u@example.com", verified=False)
        r = api.post("/api/auth/login/", {"email": "u@example.com", "password": STRONG})
        assert r.status_code == 403 and r.data["code"] == "email_not_verified"


class TestLogin:
    def test_login_success_sets_httponly_session_cookie(self, api, customer):
        r = api.post("/api/auth/login/", {"email": "ANA@example.com", "password": STRONG, "remember_me": True})
        assert r.status_code == 200 and r.data["mfa_required"] is False
        cookie = r.cookies["yb_session"]
        assert cookie["httponly"] and cookie["samesite"] == "Lax"
        assert "access" not in r.data and "token" not in str(r.data).lower()
        assert UserSession.objects.filter(user=customer).count() == 1
        assert api.get("/api/auth/me/").data["email"] == customer.email

    def test_wrong_password_and_unknown_email_same_message(self, api, customer):
        a = api.post("/api/auth/login/", {"email": customer.email, "password": "Wrong!Passw0rd123"})
        b = api.post("/api/auth/login/", {"email": "nobody@example.com", "password": "Wrong!Passw0rd123"})
        assert a.status_code == b.status_code == 401
        assert a.data["detail"] == b.data["detail"]
        assert AuditLog.objects.filter(action="auth.login_failed").count() == 2

    def test_lockout_after_repeated_failures(self, api, customer):
        for _ in range(10):
            api.post("/api/auth/login/", {"email": customer.email, "password": "Wrong!Passw0rd123"})
        r = api.post("/api/auth/login/", {"email": customer.email, "password": STRONG})
        assert r.status_code == 401  # locked even with the right password

    def test_customer_cannot_use_admin_portal_and_vice_versa(self, api, customer, admin_user):
        assert api.post("/api/auth/login/", {"email": customer.email, "password": STRONG, "portal": "admin"}).status_code == 401
        assert api.post("/api/auth/login/", {"email": admin_user.email, "password": STRONG, "portal": "customer"}).status_code == 401

    def test_blocked_user_cannot_login(self, api, customer):
        customer.blocked_at = timezone.now()
        customer.save()
        assert api.post("/api/auth/login/", {"email": customer.email, "password": STRONG}).status_code == 401

    @pytest.mark.throttle
    def test_rate_limit_login(self, api, customer):
        codes = [api.post("/api/auth/login/", {"email": f"x{i}@e.com", "password": "x"}).status_code for i in range(12)]
        assert 429 in codes


class TestPasswordReset:
    def test_reset_flow_single_use_and_revokes_sessions(self, api, customer):
        other = login_as(APIClient(), customer)
        assert other.get("/api/auth/me/").status_code == 200
        api.post("/api/auth/password/forgot/", {"email": customer.email})
        token = token_from_last_email("/reset-password")
        new = "N3w!Secure#Pass2026"
        r = api.post("/api/auth/password/reset/", {"token": token, "password": new, "password_confirm": new})
        assert r.status_code == 200
        assert api.post("/api/auth/password/reset/", {"token": token, "password": new, "password_confirm": new}).status_code == 400
        assert other.get("/api/auth/me/").status_code in (401, 403)  # old session revoked
        assert "contraseña se cambió" in mail.outbox[-1].subject.lower()

    def test_expired_token_rejected(self, api, customer):
        raw = OneTimeToken.issue(customer, "password_reset")
        OneTimeToken.objects.filter(user=customer).update(expires_at=timezone.now() - timezone.timedelta(minutes=1))
        r = api.post("/api/auth/password/reset/", {"token": raw, "password": "N3w!Secure#Pass2026", "password_confirm": "N3w!Secure#Pass2026"})
        assert r.status_code == 400

    def test_forgot_unknown_email_same_response(self, api, customer):
        a = api.post("/api/auth/password/forgot/", {"email": customer.email})
        b = api.post("/api/auth/password/forgot/", {"email": "ghost@example.com"})
        assert a.status_code == b.status_code == 200 and a.data == b.data

    def test_reset_does_not_disable_mfa(self, api, customer):
        enable_totp(customer)
        raw = OneTimeToken.issue(customer, "password_reset")
        new = "N3w!Secure#Pass2026"
        api.post("/api/auth/password/reset/", {"token": raw, "password": new, "password_confirm": new})
        r = api.post("/api/auth/login/", {"email": customer.email, "password": new})
        assert r.data["mfa_required"] is True


class TestMfa:
    def test_totp_login_step_and_replay_protection(self, api, customer):
        totp = enable_totp(customer)
        r = api.post("/api/auth/login/", {"email": customer.email, "password": STRONG})
        assert r.data == {"mfa_required": True, "methods": ["totp"]}
        assert api.get("/api/auth/me/").status_code in (401, 403)  # not logged in yet
        assert api.post("/api/auth/mfa/verify/", {"method": "totp", "code": "000000"}).status_code == 401
        code = totp.now()
        assert api.post("/api/auth/mfa/verify/", {"method": "totp", "code": code}).status_code == 200
        assert api.get("/api/auth/me/").status_code == 200
        # same code cannot be replayed in a new login
        c2 = APIClient()
        c2.post("/api/auth/login/", {"email": customer.email, "password": STRONG})
        assert c2.post("/api/auth/mfa/verify/", {"method": "totp", "code": code}).status_code == 401

    def test_signing_in_again_over_an_open_session_still_completes_mfa(self, api, customer):
        """Regression: a second login in the same browser used to lose the pending MFA step ("attempt expired")."""
        totp = enable_totp(customer)
        api.post("/api/auth/login/", {"email": customer.email, "password": STRONG})
        assert api.post("/api/auth/mfa/verify/", {"method": "totp", "code": totp.now()}).status_code == 200
        old_key = api.session.session_key
        customer.totp_devices.update(last_used_step=0)  # allow a code from the same 30 s window
        assert api.post("/api/auth/login/", {"email": customer.email, "password": STRONG}).data["mfa_required"] is True
        assert api.get("/api/auth/me/").status_code in (401, 403)  # previous session ended
        assert api.post("/api/auth/mfa/verify/", {"method": "totp", "code": totp.now()}).status_code == 200
        assert api.get("/api/auth/me/").status_code == 200
        assert UserSession.objects.get(session_key=old_key).revoked_at is not None

    def test_totp_enrolment_and_recovery_codes(self, customer_client, customer):
        setup = customer_client.post("/api/security/totp/setup/").data
        assert setup["otpauth_uri"].startswith("otpauth://totp/")
        import pyotp

        r = customer_client.post("/api/security/totp/confirm/", {"code": pyotp.TOTP(setup["secret"]).now()})
        assert r.status_code == 200 and len(r.data["recovery_codes"]) == 10
        code = r.data["recovery_codes"][0]
        assert customer.recovery_codes.first().code_hash.startswith("argon2")  # hashed at rest
        c = APIClient()
        c.post("/api/auth/login/", {"email": customer.email, "password": STRONG})
        assert c.post("/api/auth/mfa/verify/", {"method": "recovery_code", "code": code}).status_code == 200
        c2 = APIClient()
        c2.post("/api/auth/login/", {"email": customer.email, "password": STRONG})
        assert c2.post("/api/auth/mfa/verify/", {"method": "recovery_code", "code": code}).status_code == 401  # single use

    def test_totp_secret_encrypted_at_rest(self, customer):
        enable_totp(customer)
        assert len(customer.totp_devices.first().secret_encrypted) > 60  # Fernet token, not a base32 secret

    def test_disable_mfa_requires_recent_auth(self, customer):
        totp = enable_totp(customer)
        c = login_as(APIClient(), customer, recent=False)
        r = c.post("/api/security/totp/disable/", {"code": totp.now()})
        assert r.status_code == 403 and r.data["code"] == "reauth_required"

    def test_admin_without_mfa_is_forced_to_enrol(self, db):
        admin = make_user("newadmin@yalinnettebeauty.com", role="ADMIN")
        c = login_as(APIClient(), admin)
        r = c.get("/api/admin/products/")
        assert r.status_code == 403 and r.data["code"] == "mfa_enrollment_required"
        assert c.post("/api/security/totp/setup/").status_code == 200  # enrolment endpoints remain reachable

    def test_admin_cannot_remove_last_mfa_method(self, admin_client, admin_user):
        import pyotp

        from apps.common import crypto

        secret = crypto.decrypt(admin_user.totp_devices.first().secret_encrypted)
        r = admin_client.post("/api/security/totp/disable/", {"code": pyotp.TOTP(secret).now()})
        assert r.status_code == 400 and r.data["code"] == "mfa_required"


class TestWebAuthn:
    def test_registration_options_bind_rp_and_exclude_existing(self, customer_client):
        r = customer_client.post("/api/security/webauthn/register/begin/")
        assert r.status_code == 200
        assert r.data["rp"]["id"] == "localhost" and r.data["challenge"]
        assert r.data["user"]["name"] == "ana@example.com"
        assert r.data["user"]["id"] != "ana@example.com"  # opaque handle

    def test_challenge_is_single_use_and_bad_credential_rejected(self, customer_client):
        customer_client.post("/api/security/webauthn/register/begin/")
        bad = {"id": "abc", "rawId": "abc", "type": "public-key", "response": {"clientDataJSON": "e30", "attestationObject": "oA"}}
        r1 = customer_client.post("/api/security/webauthn/register/complete/", {"credential": bad, "name": "Key"}, format="json")
        r2 = customer_client.post("/api/security/webauthn/register/complete/", {"credential": bad, "name": "Key"}, format="json")
        assert r1.status_code == r2.status_code == 400

    def test_authentication_challenge_expires(self, customer):
        assert mfa._pop_challenge("auth", "nope") is None
        with pytest.raises(ValueError):
            mfa.authentication_complete("nope", {"id": "x"})


class TestSessions:
    def test_list_and_revoke_other_sessions(self, customer):
        a = login_as(APIClient(), customer)
        b = login_as(APIClient(), customer)
        sessions = a.get("/api/account/sessions/").data
        assert len(sessions) == 2 and sum(s["current"] for s in sessions) == 1
        assert a.post("/api/account/sessions/revoke-others/").data["revoked"] == 1
        assert b.get("/api/auth/me/").status_code in (401, 403)
        assert a.get("/api/auth/me/").status_code == 200

    def test_logout_revokes_session(self, customer_client):
        assert customer_client.post("/api/auth/logout/").status_code == 204
        assert customer_client.get("/api/auth/me/").status_code in (401, 403)

    def test_recent_auth_window(self, customer):
        c = login_as(APIClient(), customer, recent=False)
        assert c.post("/api/auth/reauth/", {"password": "wrong"}).status_code == 400
        assert c.post("/api/auth/reauth/", {"password": STRONG}).status_code == 200
        assert time.time() - c.session["auth_time"] < 5
