"""`06_lecture-conformance.py` and `07_assignment-conformance.py`: last year's conformance checking notebook as a lecture (Sepsis and the
purchasing example, records nothing) and as an assignment (the course log, every choice recorded)."""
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
    assert defined["event_log"][ak.CASE_ID].nunique() == 1050
    assert len(defined["violating_cases"]) > 0
    assert defined["bpmn_model"] is not None and defined["alignment"]["fitness"] is not None
    assert defined["inspected_variant"].value is not None


def test_the_lecture_offers_sepsis_and_the_purchasing_example_and_records_nothing():
    text = source(LECTURE)
    assert '"data/SepsisCases2020EventLog.xes"' in text and '"data/Purchasing-Example.csv"' in text
    assert "provenance_widget" not in text and "record(" not in text and "pmprov" not in text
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
    # each control starts with what the step of its table or chart recorded
    text = source(ASSIGNMENT)
    for step in ("violating_cases", "violation_inspection", "declare_model", "aligned_variants", "alignment_steps", "bpmn_upload"):
        assert f'pr.settings_of(adapter, "{step}")' in text, step
    assert text.count('charts.settings("bpmn_model")') == 2
    for table in ("violating_cases", "violation_inspection", "declare_model", "aligned_variants", "alignment_steps"):
        assert f'tables.draw(\n        "{table}"' in text or f'tables.draw("{table}"' in text, table
        assert f'tables.now("{table}"' in text, table
    assert 'charts.now("bpmn_model"' in text


def test_the_students_can_remove_the_work_of_the_assignment():
    sys.path.insert(0, str(ROOT / "launcher"))
    import removal

    assert removal.NOTEBOOKS["conformance"] == "07 Assignment - Conformance Checking"
