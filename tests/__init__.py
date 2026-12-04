"""Test package setup.

The app loads the extended demo plan automatically on first open (Owner request, 2026-12-04).
Existing UI tests start from the empty state, so automatic loading is off by default here;
tests/test_ui_overview_control_tower.py turns it on explicitly.
"""
import os

os.environ.setdefault("CONTROL_TOWER_AUTOLOAD_DEMO", "0")
