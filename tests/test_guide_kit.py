"""The stops of the guided tutorial and the matching of a student's maps (`notebooks/lib/guide_kit.py`)."""
import os
import sys
import warnings
from dataclasses import replace
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "notebooks" / "lib"))
sys.path.insert(0, str(ROOT / "notebooks"))
import bpm_kit as kit  # noqa: E402
import initial_analysis_kit as ak  # noqa: E402

pytest.importorskip("lcm")
pytest.importorskip("provenance_widget")
warnings.filterwarnings("ignore", message=r"init_marimo\(\) was called but patch_marimo_ast_compile")
import guide_kit as gk  # noqa: E402

ZIP = ROOT / "notebooks" / kit.PROCESS_MAP_TUTORIAL_ZIP
TOY, SEPSIS = "data/dfg-example.xes", "data/SepsisCases2020EventLog.xes"
TITLES = [
    "Open the DFG example log", "One case, one trace", "A second trace", "A trace that is already there",
    "The whole log: a prefix tree", "Set-based abstraction", "Last-activity-based: the DFG",
    "Sepsis: the admin subprocess", "Sepsis, set-based",
]


@pytest.fixture(scope="module")
def adapter(tmp_path_factory):
    from provenance_widget.pmprov_adapter import PmprovAdapter
    from provenance_widget.portable import unpack_provenance

    folder = tmp_path_factory.mktemp("tutorial") / "provenance"
    unpack_provenance(ZIP.read_bytes(), folder)
    rt = kit.open_recorded(folder, kit.PROCESS_MAP_TUTORIAL_HISTORY)
    assert rt is not None
    return PmprovAdapter(rt)


@pytest.fixture(scope="module")
def stops(adapter):
    return gk.stops_of(adapter)


@pytest.fixture(scope="module")
def toy():
    return ak.normalise_log(ak.read_log(ROOT / "notebooks" / TOY))


@pytest.fixture(scope="module")
def names(toy):
    return sorted(toy[ak.ACTIVITY].unique())


def _at(current, log=TOY):
    return gk.Progress(current=current, log=log)


def test_nine_stops_in_order(stops):
    assert [s.title for s in stops] == TITLES
    assert stops[0].settings is None and stops[0].log == TOY
    assert all(s.settings is not None for s in stops[1:])
    assert [s.log for s in stops[7:]] == [SEPSIS, SEPSIS]
    assert all(s.settings["activity_column"] == "folded_activity" for s in stops[7:])
    assert set(stops[1].settings) == set(gk.SETTING_KEYS)
    assert stops[1].settings["case_notion"] == ak.CASE_ID


def test_annotations_of_a_stop(stops, adapter):
    assert len(stops[4].annotations) == 6 and len(stops[1].annotations) == 1
    ids = {a.annotation_id for node in adapter.get_tree().nodes.values() for a in node.annotations}
    assert all(n in ids for s in stops for n in s.annotations)


def test_a_stop_is_reached_by_its_settings(stops, toy, names):
    target = stops[1]
    progress, reached, message = gk.on_map(_at(1), stops, toy, dict(target.settings), names)
    assert reached == 1 and progress.current == 2 and progress.detours == 0 and progress.steps == 1


def test_the_filter_counts_by_events(stops, toy, names):
    settings = dict(stops[4].settings)
    same = {**settings, "filter": ak.case_filter(["c1", "c2", "c3", "c4"])}
    assert gk.on_map(_at(4), stops, toy, same, names)[1] == 4
    other = {**settings, "filter": ak.case_filter(["A"], column=ak.ACTIVITY)}
    progress, reached, message = gk.on_map(_at(4), stops, toy, other, names)
    assert reached is None and progress.detours == 1 and "keeps the cases" in message


def test_all_activities_selected_is_none(stops, toy, names):
    assert stops[1].settings["activities"] is None
    drawn = {**stops[1].settings, "activities": ["A", "K", "L", "Z"]}
    assert gk.same_map(drawn, stops[1].settings, names)
    assert not gk.same_map({**drawn, "activities": ["A"]}, stops[1].settings, names)


def test_an_earlier_stop_is_named(stops, toy, names):
    progress, reached, message = gk.on_map(_at(3), stops, toy, dict(stops[1].settings), names)
    assert reached is None and progress.detours == 0 and progress.current == 3
    assert message == ("This is the map of stop 2, “One case, one trace”, which you have passed. "
                       "Its annotations are under Annotations found.")


