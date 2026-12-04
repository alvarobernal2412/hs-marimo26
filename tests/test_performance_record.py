"""The helpers the performance assignment (`05`) records with: a table's view (filters, sort, search), the cases a time window and a
filter keep, what a chart was drawn with, and reading it back from the history. A small made-up log, never the loan data."""
import json
import sys
import tempfile
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "notebooks" / "lib"))
sys.path.insert(0, str(ROOT / "notebooks"))
sys.path.insert(0, str(ROOT / "notebooks" / "vendor"))
sys.path.insert(0, str(ROOT / "tests"))
import initial_analysis_kit as ak  # noqa: E402
import performance_kit as pk  # noqa: E402
import performance_record as pr  # noqa: E402
from test_log_filter import _CellContext, cell  # noqa: E402,F401  (the `cell` fixture: a running notebook's context)
from test_performance_notebook import small_log  # noqa: E402

mo = pytest.importorskip("marimo")
warnings.filterwarnings("ignore", message=r"init_marimo\(\) was called but patch_marimo_ast_compile")
CASE = ak.CASE_ID


def case_log() -> pd.DataFrame:
    log = small_log()
    cases = ak.build_case_log(log, CASE, ak.ACTIVITY, ak.TIMESTAMP, ak.classify_attributes(log, CASE, ak.ACTIVITY, ak.TIMESTAMP)["case_features"])
    cases = cases.reset_index()
    cases["application_outcome"] = cases[CASE].map(pk.application_outcome(log, CASE, ak.TIMESTAMP, ak.ACTIVITY))
    return cases


def messy() -> pd.DataFrame:
    """A table with missing values, mixed case, ties and a duration, on a filtered (gappy) index."""
    frame = pd.DataFrame({
        CASE: [f"Case_{n}" for n in range(10)],
        "outcome": ["A_Denied", "a_denied", None, "A_Pending", "A_Denied", None, "A_Cancelled", "A_Pending", "A_Denied", "A_Pending"],
        "events": [5, 3, 3, None, 7, 2, 2, 9, 3, 1],
        "duration": pd.to_timedelta([4, 1, 9, 2, None, 3, 8, 5, 6, 7], unit="D"),
    })
    frame["events"] = frame["events"].astype("Float64")
    return frame.iloc[[9, 0, 2, 3, 4, 5, 6, 7, 8, 1]]  # not in order: the index is not a plain range


def marimo_rows(frame, view: dict):
    """The case ids of the rows marimo's own table gives for this request (`mo.ui.table._search`), page size large enough for all."""
    from marimo._plugins.ui._impl.table import SearchTableArgs, SortArgs

    import display_util as du

    table = du.table(frame, page_size=5)
    group = ak._filter_group(view.get("filters") or [])
    sort = [SortArgs(by=s["by"], descending=s["descending"]) for s in view.get("sort") or []] or None
    response = table._search(SearchTableArgs(page_size=100, page_number=0, query=view.get("query") or None, sort=sort, filters=group if group.children else None))
    return [row[CASE] for row in json.loads(response.data)]


def test_the_constants_name_the_notebook_and_its_history():
    assert ak.PERFORMANCE_NOTEBOOK == "performance"
    assert ak.PERFORMANCE_HISTORY_NAME == "Dhana loan application performance"
    assert pk.ACTIVITY_SHORTCUTS == {"A_ application": "A_", "O_ offer": "O_", "W_ workflow": "W_", "All": ""}


# --- the view of a table ---------------------------------------------------------------------------------------------------------


VIEWS = [
    {"filters": [], "sort": [], "query": ""},
    {"filters": [], "sort": [{"by": "events", "descending": True}], "query": ""},  # missing value last
    {"filters": [], "sort": [{"by": "events", "descending": False}], "query": ""},
    {"filters": [], "sort": [{"by": "outcome", "descending": False}], "query": ""},
    {"filters": [], "sort": [{"by": "outcome", "descending": True}, {"by": "events", "descending": False}], "query": ""},
    {"filters": [], "sort": [{"by": "duration", "descending": True}], "query": ""},
    {"filters": [], "sort": [], "query": "a_den"},  # case-insensitive, matches "A_Denied" and "a_denied"
    {"filters": [], "sort": [], "query": "case_7"},
    {"filters": [], "sort": [], "query": "5"},  # numbers and the duration (as days) are searched as text too
    {"filters": [], "sort": [], "query": "zzz"},
    {"filters": ak.case_filter(["A_Denied", "A_Pending"], "outcome"), "sort": [{"by": "events", "descending": True}], "query": "a_"},
    {"filters": ak.case_filter(["A_Denied"], "outcome"), "sort": [{"by": "events", "descending": False}, {"by": "duration", "descending": True}], "query": ""},
    {"filters": [{"type": "condition", "column_id": "events", "operator": ">=", "value": 3, "negate": False}], "sort": [], "query": ""},
    {"filters": [{"type": "condition", "column_id": "gone", "operator": "equals", "value": "x", "negate": False}], "sort": [{"by": "gone", "descending": True}], "query": ""},
]


