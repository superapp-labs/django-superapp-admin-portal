"""The demo account's sign-in security, for Settings › Personal details when the authentication app is installed
(example project only; seed_showcase runs it). Demo data: nothing here reaches a real service.

- its email address, verified, so the sign-in asks for no confirmation mail;
- an authenticator app (a TOTP secret made here): seed_showcase prints the secret and the recovery codes, for the
  sign-in form's second step;
- two passkeys, "Demo MacBook Touch ID" (a passkey) and "Demo YubiKey 5C" (a security key): well-formed answers for
  keys made here and thrown away (demo_credential), so allauth reads them but no device can ever answer for them;
- recovery codes;
- a Google account, connected through a demo app with a made-up client ID that demo_social.py keeps off every list
  of providers, its name and an address at google.example (a reserved name);
- a second session: Safari on an iPhone at 203.0.113.7 (an address kept for documentation), seen 5 hours ago.

Each record carries {"demo": true} (in its data, the app's settings or the account's extra_data) and is made once:
seed_showcase run again keeps them, so the secret and the codes stay the same.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import struct
from dataclasses import dataclass
from datetime import timedelta
from importlib import import_module
from typing import Any

from django.apps import apps
from django.conf import settings
from django.contrib.auth import BACKEND_SESSION_KEY, HASH_SESSION_KEY, SESSION_KEY
from django.utils import timezone

DEMO = {"demo": True}
PASSKEYS = (("Demo MacBook Touch ID", True), ("Demo YubiKey 5C", False))  # (name, passwordless)
GOOGLE_APP = {"name": "Demo Google (signs no one in)", "client_id": "demo-client-id-not-real", "secret": "demo-not-real"}
GOOGLE_ACCOUNT = {"name": "Demo Admin", "email": "demo.admin@google.example"}
SECOND_SESSION_IP = "203.0.113.7"
RP_ID = "localhost"  # where the example runs (http://localhost:8000)
IPHONE_SAFARI = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
    "Version/18.0 Mobile/15E148 Safari/604.1"
)


@dataclass(frozen=True)
class DemoSecurity:
    """What the sign-in form's second step takes: a code from the secret, or one of the recovery codes."""

    totp_secret: str
    recovery_codes: list[str]


def seed_security(user: Any) -> DemoSecurity | None:
    """The demo records for ``user``, when the authentication app (allauth's MFA) is installed; else None."""
    if not apps.is_installed("allauth.mfa"):
        return None
    verified_address(user)
    secret = authenticator_app(user)
    passkeys(user)
    codes = recovery_codes(user)
    if apps.is_installed("allauth.socialaccount.providers.google"):
        google_account(user)
    if apps.is_installed("allauth.usersessions"):
        second_session(user)
    return DemoSecurity(secret, codes)


def verified_address(user: Any) -> None:
    from allauth.account.models import EmailAddress

    EmailAddress.objects.filter(user=user).exclude(email__iexact=user.email).update(primary=False)
    EmailAddress.objects.update_or_create(user=user, email=user.email, defaults={"primary": True, "verified": True})


def authenticator_app(user: Any) -> str:
    from allauth.mfa.models import Authenticator
    from allauth.mfa.totp.internal.auth import TOTP, generate_totp_secret
    from allauth.mfa.utils import decrypt

    app = Authenticator.objects.filter(user=user, type=Authenticator.Type.TOTP).first()
    if app is None:
        app = TOTP.activate(user, generate_totp_secret()).instance
        marked(app)
    return decrypt(app.data["secret"])


def passkeys(user: Any) -> None:
    from allauth.mfa.models import Authenticator

    have = {key.data.get("name") for key in Authenticator.objects.filter(user=user, type=Authenticator.Type.WEBAUTHN)}
    for name, passwordless in PASSKEYS:
        if name not in have:
            Authenticator.objects.create(
                user=user,
                type=Authenticator.Type.WEBAUTHN,
                data={"name": name, "credential": demo_credential(passwordless), **DEMO},
            )


def demo_credential(passwordless: bool) -> dict[str, Any]:
    """A browser's answer to "add a passkey", as allauth stores it, for an EC P-256 key made here whose private half is
    dropped at once: allauth reads its public key and id, and nothing can sign for it."""
    from cryptography.hazmat.primitives.asymmetric import ec
    from fido2 import cbor
    from fido2.cose import ES256

    credential_id = os.urandom(16)
    public_key = dict(ES256.from_cryptography_key(ec.generate_private_key(ec.SECP256R1()).public_key()))
    flags = 0x01 | 0x04 | 0x40  # user present, user verified, credential data included
    auth_data = (
        hashlib.sha256(RP_ID.encode()).digest()
        + struct.pack(">BI", flags, 0)
        + bytes(16)  # no authenticator model (AAGUID)
        + struct.pack(">H", len(credential_id))
        + credential_id
        + cbor.encode(public_key)
    )
    client_data = {"type": "webauthn.create", "challenge": _b64(os.urandom(16)), "origin": f"http://{RP_ID}:8000"}
    return {
        "id": _b64(credential_id),
        "rawId": _b64(credential_id),
        "type": "public-key",
        "response": {
            "clientDataJSON": _b64(json.dumps(client_data).encode()),
            "attestationObject": _b64(cbor.encode({"fmt": "none", "attStmt": {}, "authData": auth_data})),
        },
        "clientExtensionResults": {"credProps": {"rk": passwordless}},
    }


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def recovery_codes(user: Any) -> list[str]:
    from allauth.mfa.recovery_codes.internal.auth import RecoveryCodes

    codes = RecoveryCodes.activate(user)
    marked(codes.instance)
    return codes.get_unused_codes()


def google_account(user: Any) -> None:
    from allauth.socialaccount.models import SocialAccount, SocialApp

    SocialApp.objects.get_or_create(provider="google", settings=DEMO, defaults=GOOGLE_APP)
    if not SocialAccount.objects.filter(user=user, provider="google").exists():
        SocialAccount.objects.create(
            user=user, provider="google", uid="demo-google-account", extra_data={**GOOGLE_ACCOUNT, **DEMO}
        )


def second_session(user: Any) -> None:
    """A signed-in session elsewhere, as allauth.usersessions records one (a session row and its UserSession)."""
    from allauth.usersessions.models import UserSession

    if UserSession.objects.filter(user=user, ip=SECOND_SESSION_IP).exists():
        return
    session = import_module(settings.SESSION_ENGINE).SessionStore()
    session[SESSION_KEY] = str(user.pk)
    session[BACKEND_SESSION_KEY] = "django.contrib.auth.backends.ModelBackend"
    session[HASH_SESSION_KEY] = user.get_session_auth_hash()
    session.create()
    now = timezone.now()
    UserSession.objects.create(
        user=user,
        session_key=session.session_key,
        ip=SECOND_SESSION_IP,
        user_agent=IPHONE_SAFARI,
        created_at=now - timedelta(days=3),
        last_seen_at=now - timedelta(hours=5),
        data=DEMO,
    )


def marked(authenticator: Any) -> None:
    if not authenticator.data.get("demo"):
        authenticator.data.update(DEMO)
        authenticator.save(update_fields=["data"])
