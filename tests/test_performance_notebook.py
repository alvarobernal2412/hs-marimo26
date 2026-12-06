"""`04_lecture-performance.py`: the performance lecture, run as marimo runs a notebook as a script (`app.run`) on a copy of the
notebooks folder with a small log in place of the domestic declarations (one log of the notebook's picker)."""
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


def small_log() -> pd.DataFrame:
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


DOMESTIC = "data/DomesticDeclarations.parquet"


def run_copy(tmp_path, real=False):
    """Copy the notebooks folder (without the private loan log and the big XES files), put the small log in place of the domestic
    declarations unless `real`, run 04 there."""
    copy = tmp_path / "notebooks"
    shutil.copytree(NOTEBOOKS, copy, ignore=shutil.ignore_patterns(Path(ak.DHANA).name, "*.xes", "__pycache__", "__marimo__", "histories"))
    if not real:
        small_log().to_parquet(copy / DOMESTIC)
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


def test_the_notebook_runs_on_a_small_log(tmp_path):
    outputs, defined = run_copy(tmp_path)
    for figure in ("arrival_chart", "calendar_chart", "delay_chart", "rework_chart"):
        assert defined[figure] is not None, figure
    assert len(defined["event_log"]) == len(small_log())


def test_the_notebook_has_nothing_of_the_loan_applications():
    # the loan applications (and how each one ended, the A_/O_/W_ groups) are for the assignment, not this lecture
    for word in ("DHANA", "MISSING_LOG", "load_event_log", "application_outcome", "ARRIVAL_GROUPS", "Loan application", "loan"):
        assert word not in source(), word


def test_the_notebook_records_nothing():
    source = (NOTEBOOKS / NAME).read_text(encoding="utf8")
    assert "provenance_widget" not in source and "record(" not in source and "pmprov" not in source


def test_the_case_load_of_the_thesis_is_drawn_from_the_same_log(tmp_path):
    outputs, defined = run_copy(tmp_path)
    assert defined["original_log"].events.case_id.nunique() == small_log()[ak.CASE_ID].nunique()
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


def source():
    return (NOTEBOOKS / NAME).read_text(encoding="utf8")


def test_the_filters_at_the_top_keep_the_whole_log_by_default(tmp_path):
    outputs, defined = run_copy(tmp_path)
    assert list(defined["case_window_slider"].value) == [0, defined["time_frame"]["stop"]]
    assert defined["case_filters"] == []
    assert len(defined["event_log"]) == len(defined["full_log"]) == len(small_log())


def test_the_sections_come_in_the_agreed_order():
    text = source()
    headings = ["## Filter the Log", "## Event Tables", "## Rework Analysis", "## Case Arrival-Closure", "### Activity Load", "### Activity Heatmap",
                "### Case Load", "### Delay Histogram", "### Performance Spectrum"]
    places = [text.index(heading) for heading in headings]
    assert places == sorted(places)
    assert "activity_load_figure" not in text  # the activity load chart of an earlier version stays gone


def test_rework_and_event_tables_are_tabs(tmp_path):
    outputs, defined = run_copy(tmp_path)
    text = source()
    for name in ("Occurrences per case", "Most in one case", "Distribution",
                 "Global Attributes", "Local Attributes", "Case Inspection", "Case Log", "Raw Events"):
        assert f'"{name}"' in text
    assert "max_columns=None" in text  # 62 activities with lifecycles: the table must not stop at 50 columns


def test_the_arrival_chart_can_be_coloured_by_activity():
    assert '"Activity with lifecycle"' in source() and "Colour by" in source()


def test_the_case_load_has_no_timeline_of_its_own():
    assert "mo.ui.date_range(" not in source()


def test_the_spectrum_starts_without_activities_and_shows_calendar_time(tmp_path):
    outputs, defined = run_copy(tmp_path)
    assert defined["spectrum_source"].value is None and defined["spectrum_target"].value is None  # no answer given away
    assert "spectrum_chart" not in defined  # drawn once both are chosen
    assert defined["spectrum_unit"].value == ""  # calendar time


def test_the_notebook_does_not_name_a_thesis():
    assert "thesis" not in source().lower()
    assert "thesis" not in (NOTEBOOKS / "04_lecture-performance.css").read_text(encoding="utf8").lower()
    assert "Marcel Hollenstein" in source()


def test_the_case_load_is_as_wide_as_the_other_charts():
    css = (NOTEBOOKS / "04_lecture-performance.css").read_text(encoding="utf8")
    section = css[css.index(".pa-section {"):]
    assert "max-width" not in section[: section.index("}")]  # it stopped at 1320 px while the other charts fill the page



def test_the_case_load_time_window_moves_through_the_periods_of_the_filtered_log(tmp_path):
    outputs, defined = run_copy(tmp_path)
    slider, periods = defined["window_slider"], defined["visible_periods"]
    assert slider.stop == max(1, len(periods) - 1)
    first, last = defined["selected_window"]
    assert len(defined["displayed_periods"]) == last - first + 1
    # the case load is built from the filtered log, so its periods lie inside the time frame kept at the top
    log = defined["event_log"]
    assert defined["original_log"].events.case_id.nunique() == log[ak.CASE_ID].nunique()

def test_the_credit_is_brief():
    assert "(case load visualization by Marcel Hollenstein)" in source() and "master project" not in source()



def test_the_log_is_filtered_through_a_case_log_table(tmp_path):
    outputs, defined = run_copy(tmp_path)
    assert "Cases with" not in source() and "filter_column" not in source()
    case_log = defined["case_log"]
    assert len(case_log) == small_log()[ak.CASE_ID].nunique()
    assert defined["case_table"].data is not None
    # the column filters, as plain data, followed as they change: no button to press
    assert "ak.follow_filters(" in source() and "Apply filter" not in source()


def test_the_arrival_chart_counts_every_event(tmp_path):
    outputs, defined = run_copy(tmp_path)
    assert "arrival_group" not in defined
    assert sum(sum(trace.y) for trace in defined["arrival_chart"].data) == len(defined["event_log"])


def test_the_case_load_counts_each_case_from_its_first_event():
    assert "CaseLoadExclusions(" in source() and "ActivityExclusions(" not in source()
    assert "first selected event" not in source() and "first retained event" not in source()


def test_the_filter_is_described_in_words():
    assert "ak.filter_words(case_filters)" in source() and "ak.filter_text(case_filters)" not in source()


def test_large_tables_are_charted_by_vegafusion(tmp_path):
    # marimo's Visualize and Explore tabs of the case log and the event tables would otherwise stop at 5,000 rows
    assert '"vegafusion>=2.0"' in source() and '"altair>=5.5"' in source()
    run_copy(tmp_path)
    import altair as alt
    assert alt.data_transformers.active == "vegafusion"



def test_the_log_is_chosen_at_the_top_among_the_public_logs(tmp_path):
    outputs, defined = run_copy(tmp_path)
    assert defined["LOGS"] == {"Domestic declarations": DOMESTIC, "Sepsis cases": "data/SepsisCases2020EventLog.xes"}
    assert defined["log_picker"].value == DOMESTIC and defined["LOG_NAME"] == "Domestic declarations"


def test_the_notebook_runs_on_the_domestic_declarations(tmp_path):
    outputs, defined = run_copy(tmp_path, real=True)
    assert defined["full_log"][ak.CASE_ID].nunique() == 10500
    assert not defined["HAS_LIFECYCLE"] and "Activity with lifecycle" not in defined["arrival_colour"].options
    for figure in ("arrival_chart", "calendar_chart", "delay_chart", "rework_chart", "figure"):
        assert defined[figure] is not None, figure