@pytest.mark.parametrize("view", VIEWS, ids=range(len(VIEWS)))
def test_a_table_view_is_what_marimos_table_shows(view):
    frame = messy()
    shown = pr.table_view(frame, json.dumps(view), rows=100)
    assert list(shown[CASE]) == marimo_rows(frame, view)


def test_a_table_view_keeps_the_columns_and_the_durations_of_the_frame():
    frame = messy()
    shown = pr.table_view(frame, json.dumps(VIEWS[5]))
    assert list(shown.columns) == list(frame.columns) and shown["duration"].dtype == frame["duration"].dtype
    assert shown["duration"].iloc[0] == pd.Timedelta(days=9)
    assert shown["events"].isna().sum() == frame["events"].isna().sum()


def test_a_table_view_is_the_first_rows_only():
    assert len(pr.table_view(messy(), "", rows=4)) == 4
    assert len(pr.table_view(messy(), "{}")) == 10  # no view: the frame itself, first rows


def test_a_view_that_cannot_be_read_shows_the_frame():
    assert list(pr.table_view(messy(), "not json")[CASE]) == list(messy()[CASE])


def test_table_words_say_the_view_in_plain_english():
    view = {"filters": [{"type": "condition", "column_id": "application_outcome", "operator": "equals", "value": "A_Denied", "negate": False}],
        "sort": [{"by": "duration", "descending": True}], "query": "x"}
    assert pr.table_words(json.dumps(view)) == 'application_outcome is A_Denied; sorted by duration, longest first; search "x"'
    assert pr.table_words(json.dumps({"filters": [], "sort": [{"by": "duration", "descending": False}], "query": ""})) == "sorted by duration, shortest first"
    assert pr.table_words(json.dumps({"filters": [], "sort": [{"by": "events", "descending": True}, {"by": "outcome", "descending": False}], "query": ""})) == (
        "sorted by events, largest first, then outcome, smallest first")
    assert pr.table_words(json.dumps({"filters": [], "sort": [], "query": ""})) == ""
    assert pr.table_words("") == "" and pr.table_words("{}") == "" and pr.table_words("nonsense") == ""


# --- following a table -----------------------------------------------------------------------------------------------------------


def _payload(filters=None, query=None, sort=None, page=0):
    payload = {"page_size": 5, "page_number": page}
    if filters is not None:
        payload["filters"] = {"type": "group", "operator": "and", "negate": False, "children": filters}
    if query is not None:
        payload["query"] = query
    if sort is not None:
        payload["sort"] = sort
    return payload


def _page(cell, table, payload):
    return cell.function_registry.get_function(table._id, "search")(payload)


def test_following_a_table_reports_filters_sort_and_search_but_not_paging(cell):
    seen = []
    table = ak.follow_table(mo.ui.table(messy(), page_size=5), seen.append)
    _page(cell, table, _payload())
    _page(cell, table, _payload(page=1))
    assert seen == []
    by_events = [{"by": "events", "descending": True}]
    _page(cell, table, _payload(sort=by_events))
    _page(cell, table, _payload(sort=by_events, page=1))  # paging the sorted table: no change
    _page(cell, table, _payload(sort=by_events, query="den"))
    _page(cell, table, _payload(sort=by_events, query="den", filters=ak.case_filter(["A_Denied"], "outcome")))
    _page(cell, table, _payload())  # everything cleared at once
    view = {"filters": ak.case_filter(["A_Denied"], "outcome")}
    assert seen == [
        {"filters": [], "sort": by_events, "query": ""},
        {"filters": [], "sort": by_events, "query": "den"},
        {"filters": view["filters"], "sort": by_events, "query": "den"},
        {"filters": [], "sort": [], "query": ""},
    ]


