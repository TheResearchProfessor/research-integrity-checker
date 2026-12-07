from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "app/streamlit_app.py"


@pytest.mark.parametrize(
    "page",
    [
        "Demonstration",
        "Table Consistency",
        "Statistical Claim",
        "Reference Check",
        "Reporting Checklist",
    ],
)
def test_pages(page):
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    app.sidebar.radio[0].set_value(page).run()
    assert not app.exception
    assert not app.error


@pytest.mark.parametrize("page", ["Table Consistency", "Reference Check", "Reporting Checklist"])
def test_audit_actions(page):
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    app.sidebar.radio[0].set_value(page).run()
    app.button[0].click().run()
    assert not app.exception
    assert not app.error
    assert len(app.metric) == 4


def test_statistics_requires_assumptions():
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    app.sidebar.radio[0].set_value("Statistical Claim").run()
    app.button[0].click().run()
    assert app.metric[3].value == "1"
    app.checkbox[0].check().run()
    app.button[0].click().run()
    assert not app.exception
    assert app.metric[1].value == "1"
