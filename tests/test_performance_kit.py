"""The helpers of the performance lecture (`notebooks/lib/performance_kit.py`): everything is counted in pandas, so a figure carries
bars or one line per shown case, never the events of the log."""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks" / "lib"))
import performance_kit as pk  # noqa: E402

CASE, ACT, TIME = "case_concept_name", "concept_name", "time_timestamp"


@pytest.fixture
def log():
    rows = [
        ("c1", "A", "2016-01-04 08:00"), ("c1", "B", "2016-01-05 08:00"), ("c1", "A", "2016-01-06 08:00"), ("c1", "C", "2016-01-08 08:00"),
        ("c2", "B", "2016-01-04 09:00"),
        ("c3", "A", "2016-01-11 08:00"), ("c3", "C", "2016-01-12 08:00"),
        ("c4", "C", "2016-02-01 08:00"), ("c4", "A", "2016-02-03 08:00"),
    ]
    frame = pd.DataFrame(rows, columns=[CASE, ACT, TIME])
    frame[TIME] = pd.to_datetime(frame[TIME], utc=True)
    return frame


def classes_of(log, classes, case):
    return list(classes[log[CASE] == case])


def test_order_classes_by_position_in_the_case(log):
    classes = pk.order_classes(log, CASE, TIME)
    assert classes_of(log, classes, "c1") == ["first", "middle", "middle", "last"]
    assert classes_of(log, classes, "c2") == ["only"]
    assert classes_of(log, classes, "c3") == ["first", "last"]


def test_order_classes_by_position_among_the_same_activity(log):
    classes = pk.order_classes(log, CASE, TIME, by=ACT)
    assert classes_of(log, classes, "c1") == ["first", "only", "last", "only"]


def test_order_classes_keep_the_log_order_for_ties():
    tied = pd.DataFrame({CASE: ["x", "x"], ACT: ["A", "B"], TIME: pd.to_datetime(["2016-01-01"] * 2, utc=True)})
    assert list(pk.order_classes(tied, CASE, TIME)) == ["first", "last"]


@pytest.mark.parametrize("freq", ["D", "W", "MS"])
def test_arrival_counts_count_every_event_once(log, freq):
    counts = pk.arrival_counts(log, TIME, pk.order_classes(log, CASE, TIME), freq)
    assert counts["events"].sum() == len(log)
    assert set(counts.columns) == {"period", "order_class", "events"}


def test_the_arrival_figure_has_one_stacked_bar_trace_per_class(log):
    figure = pk.arrival_figure(pk.arrival_counts(log, TIME, pk.order_classes(log, CASE, TIME), "W"))
    assert [t.name for t in figure.data] == ["first", "middle", "last", "only"]
    assert figure.layout.barmode == "stack"


def test_per_day_the_arrival_chart_opens_on_the_31_days_up_to_the_last_case_start(log):
    window = pk.arrival_window(log, CASE, TIME, "D")  # c4 starts last, on 1 February
    assert window == [pd.Timestamp("2016-01-01 12:00"), pd.Timestamp("2016-02-01 12:00")]  # half a day around each bar
    figure = pk.arrival_figure(pk.arrival_counts(log, TIME, log[ACT], "D"), x_range=window)
    assert list(figure.layout.xaxis.range) == window
    assert figure.layout.xaxis.rangeslider.visible  # the slider still shows the whole log


@pytest.mark.parametrize("freq", ["W", "MS"])
def test_per_week_or_month_the_arrival_chart_shows_the_whole_log(log, freq):
    assert pk.arrival_window(log, CASE, TIME, freq) is None
    assert pk.arrival_figure(pk.arrival_counts(log, TIME, log[ACT], freq)).layout.xaxis.range is None


def test_the_arrival_window_of_no_events_is_none(log):
    assert pk.arrival_window(log.iloc[:0], CASE, TIME, "D") is None


def test_activity_day_counts(log):
    per_day = pk.activity_day_counts(log, TIME, ACT, "A")
    assert per_day.sum() == 4 and isinstance(per_day.index, pd.DatetimeIndex)
    assert len(pk.activity_load_figure(per_day, "A").data[0].x) == len(per_day)


def test_the_calendar_heatmap_is_twelve_month_grids(log):
    figure = pk.calendar_heatmap(pk.activity_day_counts(log, TIME, ACT, "A"), 2016, "A")
    assert len(figure.data) == 12
    assert all(pd.DataFrame(t.z).shape == (6, 7) for t in figure.data)


