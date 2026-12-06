"""`notebooks/lib/case_load_kit.py`: the case load counts each case from its first event, also when activities before its first
selected one are left out (the vendored visualization started a case at its first selected event)."""
import sys
from pathlib import Path

import pandas as pd

NOTEBOOKS = Path(__file__).resolve().parents[1] / "notebooks"
for folder in (NOTEBOOKS / "lib", NOTEBOOKS / "vendor"):
    sys.path.insert(0, str(folder))
import case_load_kit as ck  # noqa: E402
from process_analysis.case_load import prepare_log  # noqa: E402


def prepared():
    rows = [("c1", "X", "2016-01-01"), ("c1", "Y", "2016-01-03"), ("c1", "Z", "2016-01-06"), ("c2", "X", "2016-01-02"), ("c2", "Z", "2016-01-04")]
    events = pd.DataFrame(rows, columns=["case", "activity", "time"])
    return prepare_log(events, case_column="case", activity_column="activity", timestamp_column="time", lifecycle_column=None)


def spans(intervals):
    return sorted((r.case_id, str(r.interval_start.date()), str(r.interval_end.date()), r.next_activity) for r in intervals.itertuples())


def test_a_case_counts_from_its_first_event_to_its_first_selected_one():
    log = ck.exclude_from_case_start(prepared(), {"X", "Y"})  # only Z selected: the outcome, last event of every case
    assert spans(log.intervals) == [("c1", "2016-01-01", "2016-01-06", "Z"), ("c2", "2016-01-02", "2016-01-04", "Z")]


def test_between_selected_activities_nothing_changes():
    log = ck.exclude_from_case_start(prepared(), {"X"})
    assert spans(log.intervals) == [
        ("c1", "2016-01-01", "2016-01-03", "Y"), ("c1", "2016-01-03", "2016-01-06", "Z"), ("c2", "2016-01-02", "2016-01-04", "Z"),
    ]


def test_without_exclusions_it_is_the_prepared_log_itself():
    log = prepared()
    assert ck.exclude_from_case_start(log, set()) is log


def test_the_cache_uses_the_rule():
    cache = ck.CaseLoadExclusions(prepared())
    assert len(cache.prepare({"X", "Y"}).intervals) == 2
    assert int(cache.counts({"X", "Y"}, "Daily").loc[pd.Timestamp("2016-01-03", tz="UTC"), "Z"]) == 2


# --- the choices of the assignment -----------------------------------------------------------------------------------------------


def loads():
    rows = [("c1", "X", "2016-01-01"), ("c1", "Y", "2016-01-03"), ("c1", "Z", "2016-01-06"), ("c2", "X", "2016-01-02"), ("c2", "Z", "2016-01-04")]
    events = pd.DataFrame(rows, columns=["case", "activity", "time"])
    return events, ck.CaseLoads(events, "case", "activity", "time", None)


CHOICES = {"axis": "Calendar time", "period": "Daily", "activities": ["X", "Y", "Z"], "folds": {}}


def test_periods_and_counts_are_read_from_the_choices():
    events, all_loads = loads()
    load = all_loads.of(events)
    assert all_loads.of(events) is load
    for axis in ck.AXES:
        for folds, activities in (({}, ["X", "Y", "Z"]), ({}, ["Z"]), ({}, []), ({"XY": ["X", "Y"]}, ["XY", "Z"])):
            choices = {**CHOICES, "axis": axis, "folds": folds, "activities": activities}
            assert load.counts(choices).index.equals(load.periods(choices).index)
    assert int(load.counts({**CHOICES, "activities": ["Z"]})["Z"].sum()) == 4 + 2  # midnights in c1 and in c2


def test_a_part_of_the_log_keeps_all_activities():
    events, all_loads = loads()
    part = all_loads.of(events[events["case"] == "c2"])
    assert list(part.labels(CHOICES)) == ["X", "Y", "Z"]
    assert list(part.labels({**CHOICES, "folds": {"XY": ["X", "Y"]}})) == ["XY", "Z"]


def test_recorded_choices_come_back_as_far_as_they_are_possible():
    defaults, names = {**CHOICES, "activities": ["X"]}, ["X", "Y", "Z"]
    folds = {"XY": ["X", "Y"]}
    saved = {"axis": "Relative time", "period": "Weekly", "activities": ["XY", "Z"], "folds": folds}
    assert ck.choices_of(saved, names, defaults) == saved
    assert ck.choices_of({}, names, defaults) == defaults
    assert ck.choices_of({**saved, "activities": []}, names, defaults)["activities"] == []
    assert ck.choices_of({**saved, "activities": ["gone"]}, names, defaults)["activities"] == ["X"]
    assert ck.choices_of({**saved, "folds": {"F": ["gone", "X"], "X": ["Y", "Z"]}}, names, defaults)["folds"] == {}
    assert ck.choices_of({"axis": 3, "period": None, "activities": "X", "folds": []}, names, defaults) == defaults


# --- the time window shown first -------------------------------------------------------------------------------------------------

def days(count):
    starts = pd.date_range("2018-01-01", periods=count, freq="D", tz="UTC")
    return pd.DataFrame({"period_start": starts}, index=pd.Index(starts + pd.Timedelta(days=1), name="snapshot"))


def test_the_first_window_ends_with_the_last_case_start_not_on_the_cases_still_closing_after_it():
    periods = days(100)
    assert ck.busy_window(periods, "Daily", pd.Timestamp("2018-02-28 15:00", tz="UTC")) == (28, 58)  # 28 Feb is period 58
    assert ck.busy_window(periods, "Daily", pd.Timestamp("2018-01-05", tz="UTC")) == (0, 4)  # fewer periods than a window


def test_without_a_tail_or_a_start_the_window_is_the_last_periods():
    periods = days(40)
    assert ck.busy_window(periods, "Daily", pd.Timestamp("2018-06-01", tz="UTC")) == (9, 39)  # after the periods shown
    assert ck.busy_window(periods, "Daily", None) == (9, 39)
    assert ck.busy_window(periods, "Daily", pd.Timestamp("2017-06-01", tz="UTC")) == (9, 39)  # before them


def test_relative_time_and_no_periods_keep_the_vendored_window():
    assert ck.busy_window(days(40), "Daily", pd.Timestamp("2018-01-05", tz="UTC"), relative=True) == (0, 30)
    assert ck.busy_window(days(0), "Daily", None) == (0, 0)


def test_the_last_case_start_is_the_latest_first_event_of_a_case():
    assert ck.last_case_start(prepared()) == pd.Timestamp("2016-01-02", tz="UTC")
