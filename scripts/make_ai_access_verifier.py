"""Turn an Owner-chosen AI unlock password into Streamlit Secrets values.

Run locally by the Owner only:

    .venv312/bin/python -B -m scripts.make_ai_access_verifier

The password is typed twice without echo and is never printed, stored or
logged. A fresh random 32-byte salt is generated each run. Only the salt and
the scrypt verifier are printed, as two TOML lines to paste into the Streamlit
Cloud app's Secrets. Rerunning the script and replacing both values changes
the password; old values stop working immediately.
"""
from __future__ import annotations

import getpass
import secrets
import sys
from typing import Callable

from src.ai_copilot.cloud_access import password_verifier, verify_ai_access

MIN_PASSWORD_LENGTH = 12
RECOMMENDED_PASSWORD_LENGTH = 16


class VerifierInputRejected(ValueError):
    pass


def make_verifier_settings(password: str, confirmation: str, *,
                           salt: bytes | None = None) -> dict[str, str]:
    """Return the two Secrets values for a confirmed password (fail closed)."""
    if password != confirmation:
        raise VerifierInputRejected("The two entries do not match.")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise VerifierInputRejected(f"Use at least {MIN_PASSWORD_LENGTH} characters.")
    if len(password) > 1024 or password != password.strip():
        raise VerifierInputRejected("Use at most 1024 characters without leading/trailing spaces.")
    salt = secrets.token_bytes(32) if salt is None else salt
    settings = {"AI_ACCESS_SALT_HEX": salt.hex(),
                "AI_ACCESS_SCRYPT_HEX": password_verifier(password, salt).hex()}
    if not verify_ai_access(password, settings):  # Same check the app performs.
        raise VerifierInputRejected("Verifier self-check failed.")
    return settings


def main(prompt: Callable[[str], str] = getpass.getpass, out=sys.stdout, err=sys.stderr) -> int:
    password = prompt("New AI unlock password: ")
    confirmation = prompt("Repeat the password: ")
    short = len(password) < RECOMMENDED_PASSWORD_LENGTH
    try:
        settings = make_verifier_settings(password, confirmation)
    except VerifierInputRejected as exc:
        print(f"Rejected: {exc} Nothing was generated.", file=err)
        return 2
    finally:
        del password, confirmation
    if short:
        print(f"Note: {RECOMMENDED_PASSWORD_LENGTH}+ characters are recommended; the session "
              "lockout does not stop guesses from new browser sessions.", file=err)
    print("# Paste these two lines into the Streamlit Cloud app Secrets:", file=out)
    for name, value in settings.items():
        print(f'{name} = "{value}"', file=out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