def test_available_years():
    per_day = pd.Series([1, 2], index=pd.to_datetime(["2016-03-01", "2017-05-01"]))
    assert pk.available_years(per_day) == [2016, 2017]


def test_case_delays_between_two_activities(log):
    delays = pk.case_delays(log, CASE, TIME, ACT, ("A", "first"), ("C", "last")).set_index("case")["delay"]
    assert delays["c1"] == pytest.approx(4.0) and delays["c3"] == pytest.approx(1.0)
    assert delays["c4"] < 0 and "c2" not in delays.index


def test_case_delays_between_the_first_and_last_event(log):
    delays = pk.case_delays(log, CASE, TIME, ACT, (None, "first"), (None, "last"), unit="h").set_index("case")["delay"]
    assert set(delays.index) == {"c1", "c2", "c3", "c4"}
    assert delays["c2"] == 0 and delays["c3"] == pytest.approx(24.0)


def test_the_delay_histogram_leaves_out_negative_delays_and_says_so(log):
    delays = pk.case_delays(log, CASE, TIME, ACT, ("A", "first"), ("C", "last"))
    figure = pk.delay_histogram(delays, bins=10, unit="D")
    assert sum(figure.data[0].y) == 2
    assert "1 case" in figure.layout.title.text


def test_spectrum_segments_pair_the_source_with_the_next_target(log):
    segments, total = pk.spectrum_segments(log, CASE, TIME, ACT, "A", "C")
    assert total == 2 and list(segments["case"]) == ["c1", "c3"]
    assert segments["target_time"].ge(segments["source_time"]).all()
    assert segments["source_time"].iloc[0] == 0  # c1's A is the first event of the log


def test_spectrum_segments_are_capped(log):
    segments, total = pk.spectrum_segments(log, CASE, TIME, ACT, "A", "C", limit=1)
    assert len(segments) == 1 and total == 2


def test_spectrum_segments_without_a_matching_case(log):
    segments, total = pk.spectrum_segments(log, CASE, TIME, ACT, "B", "C")
    assert total == 1  # c1: B then C
    segments, total = pk.spectrum_segments(log, CASE, TIME, ACT, "C", "B")
    assert segments.empty and total == 0


def test_the_spectrum_figure_draws_one_line_per_case(log):
    segments, _ = pk.spectrum_segments(log, CASE, TIME, ACT, "A", "C")
    figure = pk.spectrum_figure(segments, "A", "C", "D")
    assert len(figure.data[0].x) == 3 * len(segments)


def test_activity_incidence(log):
    incidence = pk.activity_incidence(log, CASE, ACT)
    assert incidence.loc["c1"].to_dict() == {"A": 2, "B": 1, "C": 1}


def test_count_histogram(log):
    figure = pk.count_histogram(pk.activity_incidence(log, CASE, ACT)["A"], "A")
    assert dict(zip(figure.data[0].x, figure.data[0].y)) == {0: 1, 1: 2, 2: 1}


def test_no_helper_changes_its_input(log):
    before = log.copy()
    classes = pk.order_classes(log, CASE, TIME, by=ACT)
    pk.arrival_counts(log, TIME, classes, "W")
    pk.activity_day_counts(log, TIME, ACT, "A")
    pk.case_delays(log, CASE, TIME, ACT, ("A", "first"), ("C", "last"))
    pk.spectrum_segments(log, CASE, TIME, ACT, "A", "C")
    pk.activity_incidence(log, CASE, ACT)
    pd.testing.assert_frame_equal(log, before)


def test_a_spectrum_from_an_activity_to_itself_goes_to_its_next_occurrence(log):
    segments, total = pk.spectrum_segments(log, CASE, TIME, ACT, "A", "A")
    assert total == 1 and list(segments["case"]) == ["c1"]  # only c1 has A twice
    assert (segments["target_time"] > segments["source_time"]).all()



ORIGIN = {"start": "2016-01-04 00:00+00:00", "unit": "D"}


