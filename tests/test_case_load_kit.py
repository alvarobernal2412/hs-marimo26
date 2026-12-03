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
