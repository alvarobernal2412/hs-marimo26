"""`04_lecture-performance.py`: the performance lecture, run as marimo runs a notebook as a script (`app.run`) on a copy of the
notebooks folder with a small log shaped like the Dhana log (the real one is not public)."""
import importlib.util
import os
import shutil
import subprocess
import sys
import warnings
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOKS = ROOT / "notebooks"
NAME = "04_lecture-performance.py"
sys.path.insert(0, str(NOTEBOOKS / "lib"))
import initial_analysis_kit as ak  # noqa: E402

pytest.importorskip("marimo")


def small_dhana_log() -> pd.DataFrame:
    """Six cases over two years, with the Dhana columns the notebook uses."""
    traces = {
        "Application_1": ["A_Create Application", "A_Submitted", "W_Handle leads", "A_Concept", "A_Accepted", "O_Create Offer", "A_Pending"],
        "Application_2": ["A_Create Application", "A_Submitted", "A_Concept", "A_Accepted", "A_Pending"],
        "Application_3": ["A_Create Application", "A_Concept", "W_Complete application", "W_Complete application", "A_Denied"],
        "Application_4": ["A_Create Application", "A_Submitted", "A_Pending"],
        "Application_5": ["A_Create Application"],
        "Application_6": ["A_Create Application", "A_Submitted", "A_Concept", "A_Cancelled"],
    }
    rows, start = [], pd.Timestamp("2016-12-20 08:00", tz="UTC")
    for number, (case, activities) in enumerate(traces.items()):
        for step, activity in enumerate(activities):
            rows.append({
                ak.CASE_ID: case, ak.ACTIVITY: activity,
                ak.TIMESTAMP: start + pd.Timedelta(days=4 * number + 3 * step, hours=step),
                ak.LIFECYCLE: "start" if activity.startswith("W_") and step % 2 else "complete",
                "org_resource": f"User_{step % 3}", "EventOrigin": activity.split("_")[0],
            })
    log = pd.DataFrame(rows)
    log[ak.ACTIVITY_EXTENDED] = log[ak.ACTIVITY] + "_" + log[ak.LIFECYCLE]
    for column in (ak.CASE_ID, ak.ACTIVITY, ak.LIFECYCLE, "org_resource", "EventOrigin", ak.ACTIVITY_EXTENDED):
        log[column] = log[column].astype("string")
    return log


def run_copy(tmp_path, with_log=True):
    """Copy the notebooks folder (without the private log), optionally write the small log, run 04 there."""
    copy = tmp_path / "notebooks"
    shutil.copytree(NOTEBOOKS, copy, ignore=shutil.ignore_patterns("*.parquet", "*.xes", "__pycache__", "__marimo__", "histories"))
    if with_log:
        small_dhana_log().to_parquet(copy / ak.DHANA)
    warnings.filterwarnings("ignore")
    spec = importlib.util.spec_from_file_location("lecture_performance", copy / NAME)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    before = Path.cwd()
    os.chdir(copy)
    try:
        outputs, defined = module.app.run()
    finally:
        os.chdir(before)
    return outputs, defined


def test_the_notebook_passes_marimo_check():
    done = subprocess.run([sys.executable, "-m", "marimo", "check", "--strict", str(NOTEBOOKS / NAME)], capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr


def test_the_notebook_runs_on_a_small_dhana_shaped_log(tmp_path):
    outputs, defined = run_copy(tmp_path)
    for figure in ("arrival_chart", "activity_load_chart", "calendar_chart", "delay_chart", "spectrum_chart", "rework_chart"):
        assert defined[figure] is not None, figure
    assert len(defined["event_log"]) == len(small_dhana_log())


def test_the_notebook_says_the_log_is_missing(tmp_path):
    outputs, defined = run_copy(tmp_path, with_log=False)
    shown = " ".join(str(getattr(o, "text", "")) for o in outputs)
    assert "The course event log is not on this computer yet" in shown
    assert "event_log" not in defined


def test_the_notebook_records_nothing():
    source = (NOTEBOOKS / NAME).read_text(encoding="utf8")
    assert "provenance_widget" not in source and "record(" not in source and "pmprov" not in source


def test_the_case_load_of_the_thesis_is_drawn_from_the_same_log(tmp_path):
    outputs, defined = run_copy(tmp_path)
    assert defined["original_log"].events.case_id.nunique() == small_dhana_log()[ak.CASE_ID].nunique()
    assert len(defined["figure"].data) > 0  # the thesis's case-load figure (one bar trace per selected activity)
    assert defined["selected_activities"]  # the five highest-ranked activities, as in the thesis notebook


def test_the_case_load_controls_sit_in_the_page_not_in_a_sidebar():
    source = (NOTEBOOKS / NAME).read_text(encoding="utf8")
    assert "mo.sidebar(" not in source and "discover_event_logs" not in source and "column_mapping_panel" not in source
    assert 'css_file="04_lecture-performance.css"' in source and (NOTEBOOKS / "04_lecture-performance.css").is_file()


def test_the_calendar_text_says_how_days_without_events_look():
    source = (NOTEBOOKS / NAME).read_text(encoding="utf8")
    assert "Days without events are white" not in source and "Days without events take the lowest colour" in source


def test_the_case_load_heading_does_not_say_work_in_progress():
    assert "Work in Progress" not in (NOTEBOOKS / NAME).read_text(encoding="utf8")


def test_the_case_load_offers_no_csv_download(tmp_path):
    outputs, defined = run_copy(tmp_path)
    assert "case_load_download" not in defined
    assert "mo.download(" not in (NOTEBOOKS / NAME).read_text(encoding="utf8")


def test_the_activity_heatmap_has_its_own_activity_choice(tmp_path):
    outputs, defined = run_copy(tmp_path)
    assert "### Activity Heatmap" in (NOTEBOOKS / NAME).read_text(encoding="utf8")
    chosen = defined["heatmap_activity"].value
    assert chosen in defined["activities_of"](defined["heatmap_column"])
    assert defined["calendar_chart"].layout.title.text.startswith(f"Occurrences of {chosen} ")
