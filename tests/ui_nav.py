"""AppTest helpers for the Graphite shell (UI/UX redesign U1).

The top navigation is a segmented control (key ``ui_workspace``) with stable page
identifiers: overview, scenarios, risks, copilot, data. Run loading and the
planning-model selector live on the Data page (Advanced).
"""
from __future__ import annotations

NAV_KEY = "ui_workspace"


def go(app, page: str):
    """Switch to a page and rerun."""
    app.button_group(key=NAV_KEY).set_value(page).run()
    return app


def current_page(app) -> str:
    return app.button_group(key=NAV_KEY).value


def load_run(app, path, page: str = "scenarios"):
    """Open a saved Run from the Data page, then show ``page``."""
    go(app, "data")
    app.text_input(key="ui_published_run_path").set_value(str(path)).run()
    if page != "data":
        go(app, page)
    return app


def run_config(app, config_path: str, page: str = "overview"):
    """Run planning from a JSON configuration on the Data page."""
    go(app, "data")
    app.text_input(key="ui_sequential_config_path").set_value(config_path).run()
    app.button(key="ui_sequential_views_button_10").click().run()
    if page != "data":
        go(app, page)
    return app


def scenario(app) -> str:
    """The active scenario on the Overview or Risks page."""
    return app.button_group(key="sequential_scenario").value