def test_following_a_table_gives_the_table_back_and_twice_reports_once(cell):
    seen = []
    table = mo.ui.table(messy(), page_size=5)
    assert ak.follow_table(table, seen.append) is table
    ak.follow_table(table, seen.append)
    _page(cell, table, _payload(query="den"))
    assert len(seen) == 1


def test_a_followed_table_outside_a_running_notebook_reports_nothing():
    seen = []
    table = ak.follow_table(mo.ui.table(messy(), page_size=5), seen.append)
    from marimo._plugins.ui._impl.table import SearchTableArgs

    table._search(SearchTableArgs(page_size=5, page_number=0, query="den"))
    assert seen == []


def test_following_filters_and_the_table_together_each_report_their_own_change(cell):
    filters, views = [], []
    table = ak.follow_table(ak.follow_filters(mo.ui.table(messy(), page_size=5), filters.append), views.append)
    _page(cell, table, _payload(query="den"))
    assert filters == [] and len(views) == 1


# --- the cases a time window and a filter keep -----------------------------------------------------------------------------------


ORIGIN = {"start": "2016-12-20 08:00:00+00:00", "unit": "D"}


def test_keep_cases_without_window_or_filter_keeps_every_case():
    log = case_log()
    text = pr.window_and_filter(None, None, {"filters": [], "sort": [], "query": ""})
    assert pr.keep_cases(log, text).equals(log)


def test_keep_cases_keeps_the_cases_that_lie_completely_inside_the_window():
    log = case_log()
    events = small_log()
    window = [10, 19]
    kept = pr.keep_cases(log, pr.window_and_filter(window, ORIGIN, {}))
    # the same cases as notebook 04's time frame (`ak._events_in_time_frame`)
    expected = ak._events_in_time_frame(events, window, ORIGIN)[CASE].unique()
    assert list(kept[CASE]) == [case for case in log[CASE] if case in expected] and list(kept[CASE]) == ["Application_4", "Application_5"]


def test_keep_cases_applies_filters_and_search_but_sort_only_changes_the_view():
    log = case_log()
    view = {"filters": ak.case_filter(["A_Pending", "A_Denied"], "application_outcome"), "sort": [{"by": "duration", "descending": True}], "query": ""}
    kept = pr.keep_cases(log, pr.window_and_filter(None, None, view))
    assert set(kept["application_outcome"]) == {"A_Pending", "A_Denied"}
    assert list(kept[CASE]) == [c for c, o in zip(log[CASE], log["application_outcome"].fillna("")) if o in ("A_Pending", "A_Denied")]  # original order
    searched = pr.keep_cases(log, pr.window_and_filter(None, None, {**view, "query": "application_3"}))
    assert list(searched[CASE]) == ["Application_3"]
    both = pr.keep_cases(log, pr.window_and_filter([10, 19], ORIGIN, view))  # Application_5 never got an outcome
    assert list(both[CASE]) == ["Application_4"]


def test_a_filter_on_a_column_that_is_not_there_keeps_the_cases():
    log = case_log()
    view = {"filters": ak.case_filter(["x"], "no_such_column"), "sort": [{"by": "nope", "descending": False}], "query": ""}
    assert pr.keep_cases(log, pr.window_and_filter(None, None, view)).equals(log)


def test_a_filter_that_keeps_no_case_gives_an_empty_log():
    log = case_log()
    view = {"filters": ak.case_filter(["nothing"], "application_outcome")}
    assert pr.keep_cases(log, pr.window_and_filter(None, None, view)).empty


def test_keep_cases_reads_its_text_back_from_settings_of_and_ignores_damage():
    log = case_log()
    assert pr.keep_cases(log, "damaged").equals(log) and pr.keep_cases(log, "").equals(log)


# --- the text of a step ----------------------------------------------------------------------------------------------------------


def test_step_text_is_json_with_sorted_keys_and_a_digest_first():
    text = pr.step_text({"b": 1, "a": [1, 2]})
    assert json.loads(text)["a"] == [1, 2] and text.startswith('{"_digest": ')
    assert list(json.loads(text)) == sorted(json.loads(text))
    assert pr.step_text({"a": [1, 2], "b": 1}) == text  # the order of the keys does not matter
    assert pr.step_text(json.loads(text)) == text  # a text read back is the same text


# --- recording: what pmprov compares ---------------------------------------------------------------------------------------------


