"""`lib/conformance_kit.py`: the conformance checks of notebooks 06 and 07 give what pm4py gives on the whole log."""
import sys
import warnings
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOKS = ROOT / "notebooks"
sys.path.insert(0, str(NOTEBOOKS / "lib"))
pytest.importorskip("pm4py")
import conformance_kit as ck  # noqa: E402
import initial_analysis_kit as ak  # noqa: E402

warnings.filterwarnings("ignore")
C, A, T = ak.CASE_ID, ak.ACTIVITY, ak.TIMESTAMP


@pytest.fixture(scope="module")
def purchasing():
    return ck.load_log(NOTEBOOKS / "data" / "Purchasing-Example.csv")


@pytest.fixture(scope="module")
def sepsis():
    return ck.load_log(NOTEBOOKS / "data" / "SepsisCases2020EventLog.xes")


def pm4py_log(log):
    return log[[C, A, T]].rename(columns={C: ck.PM_CASE, A: ck.PM_ACTIVITY, T: ck.PM_TIME}).astype({ck.PM_CASE: str, ck.PM_ACTIVITY: str})


def test_the_purchasing_log_gets_the_notebooks_column_names(purchasing):
    assert {C, A, T} <= set(purchasing.columns)
    assert isinstance(purchasing[T].dtype, pd.DatetimeTZDtype)
    assert purchasing[C].nunique() == 608


@pytest.mark.parametrize("template", ck.DECLARE_TEMPLATES)
def test_a_constraint_is_checked_as_pm4py_checks_it_on_the_whole_log(sepsis, template):
    pm4py = ck._quiet_pm4py()
    activities = list(sepsis[A].value_counts().index.astype(str))
    for first, second in [(activities[0], activities[1]), (activities[2], activities[0]), (activities[-1], activities[1])]:
        mine = ck.check_declare(sepsis, C, A, T, template, first, second).set_index(C)
        theirs = pm4py.conformance_declare(
            pm4py_log(sepsis), {template: {(first, second): {"support": 1.0, "confidence": 1.0}}}, return_diagnostics_dataframe=True,
        ).set_index("case_id")
        both = mine.join(theirs, how="outer")
        assert len(both) == sepsis[C].nunique()
        assert ((both["fitness"] - both["dev_fitness"]).abs() <= 0.0005).all()
        assert (both["violations"] == both["no_dev_total"]).all() and (both["activations"] == both["no_constr_total"]).all()


def test_a_case_without_either_activity_does_not_violate_a_response():
    log = pd.DataFrame({
        C: ["1", "1", "2", "3", "3"], A: ["x", "y", "z", "x", "z"],
        T: pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-01", "2020-01-01", "2020-01-02"], utc=True),
    })
    checked = ck.check_declare(log, C, A, T, "response", "x", "y").set_index(C)
    assert checked.loc["1", "fitness"] == 1.0 and checked.loc["2", "fitness"] == 1.0 and checked.loc["2", "violations"] == 0 and checked.loc["3", "fitness"] == 0.0
    assert ck.declare_summary(checked) == {"fitness": pytest.approx(2 / 3), "violating": 1, "cases": 3}


def test_the_meaning_of_a_constraint_names_both_activities():
    assert ck.declare_meaning("precedence", "A_Create", "Pay") == "every **Pay** is preceded, earlier in the case, by an **A_Create**"
    assert ck.declare_meaning("response", "Pay", "Ship").endswith("by a **Ship**")


def test_alignments_per_variant_give_pm4pys_fitness_of_the_whole_log(purchasing):
    pm4py = ck._quiet_pm4py()
    activities = list(purchasing[A].value_counts().index.astype(str))[:8]
    traces = ck.restrict(ck.case_traces(purchasing, C, A, T), activities)
    model = ck.discover_bpmn(traces, 0.2)
    result = ck.align(traces, model, max_variants=1000)
    events = pm4py_log(purchasing)
    net, initial, final = pm4py.convert_to_petri_net(model)
    kept = events[events[ck.PM_ACTIVITY].isin(activities)]
    theirs = pm4py.fitness_alignments(kept, net, initial, final)
    # pm4py's log fitness also counts a cost of 1/10000 per silent step; here only the moves of the log and of the model count
    assert result["fitness"] == pytest.approx(theirs["log_fitness"], abs=1e-3)
    assert result["fitting"] == pytest.approx(theirs["percentage_of_fitting_traces"] / 100, abs=1e-9)
    # every variant gets the fitness pm4py's default alignments give it
    from pm4py.algo.conformance.alignments.petri_net import algorithm as alignments
    from pm4py.objects.log.obj import Event, EventLog, Trace

    variants = list(ck.variants(traces)["variant"])
    default = alignments.apply(EventLog([Trace([Event({ck.PM_ACTIVITY: a}) for a in v]) for v in variants]), net, initial, final)
    assert list(result["variants"]["fitness"]) == [round(aligned["fitness"], 3) for aligned in default]
    assert result["aligned_cases"] == 608 and result["aligned_variants"] == result["total_variants"]


def test_only_the_most_frequent_variants_are_aligned_when_asked(purchasing):
    traces = ck.case_traces(purchasing, C, A, T)
    result = ck.align(traces, ck.discover_bpmn(traces, 0.2), max_variants=5)
    assert result["aligned_variants"] == 5 < result["total_variants"]
    assert list(result["variants"]["cases"]) == sorted(result["variants"]["cases"], reverse=True)
    assert "not aligned" in ck.alignment_words(result)
    assert list(ck.variant_options(result).values())[0] in set(result["variants"]["rank"])


def test_an_alignment_is_told_step_by_step():
    table = ck.alignment_table([("a", "a"), (">>", "b"), ("c", ">>"), (">>", None)])
    assert list(table["move"]) == ["log and model", "model only", "log only", "silent step of the model"]


def test_a_model_file_is_read_back(purchasing, tmp_path):
    traces = ck.case_traces(purchasing, C, A, T)
    model = ck.discover_bpmn(traces, 0.2)
    ck._quiet_pm4py().write_bpmn(model, str(tmp_path / "m.bpmn"), auto_layout=False)
    read = ck.read_bpmn((tmp_path / "m.bpmn").read_bytes())
    assert ck.model_activities(read) == ck.model_activities(model)
    with pytest.raises(Exception):
        ck.read_bpmn(b"not a model")


def test_the_model_is_drawn_the_same_way_every_time(sepsis):
    traces = ck.restrict(ck.case_traces(sepsis, C, A, T), list(sepsis[A].value_counts().index.astype(str))[:6])
    model = ck.discover_bpmn(traces, 0.2)
    first, second = ck.bpmn_figure(model, "m"), ck.bpmn_figure(model, "m")
    boxes = [shape for shape in first.layout.shapes if shape.type == "rect"]
    assert len(boxes) == len(ck.model_activities(model))
    assert first.to_json() == second.to_json()


def test_the_data_only_some_events_have_is_folded_into_one_column():
    log = pd.DataFrame({C: ["1", "1", "2"], A: ["x", "y", "x"], "cost": [1.0, None, 3.0], "note": [None, None, None], "org": ["a", "b", "c"]})
    folded = ak.fold_local_data(log)
    assert list(folded["folded_data"]) == [{"cost": 1.0}, None, {"cost": 3.0}]  # not the empty column, not the full ones
    assert list(log.columns) == [C, A, "cost", "note", "org"]  # the log itself is left as it was
    assert list(ak.fold_local_data(folded)["folded_data"]) == list(folded["folded_data"])
