"""W4: the Cloud Build / Cloud Run config agrees with the code (docs/web_app/GCP_CLOUDBUILD_SETUP_REPORT.md).

Text checks only (no YAML library in the API environment); the YAML syntax is checked separately in the report.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

from api.copilot.service import _STRING_SETTINGS

ROOT = Path(__file__).resolve().parents[2]
CLOUDBUILD = (ROOT / "api" / "cloudbuild.yaml").read_text(encoding="utf-8")
DOCKERFILE = (ROOT / "api" / "Dockerfile").read_text(encoding="utf-8")
DOCKERIGNORE = (ROOT / "api" / "Dockerfile.dockerignore").read_text(encoding="utf-8")
SETTINGS = (ROOT / "api" / "settings.py").read_text(encoding="utf-8")
SECRETS = {"OPENAI_API_KEY": "web-openai-api-key", "AI_ACCESS_SALT_HEX": "web-ai-access-salt-hex",
           "AI_ACCESS_SCRYPT_HEX": "web-ai-access-scrypt-hex", "WEB_SESSION_SECRET": "web-session-secret"}


def flag(name: str) -> str:
    found = re.search(rf"- --{name}=(\S+)", CLOUDBUILD)
    assert found, name
    return found.group(1)


class DeployConfigTests(unittest.TestCase):
    def test_secrets_are_referenced_by_name_only(self):
        pairs = dict(item.split("=", 1) for item in flag("set-secrets").split(","))
        self.assertEqual(pairs, {env: f"{name}:latest" for env, name in SECRETS.items()})
        self.assertNotRegex(CLOUDBUILD, r"sk-[A-Za-z0-9]|[0-9a-f]{32,}")  # no key or verifier value
        self.assertNotIn("secrets versions access", CLOUDBUILD)

    def test_env_names_are_the_ones_the_code_reads(self):
        raw = flag("set-env-vars")
        self.assertTrue(raw.startswith("^@^"))
        names = {item.split("=", 1)[0] for item in raw[3:].split("@")}
        readable = set(_STRING_SETTINGS) | {"AI_REAL_PROVIDER_ENABLED", "AI_PROCESS_DAILY_QUESTION_LIMIT"} | set(
            re.findall(r"os\.environ\.get\(\"(\w+)\"", SETTINGS))
        self.assertLessEqual(names, readable)
        self.assertFalse(names & set(SECRETS))  # a secret never goes in as a plain variable
        # The image sets WEB_COOKIE_SECURE=1, so the API refuses to start without WEB_SESSION_SECRET.
        self.assertIn("WEB_COOKIE_SECURE=1", DOCKERFILE)
        self.assertIn('"WEB_SESSION_SECRET"', SETTINGS)

    def test_service_shape(self):
        self.assertIn("ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8080", DOCKERFILE)
        self.assertEqual(flag("port"), "8080")
        self.assertEqual(flag("max-instances"), "1")  # sessions and jobs are in process memory
        self.assertIn("- --no-cpu-throttling", CLOUDBUILD)  # background job threads
        self.assertEqual(flag("service-account"), "${_RUNTIME_SA}@$PROJECT_ID.iam.gserviceaccount.com")
        self.assertIn("_RUNTIME_SA: web-api-runtime", CLOUDBUILD)
        self.assertIn("serviceAccounts/web-api-deployer@", CLOUDBUILD)
        self.assertEqual(flag("file"), "api/Dockerfile")

    def test_substitutions_are_declared_and_used(self):
        declared = set(re.findall(r"^  (_[A-Z_]+):", CLOUDBUILD, re.MULTILINE))
        used = set(re.findall(r"\$\{(_[A-Z_]+)\}", CLOUDBUILD))
        self.assertEqual(declared, used)

    def test_production_pages_origin_is_deployed(self):
        origin = re.search(r"^  _WEB_ORIGINS: '([^']+)'$", CLOUDBUILD, re.MULTILINE)
        self.assertIsNotNone(origin)
        self.assertEqual(origin.group(1), "https://supplychain-control-tower-dataco.pages.dev")
        self.assertIn("WEB_ORIGINS=${_WEB_ORIGINS}@", flag("set-env-vars"))

    def test_every_copied_folder_is_in_the_build_context(self):
        sources = re.findall(r"^COPY (\S+) ", DOCKERFILE, re.MULTILINE)
        allowed = [line[1:] for line in DOCKERIGNORE.splitlines() if line.startswith("!")]
        for source in sources:
            self.assertTrue(any(source.startswith(prefix) for prefix in allowed), source)
            self.assertTrue((ROOT / source).exists(), source)


if __name__ == "__main__":
    unittest.main()