def _tracker(folder, fresh):
    from tracker import init_marimo

    (folder / "artifacts").mkdir(parents=True, exist_ok=True)
    return init_marimo(
        history_name=ak.PERFORMANCE_HISTORY_NAME, branch_name="main", db_path=str(folder / "provenance.db"),
        artifact_dir=str(folder / "artifacts"), fresh=fresh,
    )


def _session(folder, fresh):
    from provenance_widget.pmprov_adapter import PmprovAdapter

    rt = _tracker(folder, fresh)
    adapter = PmprovAdapter(rt)
    record, state_of = ak.analyst_recorder(rt, adapter)
    return rt, adapter, record, state_of


def _steps(rt):
    rt.storage._executor.submit(lambda: None).result()
    return [step["func_name"] for step in ak._stored_steps(rt)]


def test_two_filters_that_share_their_first_200_characters_are_both_stored_after_a_reopen(tmp_path):
    log = case_log()
    cases = ["Application_" + str(n) + "_with_a_long_name_so_the_filter_text_is_long" for n in range(12)]
    first = {"filters": ak.case_filter(cases + ["one"], "case_concept_name"), "sort": [], "query": ""}
    second = {"filters": ak.case_filter(cases + ["two"], "case_concept_name"), "sort": [], "query": ""}
    plain_a = json.dumps({"filters": first["filters"], "query": "", "sort": []}, sort_keys=True)
    plain_b = json.dumps({"filters": second["filters"], "query": "", "sort": []}, sort_keys=True)
    assert plain_a[:200] == plain_b[:200] and plain_a != plain_b  # what a bare JSON text would have compared

    rt, _, record, _ = _session(tmp_path, fresh=True)
    record(["kept"], pr.keep_cases, log, pr.window_and_filter(None, None, first))
    assert _steps(rt) == ["keep_cases"]

    rt, adapter, record, _ = _session(tmp_path, fresh=False)
    record(["kept"], pr.keep_cases, log, pr.window_and_filter(None, None, first))  # as stored: nothing new
    assert _steps(rt) == ["keep_cases"]
    record(["kept"], pr.keep_cases, log, pr.window_and_filter(None, None, second))  # another filter: stored
    assert _steps(rt) == ["keep_cases", "keep_cases"]
    assert [pr.settings_of(adapter, "keep_cases")["filters"][0]["value"][-1]] == ["two"]


def test_two_settings_of_a_chart_that_share_their_first_200_characters_are_both_stored(tmp_path):
    settings = {"activities": [f"Activity {n:03d} with a long name" for n in range(20)], "axis": "Calendar time", "period": "Monthly"}
    other = {**settings, "period": "Weekly"}
    periods, counts = pd.DataFrame({"period_start": pd.to_datetime(["2020-01-01"])}), pd.DataFrame({"a": [1]})
    rt, _, record, _ = _session(tmp_path, fresh=True)
    record(["chart"], _stub_chart, periods, counts, pr.step_text(settings))
    assert _steps(rt) == ["_stub_chart"]  # waits until it is written: the next session reads it
    rt, _, record, _ = _session(tmp_path, fresh=False)
    record(["chart"], _stub_chart, periods, counts, pr.step_text(other))
    assert _steps(rt) == ["_stub_chart", "_stub_chart"]


def _stub_chart(periods, counts, settings):
    return None


def test_settings_of_returns_what_was_recorded_including_folds_and_colours(tmp_path):
    rt, adapter, record, _ = _session(tmp_path, fresh=True)
    assert pr.settings_of(adapter, "case_load_chart") == {}  # an empty history
    settings = {
        "activities": ["A_Accepted", "Fold 1"], "axis": "Relative time", "colours": {"A_Accepted": "#112233", "Fold 1": "#445566"},
        "folds": {"Fold 1": ["A_Submitted", "A_Concept"]}, "labels": {"A_Accepted": "A_Accepted"}, "period": "Weekly", "window": [2, 9],
    }
    periods, counts = pd.DataFrame({"period_start": pd.to_datetime(["2020-01-01"])}), pd.DataFrame({"a": [1]})
    record(["chart"], _stub_chart, periods, counts, pr.step_text(settings), name="case_load_chart")
    record(["chart"], _stub_chart, periods, counts, pr.step_text({**settings, "window": [3, 4]}), name="case_load_chart")
    got = pr.settings_of(adapter, "case_load_chart")  # the latest
    assert got == {**settings, "window": [3, 4]} and "_digest" not in got
    record(["tab"], pr.choice, tab="Case Log", other=2)
    assert pr.settings_of(adapter, "choice") == {"tab": "Case Log", "other": 2}
    assert pr.settings_of(adapter, "never_recorded") == {}


