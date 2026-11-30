"""The guided tutorial `04_tutorial-process-map.py`: the side panel in guide mode over the recorded tutorial, the student's own work
kept only while the app runs (no key, no course server, no consent)."""
import ast
import importlib.util
import re
import warnings
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "notebooks" / "04_tutorial-process-map.py"


def _source():
    return NOTEBOOK.read_text(encoding="utf8")


def _cells():
    return [n for n in ast.parse(_source()).body if isinstance(n, ast.FunctionDef)]


def test_the_notebook_loads_as_a_marimo_app():
    pytest.importorskip("marimo")
    warnings.filterwarnings("ignore")
    spec = importlib.util.spec_from_file_location("tutorial_process_map", NOTEBOOK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # defines the cells, runs none of them
    import marimo

    assert isinstance(module.app, marimo.App)
    assert len(_cells()) > 10


def test_its_header_asks_for_the_marimo_pmprov_with_the_guide_mode():
    header = _source().split("# ///", 2)[1]
    assert '"marimo-pmprov[pdf]>=0.18.0"' in header


def test_the_side_panel_is_the_guide_over_the_recorded_tutorial():
    source = _source()
    assert re.search(r'ProvenancePanel\(\s*source=tutorial_adapter,\s*mode="guide"', source)
    assert 'mode="analyst"' not in source and 'mode="reviewer"' not in source
    assert "kit.fetch_recorded(kit.PROCESS_MAP_TUTORIAL_ZIP, None, None)" in source
    assert "guide_kit.stops_of(tutorial_adapter)" in source
    for call in ("guide_stops(", "guide_at(", "guide_counts(", "guide_reached("):
        assert f"panel.{call}" in source, call


def test_the_sidebar_is_alone_in_its_cell():
    sidebars = [cell for cell in _cells() if "mo.sidebar(" in ast.unparse(cell)]
    assert len(sidebars) == 1
    body = [s for s in sidebars[0].body if not isinstance(s, ast.Return)]
    assert len(body) == 1 and ast.unparse(body[0]) == "mo.sidebar(panel.sidebar())"


def test_the_students_work_stays_on_this_computer_without_a_key_or_a_server():
    source = _source()
    for word in ("PMPROV_SYNC_URL", "Sync(", "KeyBox", "course_server", "session_folder"):
        assert word not in source, word
    assert "guide_kit.tutorial_folder()" in source
    assert 'history_name="Process map tutorial (yours)"' in source
    assert "fresh=False" in source
    assert "ak.analyst_recorder(rt, adapter)" in source
    assert '"progress.json"' in source


def test_the_log_picker_starts_without_a_log_and_is_marked_for_the_road():
    source = _source()
    picker = next(cell for cell in _cells() if "log_picker = mo.ui.dropdown(" in ast.unparse(cell))
    text = ast.unparse(picker)
    assert "allow_select_none=True" in text
    assert "guide_kit.on_log" in source
    assert "kit.guide_mark(mo, 'log', log_picker)" in text  # (ast.unparse writes single quotes)


def test_the_map_is_drawn_as_in_the_assignment_and_marked_for_the_road():
    source = _source()
    assert 'layout="traces"' in source
    assert 'artifact_name="process_map"' in source and 'artifact_name="event_log"' in source
    assert "ak.watch_filters(" in source and "ak.table_filters(" in source and "ak.record_filter(" in source
    assert "mark=" in source and "kit.guide_mark" in source
    assert "guide_kit.on_map" in source and "guide_kit.next_step" in source


def test_the_texts_have_no_long_dashes():
    assert "—" not in _source()
