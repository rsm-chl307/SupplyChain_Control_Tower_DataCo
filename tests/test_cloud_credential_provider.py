"""Offline tests only: fake credentials and no runner/API dispatch."""
import unittest
import sys
import types
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from src.ai_copilot.credential_provider import (
    CredentialUnavailable, LocalValidationFileCredential, StreamlitSecretsCredential,
    credential_provider,
)


class CredentialProviderTests(unittest.TestCase):
    def test_cloud_provider_reads_only_explicit_fake_secret(self):
        fake = "sk-fake-credential-for-offline-unit-test"
        provider = credential_provider("streamlit_cloud", secrets={"OPENAI_API_KEY": fake})
        self.assertEqual(provider.get_api_key(), fake)
        self.assertIsInstance(provider, StreamlitSecretsCredential)

    def test_missing_cloud_secret_fails_closed(self):
        with self.assertRaisesRegex(CredentialUnavailable, "Streamlit Secrets") as caught:
            credential_provider("streamlit_cloud", secrets={}).get_api_key()
        self.assertNotIn("sk-", str(caught.exception))

    def test_invalid_secret_fails_closed(self):
        for value in (None, "", "has spaces", "has\nnewline", 42):
            with self.subTest(value=type(value).__name__):
                with self.assertRaises(CredentialUnavailable):
                    credential_provider("streamlit_cloud", secrets={"OPENAI_API_KEY": value}).get_api_key()

    def test_provider_selection_has_no_fallback(self):
        class FakeWindowsCredentialManager:
            pass

        fake_runner = types.ModuleType("tools.windows_api_runner.api_runner")
        fake_runner.WindowsCredentialManager = FakeWindowsCredentialManager
        fake_package = types.ModuleType("tools.windows_api_runner")
        with patch.dict(sys.modules, {
            "tools.windows_api_runner": fake_package,
            "tools.windows_api_runner.api_runner": fake_runner,
        }):
            self.assertIsInstance(credential_provider("windows"), FakeWindowsCredentialManager)
        with self.assertRaises(ValueError):
            credential_provider("windows", secrets={})
        with self.assertRaises(ValueError):
            credential_provider("unknown")

    def test_local_validation_reads_only_explicit_fake_key_file(self):
        fake = "sk-fake-local-validation-key-only"
        with TemporaryDirectory() as directory:
            path = Path(directory) / "openai_api_key"
            path.write_text(fake + "\n", encoding="ascii")
            path.chmod(0o600)
            provider = credential_provider("local_validation", path=path)
            self.assertIsInstance(provider, LocalValidationFileCredential)
            self.assertEqual(provider.get_api_key(), fake)
            self.assertNotIn(fake, repr(provider))
            self.assertNotIn(fake, repr(provider.__dict__))

    def test_local_validation_missing_key_fails_without_leak(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "missing"
            with self.assertRaisesRegex(CredentialUnavailable, "unavailable") as caught:
                credential_provider("local_validation", path=path).get_api_key()
            self.assertNotIn("sk-", str(caught.exception))

    def test_local_validation_rejects_unsafe_file_and_bad_value(self):
        fake = "sk-fake-local-validation-key-only"
        with TemporaryDirectory() as directory:
            path = Path(directory) / "openai_api_key"
            path.write_text(fake, encoding="ascii")
            path.chmod(0o644)
            with self.assertRaises(CredentialUnavailable):
                credential_provider("local_validation", path=path).get_api_key()
            path.chmod(0o600)
            path.write_text("not-a-key\n", encoding="ascii")
            with self.assertRaises(CredentialUnavailable):
                credential_provider("local_validation", path=path).get_api_key()
            path.write_text(fake, encoding="ascii")
            link = Path(directory) / "link"
            link.symlink_to(path)
            with self.assertRaises(CredentialUnavailable):
                credential_provider("local_validation", path=link).get_api_key()

    def test_local_validation_source_is_explicit(self):
        default = credential_provider("local_validation")
        self.assertEqual(default._path, Path.home() / ".config/pc-validation/openai_api_key")
        with self.assertRaises(ValueError):
            credential_provider("local_validation", secrets={})
        with self.assertRaises(ValueError):
            credential_provider("streamlit_cloud", path=Path("/tmp/unused"))
        with self.assertRaises(ValueError):
            credential_provider("windows", path=Path("/tmp/unused"))


if __name__ == "__main__":
    unittest.main()