def test_settings_of_unreadable_text_is_empty(tmp_path):
    rt, adapter, record, _ = _session(tmp_path, fresh=True)
    periods, counts = pd.DataFrame({"a": [1]}), pd.DataFrame({"a": [1]})
    record(["chart"], _stub_chart, periods, counts, "not json at all", name="case_load_chart")
    record(["kept"], pr.keep_cases, case_log(), "[1, 2", name="keep_cases")
    assert pr.settings_of(adapter, "case_load_chart") == {} and pr.settings_of(adapter, "keep_cases") == {}


def test_choice_only_gives_back_what_was_chosen():
    assert pr.choice(tab="Event Tables", value=3) == {"tab": "Event Tables", "value": 3}
    assert pr.choice() == {}


# --- recording only what changed -------------------------------------------------------------------------------------------------


def _changes(folder, fresh):
    rt, adapter, _, _ = _session(folder, fresh)
    return (rt, adapter, *pr.change_recorder(rt, adapter))


def test_a_call_is_recorded_only_when_it_is_not_the_latest_of_its_name(tmp_path):
    rt, _, record, state_of = _changes(tmp_path, True)
    shown = record(["tab"], pr.choice, tab="A", name="events_tab")
    first = state_of("tab")
    record(["other"], pr.choice, tab="A", name="rework_tab")
    assert record(["tab"], pr.choice, tab="A", name="events_tab") is shown and state_of("tab") == first  # the same result, the same state
    assert _steps(rt) == ["events_tab", "rework_tab"]
    record(["tab"], pr.choice, tab="B", name="events_tab")
    record(["tab"], pr.choice, tab="B", name="events_tab")
    record(["tab"], pr.choice, tab="A", name="events_tab")  # A again after B: a step, or opening the notebook again would show B
    assert _steps(rt) == ["events_tab", "rework_tab", "events_tab", "events_tab"] and state_of("tab") != first

    rt, adapter, record, state_of = _changes(tmp_path, False)
    last = adapter.latest_state_id("events_tab")
    record(["other"], pr.choice, tab="C", name="rework_tab")  # something new first
    record(["tab"], pr.choice, tab="A", name="events_tab")  # still the latest of its name: `ak.analyst_recorder` would store it
    assert _steps(rt)[4:] == ["rework_tab"] and state_of("tab") == last


def test_frames_are_compared_whole_in_a_session(tmp_path):
    rt, _, record, _ = _changes(tmp_path, True)
    frame = pd.DataFrame({"n": range(500)})
    changed = frame.assign(n=frame["n"].where(frame["n"] != 250, -1))
    assert str(frame) == str(changed)  # what pmprov compares
    record(["count"], len, frame, name="count")
    record(["count"], len, frame.copy(), name="count")
    record(["count"], len, changed, name="count")
    assert _steps(rt) == ["count", "count"]


def test_the_same_view_of_a_chart_that_was_drawn_again_is_a_new_step(tmp_path):
    import plotly.graph_objects as go

    def view_of_it(figure, view):
        return figure

    def draw(settings):
        return go.Figure(go.Bar(x=[1], y=[1]))

    rt, _, record, _ = _changes(tmp_path, True)
    record(["seen"], view_of_it, record(["chart"], draw, "one", name="chart"), "{}", name="chart_view")
    record(["chart"], draw, "two", name="chart")
    assert len(_steps(rt)) == 3  # waits until they are written: the next session reads them
    rt, _, record, _ = _changes(tmp_path, False)
    figure = record(["chart"], draw, "two", name="chart")
    record(["seen"], view_of_it, figure, "{}", name="chart_view")
    assert _steps(rt) == ["chart", "chart_view", "chart", "chart_view"]
    rt, _, record, _ = _changes(tmp_path, False)
    record(["seen"], view_of_it, record(["chart"], draw, "two", name="chart"), "{}", name="chart_view")
    assert len(_steps(rt)) == 4


def test_a_step_does_not_link_everything_made_before_it(tmp_path):
    """pmprov writes a small file per known output at every step: without a limit, hundreds of steps take seconds each."""
    rt, _, record, _ = _changes(tmp_path, True)
    for number in range(12):
        record(["rows"], lambda view: pd.DataFrame({"n": [view]}), number, name=f"table_{number % 2}")
    assert len(rt._artifact_id_to_latest_state) == 2


