"""Stage 7 WP7.4: Owner-side password verifier helper (no real password used)."""
import io
import unittest

from scripts import make_ai_access_verifier as helper
from src.ai_copilot.cloud_access import verify_ai_access

PASSWORD = "correct-horse-battery-staple"


class AIAccessVerifierHelperTests(unittest.TestCase):
    def run_main(self, first, second):
        answers = iter((first, second))
        out, err = io.StringIO(), io.StringIO()
        code = helper.main(prompt=lambda _: next(answers), out=out, err=err)
        return code, out.getvalue(), err.getvalue()

    def test_output_unlocks_with_the_chosen_password_only(self):
        code, out, err = self.run_main(PASSWORD, PASSWORD)
        self.assertEqual(code, 0, err)
        self.assertNotIn(PASSWORD, out + err)
        lines = [line for line in out.splitlines() if not line.startswith("#")]
        settings = dict(line.replace('"', "").split(" = ") for line in lines)
        self.assertEqual(set(settings), {"AI_ACCESS_SALT_HEX", "AI_ACCESS_SCRYPT_HEX"})
        self.assertTrue(verify_ai_access(PASSWORD, settings))
        self.assertFalse(verify_ai_access(PASSWORD + "x", settings))

    def test_each_run_uses_a_fresh_salt(self):
        first = helper.make_verifier_settings(PASSWORD, PASSWORD)
        second = helper.make_verifier_settings(PASSWORD, PASSWORD)
        self.assertNotEqual(first["AI_ACCESS_SALT_HEX"], second["AI_ACCESS_SALT_HEX"])
        self.assertNotEqual(first["AI_ACCESS_SCRYPT_HEX"], second["AI_ACCESS_SCRYPT_HEX"])

    def test_mismatch_short_or_padded_password_generates_nothing(self):
        for first, second in ((PASSWORD, PASSWORD + "!"), ("short-pass", "short-pass"),
                              (" " + PASSWORD, " " + PASSWORD)):
            with self.subTest(first=len(first)):
                code, out, err = self.run_main(first, second)
                self.assertEqual(code, 2)
                self.assertEqual(out, "")
                self.assertNotIn(first.strip(), err)

    def test_shorter_than_recommended_is_allowed_with_note(self):
        code, out, err = self.run_main("twelve-chars", "twelve-chars")
        self.assertEqual(code, 0)
        self.assertIn("recommended", err)
        self.assertNotIn("twelve-chars", out + err)


if __name__ == "__main__":
    unittest.main()
