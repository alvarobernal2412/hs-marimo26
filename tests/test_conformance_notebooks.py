"""`06_lecture-conformance.py` and `07_assignment-conformance.py`: last year's conformance checking notebook as a lecture (the Sepsis
log, records nothing) and as an assignment (the course log, every choice recorded). Neither filters the log; their event tables are
those of the initial analysis."""
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import warnings
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOKS = ROOT / "notebooks"
LECTURE, ASSIGNMENT = "06_lecture-conformance.py", "07_assignment-conformance.py"
sys.path.insert(0, str(NOTEBOOKS / "lib"))
import initial_analysis_kit as ak  # noqa: E402

pytest.importorskip("marimo")
pytest.importorskip("pm4py")


def source(name):
    return (NOTEBOOKS / name).read_text(encoding="utf8")


def texts(name):
    """The text the student reads: what the markdown cells say."""
    return "\n".join(re.findall(r'mo\.md\(r?"""(.*?)"""', source(name), flags=re.S))


@pytest.mark.parametrize("name", [LECTURE, ASSIGNMENT])
def test_the_notebook_passes_marimo_check(name):
    done = subprocess.run([sys.executable, "-m", "marimo", "check", "--strict", str(NOTEBOOKS / name)], capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr


def test_the_lecture_runs_on_the_sepsis_log(tmp_path):
    copy = tmp_path / "notebooks"
    shutil.copytree(NOTEBOOKS, copy, ignore=shutil.ignore_patterns(
        Path(ak.DHANA).name, "dhana*", "DomesticDeclarations*", "__pycache__", "__marimo__", "histories"))
    warnings.filterwarnings("ignore")
    spec = importlib.util.spec_from_file_location("lecture_conformance", copy / LECTURE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    before = Path.cwd()
    os.chdir(copy)
    try:
        _, defined = module.app.run()
    finally:
        os.chdir(before)
    assert defined["event_log"][ak.CASE_ID].nunique() == 1050  # the whole log: no time frame, no filter
    assert len(defined["violating_cases"]) > 0
    # the case inspection of the initial analysis: every event, the data only some events have folded into one column
    inspection = defined["event_views"]["inspection"]
    assert len(inspection) == len(defined["event_log"]) and inspection["folded_data"].notna().any()
    # the model is uploaded by default: nothing to align until there is a file
    assert defined["model_source"].value == "Upload a .bpmn file" and defined["bpmn_model"] is None


def test_the_lecture_reads_the_sepsis_log_only_and_records_nothing():
    text = source(LECTURE)
    assert '"data/SepsisCases2020EventLog.xes"' in text and "Purchasing" not in text and "log_picker" not in text
    assert "provenance_widget" not in text and "record(" not in text and "pmprov" not in text
    assert "Inspection of Violating Cases" not in text  # the cases are filtered in the event tables
    for word in ("DHANA", "MISSING_LOG", "load_event_log", "loan"):
        assert word not in text, word


def test_the_assignment_reads_the_course_log_and_saves_under_its_own_name():
    text = source(ASSIGNMENT)
    assert "record([\"full_log\"], load_event_log, ak.DHANA)" in text and "ak.log_is_missing(HERE)" in text
    assert "ak.CONFORMANCE_NOTEBOOK" in text and "ak.CONFORMANCE_HISTORY_NAME" in text and "PERFORMANCE" not in text
    assert ak.CONFORMANCE_NOTEBOOK == "conformance"


def test_the_assignment_text_describes_the_elements_without_naming_the_log():
    words = texts(ASSIGNMENT).lower()
    for word in ("dhana", "loan", "application_outcome", "sepsis", "purchas"):
        assert word not in words, word


def test_every_choice_of_the_assignment_comes_back_from_its_step():
    # each control starts with what the step of its table recorded
    text = source(ASSIGNMENT)
    for step in ("events_tab", "local_attributes", "violating_cases"):
        assert f'pr.settings_of(adapter, "{step}")' in text, step
    tables = ("global_attributes", "local_attributes", "case_inspection", "case_log", "raw_events", "violating_cases")
    for table in tables:
        assert re.search(r'tables\.draw\(\s*"' + table + '"', text), table
        assert f'tables.now("{table}"' in text, table


def test_the_assignment_has_no_filter_discovery_or_model():
    text = source(ASSIGNMENT)
    for gone in ("Filter the Log", "keep_cases", "case_window", "Discover a Declare Model", "BPMN Model", "ck.align(", "charts.", "Select case", "violation_inspection", "Inspection of Violating Cases"):
        assert gone not in text, gone
    assert "ak.fold_local_data(full_log)" in text and 'event_views["inspection"]' in text


def test_the_students_can_remove_the_work_of_the_assignment():
    sys.path.insert(0, str(ROOT / "launcher"))
    import removal

    assert removal.NOTEBOOKS["conformance"] == "07 Assignment - Conformance Checking"
