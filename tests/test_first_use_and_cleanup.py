"""Planner/buyer SCOPE WP-7 (first-use guide) and WP-8 (upload folder cleanup, language menu label)."""
import os
import socket
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from dashboard import upload_cleanup
from tests import ui_nav

APP = "dashboard/scenario_planning_app.py"


class FirstUseGuideTests(unittest.TestCase):
    def setUp(self):
        patcher = patch("dashboard.i18n.DEFAULT_LOCALE", "en")
        patcher.start()
        self.addCleanup(patcher.stop)
        deny = patch.object(socket.socket, "connect", side_effect=AssertionError("No network"))
        deny.start()
        self.addCleanup(deny.stop)
        env = patch.dict(os.environ, {"CONTROL_TOWER_AUTOLOAD_DEMO": "1"})
        env.start()
        self.addCleanup(env.stop)
        self.app = AppTest.from_file(APP, default_timeout=240)
        self.app.session_state["ui_locale"] = "en"
        self.app.run()

    def _shown(self) -> bool:
        return any("Getting started: three steps" in str(item.value) for item in self.app.markdown)

    def test_card_shows_closes_stays_closed_and_reopens(self):
        app = self.app
        self.assertFalse(app.exception)
        self.assertTrue(self._shown())
        app.button(key="ui_button_tour_close").click().run()
        self.assertFalse(self._shown())
        app.run()                                   # stays closed after a rerun
        self.assertFalse(self._shown())
        ui_nav.go(app, "risks")
        ui_nav.go(app, "overview")                  # and after a page switch
        self.assertFalse(self._shown())
        app.button(key="ui_user_guide_toggle").click().run()
        app.button(key="ui_guide_button_reopen_tour").click().run()
        self.assertFalse(app.exception)
        self.assertTrue(self._shown())

    def test_language_menu_placeholder_is_short(self):
        menu = self.app.selectbox(key="ui_language_request")
        self.assertEqual(menu.placeholder, "語言 / Language")


class UploadCleanupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def _dir(self, path: Path, age_hours: float = 0.0) -> Path:
        path.mkdir(parents=True)
        (path / "x.csv").write_text("a\n1\n")
        stamp = time.time() - age_hours * 3600
        os.utime(path, (stamp, stamp))
        return path

    def test_only_old_upload_folders_inside_session_folders_are_removed(self):
        old = self._dir(self.root / "supply_chain_copilot_a" / "control_tower_upload_old", 30)
        new = self._dir(self.root / "supply_chain_copilot_a" / "control_tower_upload_new", 1)
        other_prefix = self._dir(self.root / "supply_chain_copilot_a" / "planning_upgrade_runs", 30)
        foreign_session = self._dir(self.root / "someone_else" / "control_tower_upload_x", 30)
        loose = self._dir(self.root / "control_tower_upload_loose", 30)   # not inside a session folder
        removed = upload_cleanup.remove_stale_uploads(self.root)
        self.assertEqual(removed, [old])
        self.assertFalse(old.exists())
        for kept in (new, other_prefix, foreign_session, loose):
            self.assertTrue(kept.exists(), kept)

    def test_links_are_not_followed(self):
        target = self._dir(self.root / "outside" / "control_tower_upload_target", 30)
        session = self.root / "supply_chain_copilot_b"
        session.mkdir()
        link = session / "control_tower_upload_link"
        link.symlink_to(target, target_is_directory=True)
        upload_cleanup.remove_stale_uploads(self.root, now=time.time() + 10 ** 6)
        self.assertTrue(target.exists())

    def test_new_upload_replaces_the_previous_one(self):
        session = self.root / "supply_chain_copilot_c"
        first = self._dir(session / "control_tower_upload_1")
        second = self._dir(session / "control_tower_upload_2")
        self.assertTrue(upload_cleanup.remove_previous_upload(first, session, second))
        self.assertFalse(first.exists())
        self.assertTrue(second.exists())
        # Never the folder just written, nor anything outside the session folder or with another prefix.
        self.assertFalse(upload_cleanup.remove_previous_upload(second, session, second))
        outside = self._dir(self.root / "elsewhere" / "control_tower_upload_9")
        self.assertFalse(upload_cleanup.remove_previous_upload(outside, session, second))
        runs = self._dir(session / "planning_upgrade_runs")
        self.assertFalse(upload_cleanup.remove_previous_upload(runs, session, second))
        self.assertTrue(outside.exists() and runs.exists())
        self.assertFalse(upload_cleanup.remove_previous_upload(None, session, second))


if __name__ == "__main__":
    unittest.main()