def test_a_view_of_a_table_that_was_drawn_with_a_view_keeps_both():
    frame = messy()
    start = {"filters": ak.case_filter(["A_Denied", "A_Pending"], "outcome"), "sort": [{"by": "events", "descending": True}], "query": "a_"}
    view = {"filters": ak.case_filter(["A_Pending"], "outcome"), "sort": [{"by": "duration", "descending": False}], "query": "case_7"}
    whole = pr._within(start, view)
    assert whole["sort"] == [{"by": "duration", "descending": False}, {"by": "events", "descending": True}]
    assert whole["searches"] == ["a_"] and whole["query"] == "case_7"
    narrowed = pr.table_view(frame, pr.table_view_text(start))
    assert list(pr.table_view(frame, pr.table_view_text(whole))[CASE]) == list(pr.table_view(narrowed, pr.table_view_text(view))[CASE]) == ["Case_7"]
    assert pr._within(start, {}) == pr._view(start) and pr._within({}, view) == pr._view(view)
    assert pr.table_words(pr.table_view_text(whole)).endswith('search "a_"; search "case_7"')


def test_a_view_is_not_told_for_columns_the_table_does_not_have():
    view = {"filters": ak.case_filter(["x"], "gone") + ak.case_filter(["y"], "here"), "sort": [{"by": "gone", "descending": True}], "query": ""}
    assert pr._on_columns(view, ["here"]) == {"filters": ak.case_filter(["y"], "here"), "sort": [], "query": ""}


# --- the case load chart ---------------------------------------------------------------------------------------------------------


def _case_load_inputs():
    from case_load_kit import CaseLoadExclusions
    from process_analysis.case_load import filter_periods, prepare_log

    log = small_log()
    prepared = prepare_log(log, case_column=ak.CASE_ID, activity_column=ak.ACTIVITY, timestamp_column=ak.TIMESTAMP, lifecycle_column=ak.LIFECYCLE)
    cache = CaseLoadExclusions(prepared)
    periods = filter_periods(cache.periods("Daily"), prepared.observation_start.date(), prepared.observation_end.date())
    activities = ["A_Create Application", "A_Submitted", "A_Concept"]
    counts = cache.counts([a for a in prepared.activity_labels if a not in activities], "Daily").reindex(columns=activities, fill_value=0)
    return periods, counts, prepared.activity_labels, activities


def test_the_case_load_chart_is_drawn_from_its_settings():
    from process_analysis.case_load_chart import case_load_figure

    periods, counts, labels, activities = _case_load_inputs()
    settings = {"activities": activities, "axis": "Calendar time", "colours": {"A_Concept": "#123456"}, "folds": {}, "labels": dict(labels), "period": "Daily", "window": [1, 4]}
    figure = pr.case_load_chart(periods, counts, pr.step_text(settings))
    shown = periods.iloc[1:5]
    expected = case_load_figure(
        shown, counts.loc[shown.index], "Daily", list(labels), {"A_Concept": "#123456"}, window=(0, 3), activity_labels=labels,
    )
    assert figure.to_json() == expected.to_json()
    whole = pr.case_load_chart(periods, counts, pr.step_text({**settings, "window": None}))
    assert len(whole.data[0].x) >= len(figure.data[0].x)


def test_the_case_load_chart_draws_only_the_selected_activities():
    periods, counts, labels, activities = _case_load_inputs()
    settings = {"activities": activities[:1], "labels": dict(labels), "period": "Daily"}
    figure = pr.case_load_chart(periods, counts, pr.step_text(settings))
    names = {trace.name for trace in figure.data}
    assert any("Create" in str(name) for name in names) and not any("Concept" in str(name) for name in names)


# --- the spectrum ----------------------------------------------------------------------------------------------------------------


def test_the_spectrum_gives_each_line_its_case_id_and_looks_as_before():
    log = small_log()
    segments, _ = pk.spectrum_segments(log, CASE, ak.TIMESTAMP, ak.ACTIVITY, "A_Create Application", "A_Submitted")
    figure = pk.spectrum_figure(segments, "A_Create Application", "A_Submitted", "D")
    trace = figure.data[0]
    assert len(trace.customdata) == len(trace.x) == 3 * len(segments)
    assert list(trace.customdata) == [case for case in segments["case"] for _ in range(3)]  # the gap (None) point has it too
    assert trace.hoverinfo == "skip"  # the lines still show no hover
    assert [value for value in trace.y if value is not None] == [1, 0] * len(segments)