def test_other_log_is_a_detour(stops, toy, names):
    progress = _at(1, log=SEPSIS)
    now = dict(stops[1].settings)
    assert gk.next_step(progress, stops, now, SEPSIS, toy, names)["targets"] == [{"control": "log"}]
    new, reached, message = gk.on_map(progress, stops, toy, now, names)
    assert reached is None and new.detours == 1 and message.startswith("This map is not the next stop")


def test_a_log_reaches_the_first_stop(stops):
    progress, reached, _ = gk.on_log(gk.Progress(), stops, TOY)
    assert reached == 0 and progress.current == 1 and progress.log == TOY and progress.steps == 1 and progress.drawn is None
    progress, reached, _ = gk.on_log(_at(1), stops, SEPSIS)
    assert reached is None and progress.log == SEPSIS


def test_next_step_order(stops, toy, names):
    now = dict(stops[1].settings)
    wrong = {**now, "map_type": "last_activity_based"}
    nxt = gk.next_step(_at(1), stops, wrong, TOY, toy, names)
    assert nxt["targets"] == [{"control": "abstraction"}] and nxt["label"] == "Set the abstraction to Sequence-based."
    nxt = gk.next_step(_at(1), stops, {**now, "filter": []}, TOY, toy, names)
    assert nxt["label"] == "Filter the case_concept_name column to keep c3, then press Refresh visualization."
    assert nxt["targets"][1] == {"control": "refresh"} and nxt["targets"][0]["artifactName"] == "event_log"
    nxt = gk.next_step(_at(1), stops, now, TOY, toy, names)
    assert nxt == {"label": "Press Refresh visualization.", "targets": [{"control": "refresh"}]}
    nxt = gk.next_step(_at(1), stops, {**now, "activities": ["A"]}, TOY, toy, names)
    assert nxt["label"] == "Select the activities A, K, L and Z."
    nxt = gk.next_step(_at(1), stops, {**now, "show_empty": False}, TOY, toy, names)
    assert nxt["label"] == "Set empty traces as the stop needs."
    nxt = gk.next_step(_at(4), stops, {**stops[4].settings, "filter": ak.case_filter(["c1"])}, TOY, toy, names)
    assert nxt["label"] == "Clear the filter, then press Refresh visualization."
    assert nxt["targets"] == [{"artifactName": "event_log", "granularity": "column", "detail": ak.CASE_ID}, {"control": "refresh"}]
    nxt = gk.next_step(_at(7), stops, now, TOY, toy, names)
    assert nxt["label"] == "Choose “Sepsis cases” in the log picker."


def test_next_step_names_the_wanted_abstraction(stops, toy, names):
    now = {**stops[5].settings, "map_type": "sequence_based"}
    nxt = gk.next_step(_at(5), stops, now, TOY, toy, names)
    assert nxt == {"label": "Set the abstraction to Set-based.", "targets": [{"control": "abstraction"}]}


def test_after_the_last_stop(stops, toy, names):
    progress = _at(9, log=SEPSIS)
    assert gk.next_step(progress, stops, dict(stops[8].settings), SEPSIS, toy, names) == {}
    new, reached, message = gk.on_map(progress, stops, toy, dict(stops[1].settings), names)
    assert reached is None and message == "" and new.detours == 0 and new.steps == 1


def test_progress_round_trip():
    p = gk.Progress(current=3, steps=7, detours=2, log=TOY, drawn={"map_type": "set_based", "activities": None})
    assert gk.Progress.from_json(p.to_json()) == p


@pytest.mark.parametrize("text", ["", "{", "[]", '{"current": "x"}', '{"current": 1}'])
def test_damaged_progress_is_fresh(text):
    assert gk.Progress.from_json(text) == gk.Progress()


def test_tutorial_folder_is_emptied_for_a_new_server(tmp_path):
    (tmp_path / "progress.json").write_text("{}")
    (tmp_path / "provenance").mkdir()
    (tmp_path / "server.pid").write_text("1")
    folder = gk.tutorial_folder(tmp_path)
    assert folder == tmp_path and not (tmp_path / "progress.json").exists() and not (tmp_path / "provenance").exists()
    assert (tmp_path / "server.pid").read_text() == str(os.getpid())
    (tmp_path / "progress.json").write_text("{}")
    gk.tutorial_folder(tmp_path)
    assert (tmp_path / "progress.json").exists()