def test_filter_log_keeps_the_cases_that_lie_completely_inside_the_window(log):
    assert set(pk.filter_log(log, CASE, TIME, window=[0, 7], origin=ORIGIN)[CASE]) == {"c1", "c2"}  # c3 starts on 11 Jan, 08:00
    assert set(pk.filter_log(log, CASE, TIME, window=[0, 9], origin=ORIGIN)[CASE]) == {"c1", "c2", "c3"}
    assert set(pk.filter_log(log, CASE, TIME, window=[1, 40], origin=ORIGIN)[CASE]) == {"c3", "c4"}  # c1 and c2 start before 5 Jan


def test_filter_log_without_a_window_or_values_keeps_everything(log):
    pd.testing.assert_frame_equal(pk.filter_log(log, CASE, TIME), log)
    pd.testing.assert_frame_equal(pk.filter_log(log, CASE, TIME, column=ACT, values=[]), log)


def test_filter_log_keeps_the_cases_with_one_of_the_values(log):
    with_goal = log.assign(goal=log[CASE].map({"c1": "Car", "c2": "Home", "c3": "Car", "c4": "Boat"}))
    kept = pk.filter_log(with_goal, CASE, TIME, column="goal", values=["Car", "Boat"])
    assert set(kept[CASE]) == {"c1", "c3", "c4"} and len(kept) == 8


def test_the_arrival_legend_lists_the_classes_from_the_top():
    counts = pd.DataFrame({"period": pd.to_datetime(["2016-01-04"] * 2), "order_class": ["first", "last"], "events": [1, 2]})
    figure = pk.arrival_figure(counts)
    assert figure.layout.legend.traceorder == "normal"
    assert [t.name for t in figure.data] == ["first", "middle", "last", "only"]


def test_the_arrival_figure_coloured_by_activity_has_one_trace_per_activity_most_frequent_first(log):
    counts = pk.arrival_counts(log, TIME, log[ACT], "W")
    figure = pk.arrival_figure(counts, "By activity", legend_title="Activity")
    assert [t.name for t in figure.data] == ["A", "C", "B"]  # A: 4 events, C: 3, B: 2
    assert sum(sum(t.y) for t in figure.data) == len(log)


def test_spectrum_segments_in_calendar_time(log):
    segments, total = pk.spectrum_segments(log, CASE, TIME, ACT, "A", "C", unit=None)
    assert total == 2
    assert segments["source_time"].iloc[0] == pd.Timestamp("2016-01-04 08:00")  # naive UTC, as the other charts
    figure = pk.spectrum_figure(segments, "A", "C", None)
    assert figure.layout.xaxis.title.text == "Date"


def test_application_outcome_is_the_last_outcome_activity_of_each_case(log):
    outcome = pk.application_outcome(log, CASE, TIME, ACT, outcomes=("B", "C"))
    assert outcome.to_dict() == {"c1": "C", "c2": "B", "c3": "C", "c4": "C"}
    assert outcome.name == "application_outcome"


def test_application_outcome_is_missing_for_a_case_without_one(log):
    outcome = pk.application_outcome(log, CASE, TIME, ACT, outcomes=("B",))
    assert outcome["c2"] == "B" and outcome["c1"] == "B" and pd.isna(outcome["c3"]) and pd.isna(outcome["c4"])


def test_activities_with_prefix():
    assert pk.with_prefix(["A_x", "O_y", "W_z", "A_w"], "A_") == ["A_x", "A_w"]
    assert pk.with_prefix(["A_x", "O_y"], "") == ["A_x", "O_y"]


def test_filter_log_keeps_the_given_cases(log):
    assert set(pk.filter_log(log, CASE, TIME, cases=["c2", "c4"])[CASE]) == {"c2", "c4"}
    pd.testing.assert_frame_equal(pk.filter_log(log, CASE, TIME, cases=None), log)


@pytest.mark.parametrize("source, target", [("A_Submitted", "never"), ("never", "A_Submitted"), ("never", "never")])
def test_a_spectrum_of_an_activity_that_does_not_happen_has_no_lines(source, target):
    """The assignment offers the activities of the whole log, also those that no case kept has."""
    from test_performance_notebook import small_log

    for unit in ("D", None):
        segments, total = pk.spectrum_segments(small_log(), "case_concept_name", "time_timestamp", "concept_name", source, target, unit=unit)
        assert total == 0 == len(segments)
        pk.spectrum_figure(segments, source, target, unit)


def test_a_message_figure_says_only_its_text():
    figure = pk.message_figure("Nothing here.")
    assert not figure.data and figure.layout.annotations[0].text == "Nothing here."
