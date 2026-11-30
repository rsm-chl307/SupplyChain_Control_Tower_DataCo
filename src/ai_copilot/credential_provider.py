"""Runtime-only credential selection for the shared API runner.

This module does not dispatch an API request or grant execution approval.
"""
from __future__ import annotations

import os
from pathlib import Path
import stat
from typing import Literal, Mapping


class CredentialUnavailable(RuntimeError):
    """Safe, non-secret credential availability error."""


class StreamlitSecretsCredential:
    """Read the Cloud credential only when the runner explicitly requests it."""

    def __init__(self, secrets: Mapping[str, object] | None = None) -> None:
        self._secrets = secrets

    def get_api_key(self) -> str:
        try:
            if self._secrets is None:
                import streamlit as st
                secrets = st.secrets
            else:
                secrets = self._secrets
            value = secrets["OPENAI_API_KEY"]
        except Exception:
            raise CredentialUnavailable("OpenAI API key is unavailable in Streamlit Secrets") from None
        if (not isinstance(value, str) or not value or not value.isascii()
                or len(value) > 4096 or any(ord(char) < 33 or ord(char) > 126 for char in value)):
            raise CredentialUnavailable("OpenAI API key is invalid in Streamlit Secrets")
        return value


class LocalValidationFileCredential:
    """Read one owner-owned local test key on demand; never dispatch or cache it."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = path if path is not None else Path.home() / ".config/pc-validation/openai_api_key"

    def get_api_key(self) -> str:
        flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0)
        nofollow = getattr(os, "O_NOFOLLOW", None)
        if nofollow is None:
            raise CredentialUnavailable("Local validation API key file cannot be read safely")
        try:
            descriptor = os.open(self._path, flags | nofollow)
        except OSError:
            raise CredentialUnavailable("Local validation API key file is unavailable") from None
        try:
            info = os.fstat(descriptor)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or info.st_mode & 0o077 or not 1 <= info.st_size <= 4096):
                raise CredentialUnavailable("Local validation API key file is unsafe or invalid")
            raw = os.read(descriptor, 4097)
            if len(raw) != info.st_size:
                raise CredentialUnavailable("Local validation API key file is unsafe or invalid")
        except OSError:
            raise CredentialUnavailable("Local validation API key file cannot be read") from None
        finally:
            os.close(descriptor)
        try:
            value = raw.decode("ascii").rstrip("\r\n")
        except UnicodeDecodeError:
            raise CredentialUnavailable("Local validation API key file is unsafe or invalid") from None
        if (not value.startswith("sk-") or not 20 <= len(value) <= 4096
                or any(ord(char) < 33 or ord(char) > 126 for char in value)):
            raise CredentialUnavailable("Local validation API key file is unsafe or invalid")
        return value


def credential_provider(runtime: Literal["windows", "streamlit_cloud", "local_validation"], *,
                        secrets: Mapping[str, object] | None = None,
                        path: Path | None = None):
    """Select one credential source explicitly; never fall back to another."""
    if runtime == "streamlit_cloud":
        if path is not None:
            raise ValueError("Local path is not valid for Streamlit Secrets")
        return StreamlitSecretsCredential(secrets)
    if runtime == "windows":
        if secrets is not None or path is not None:
            raise ValueError("Local path or Streamlit Secrets cannot be passed to the Windows provider")
        from tools.windows_api_runner.api_runner import WindowsCredentialManager
        return WindowsCredentialManager()
    if runtime == "local_validation":
        if secrets is not None:
            raise ValueError("Streamlit Secrets cannot be passed to local validation")
        return LocalValidationFileCredential(path)
    raise ValueError("Unknown credential runtime")
