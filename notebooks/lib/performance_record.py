"""What the performance assignment (`05_assignment-performance.py`) records with pmprov, and how it reads it back.

A step's arguments are plain values, or JSON text for anything structured (pmprov flattens nested values). pmprov compares only the
first 200 characters of an argument, and only for the first call of a step name after a notebook is opened again: two texts that share
those would be taken for one step. `step_text` therefore starts every text with a short digest of its whole content.

The view of a table is `{"filters": [...], "sort": [{"by", "descending"}], "query": str}` (what `ak.follow_table` reports): the
column filters narrow the rows, the search box narrows them again (every column, any case), and the sort orders what is left, missing
values last. `table_view` gives the rows marimo's own table shows for it: it calls marimo's code (`_marimo_table`).
"""
from __future__ import annotations

import hashlib
import html
import json
from types import SimpleNamespace

import numpy as np
import pandas as pd

import display_util as du
import initial_analysis_kit as ak

DIGEST = "_digest"  # sorts before every other (lower case) key, so it is in the first characters of a text
_TEXT_ARGUMENTS = ("settings", "window_and_filter", "view")  # the arguments of recorded steps that are JSON text
_NO_VIEW = {"filters": [], "sort": [], "query": ""}
ROWS_STORED = 200  # how many rows of a table its step keeps


# --- the text of a step --------------------------------------------------------------------------------------------------------


def _plain(value):
    return value.item() if hasattr(value, "item") else str(value)


def step_text(data: dict) -> str:
    """`data` as the JSON text a step records: sorted keys, and first of them `_digest`, a hash of all the rest. The same data is
    always the same text, whatever the order of its keys, and a text read back (`json.loads`) gives itself again."""
    body = {key: value for key, value in dict(data).items() if key != DIGEST}
    digest = hashlib.md5(json.dumps(body, sort_keys=True, ensure_ascii=False, default=_plain).encode("utf8")).hexdigest()[:10]
    return json.dumps({**body, DIGEST: digest}, sort_keys=True, ensure_ascii=False, default=_plain)


def _read(text) -> dict:
    """The data of a step's text (or the dict itself) without its digest; {} when it is not a JSON object."""
    if isinstance(text, dict):
        data = dict(text)
    else:
        try:
            data = json.loads(text)
        except (TypeError, ValueError):
            return {}
    if not isinstance(data, dict):
        return {}
    data.pop(DIGEST, None)
    return data


def _view(value) -> dict:
    """The view in `value` (text or dict), complete and well formed; what is missing or damaged is no filter, no sort, no search."""
    data = _read(value)
    sort = [
        {"by": item["by"], "descending": bool(item.get("descending"))}
        for item in data.get("sort") or [] if isinstance(item, dict) and isinstance(item.get("by"), str)
    ] if isinstance(data.get("sort"), list) else []
    query = data.get("query")
    view = {"filters": ak._filters_from(data.get("filters")), "sort": sort, "query": query if isinstance(query, str) else ""}
    searches = data.get("searches")  # earlier searches, whose rows the search box searched again (`_within`)
    searches = [text for text in searches if isinstance(text, str) and text] if isinstance(searches, list) else []
    return {**view, "searches": searches} if searches else view


def _within(start: dict, view: dict) -> dict:
    """The view of the whole table when a table that was drawn with the rows of `start` is shown as `view`: what either keeps out is
    out, and the newest sort comes first."""
    start, view = _view(start), _view(view)
    sorted_by = [item["by"] for item in view["sort"]]
    return _view({
        "filters": start["filters"] + [item for item in view["filters"] if item not in start["filters"]],
        "sort": view["sort"] + [item for item in start["sort"] if item["by"] not in sorted_by],
        "query": view["query"] or start["query"],
        "searches": start.get("searches", []) + ([start["query"]] if start["query"] and view["query"] not in ("", start["query"]) else []),
    })


def _on_columns(view: dict, columns) -> dict:
    """`view` without the filters and sorts of columns that the table does not have (the table ignores them)."""
    columns = {str(column) for column in columns}
    return _view({
        **view, "sort": [item for item in view["sort"] if item["by"] in columns],
        "filters": [item for item in view["filters"] if item.get("type") == "group" or item.get("column_id") in columns],
    })


def window_and_filter(window, origin: dict | None, view: dict) -> str:
    """The argument of `keep_cases`: the time window (`window`: [from, to] in the units of `origin`, `ak.window_origin` of the whole
    log; None for the whole log) and the view of the case log table (`ak.follow_table`'s). A step text (`step_text`)."""
    inside = None if window is None else {"from": int(window[0]), "to": int(window[1]), "origin": dict(origin or {})}
    return step_text({**_view(view), "window": inside})


def table_view_text(view: dict) -> str:
    """The argument of a `table_view` step: the view as a step text."""
    return step_text(_view(view))


# --- marimo's table ------------------------------------------------------------------------------------------------------------


def _marimo_table():
    """marimo 0.25.2's own filter, search and sort of a table (private names, kept in this one place; `tests/test_performance_record.py`
    compares them with `mo.ui.table._search`): `mo.ui.table._apply_filters_query_sort` only reads `self._manager`, so it is
    called on a stand-in holding the manager of the frame."""
    import marimo as mo
    from marimo._plugins.ui._impl.table import SortArgs
    from marimo._plugins.ui._impl.tables.utils import get_table_manager
    from marimo._utils.narwhals_utils import unwrap_narwhals_dataframe

    return mo.ui.table._apply_filters_query_sort, SortArgs, get_table_manager, unwrap_narwhals_dataframe


def _as_displayed(frame: pd.DataFrame) -> pd.DataFrame:
    """The frame as `display_util.table` hands it to marimo: durations as a number of days (so they filter, sort and search so)."""
    converted = du.timedelta_columns(frame)
    if not converted:
        return frame
    frame = frame.copy()
    for column in converted:
        frame[column] = frame[column].dt.total_seconds() / du.SECONDS_PER_DAY
    return frame


def _select(frame: pd.DataFrame, view: dict, sort: bool = True) -> pd.DataFrame:
    """The rows of `frame` that marimo's table shows for `view` (filters, search, and the sort when `sort`), as rows of `frame`."""
    for earlier in view.get("searches", []):
        frame = _select(frame, {"filters": [], "sort": [], "query": earlier})
    if not view["filters"] and not view["query"] and not (sort and view["sort"]):
        return frame
    apply, sort_args, get_table_manager, unwrap = _marimo_table()
    shown = _as_displayed(frame)
    if not shown.index.is_unique:
        shown = shown.reset_index(drop=True)  # rows are found again by their label
    group = ak._filter_group(view["filters"])
    order = [sort_args(by=item["by"], descending=item["descending"]) for item in view["sort"]] if sort else []
    manager = apply(SimpleNamespace(_manager=get_table_manager(shown)), group if group.children else None, view["query"] or None, order or None)
    result = unwrap(manager.data)
    return frame.iloc[shown.index.get_indexer(result.index)]


def table_view(frame: pd.DataFrame, view: str, rows: int = ROWS_STORED) -> pd.DataFrame:
    """The first `rows` rows of `frame` as a table shows them for `view` (its JSON text): filtered (`ak.filter_log`'s conditions),
    searched and sorted by marimo's own code. A column the frame does not have is ignored, as the table ignores it."""
    return _select(frame, _view(view)).head(rows)


def _words_of_sort(items: list[dict]) -> str:
    parts = []
    for item in items:
        if "duration" in item["by"]:
            way = "longest first" if item["descending"] else "shortest first"
        else:
            way = "largest first" if item["descending"] else "smallest first"
        parts.append(f"{item['by']}, {way}")
    return "sorted by " + ", then ".join(parts) if parts else ""


def table_words(view: str) -> str:
    """The view in plain English, for the line above a table: `application_outcome is A_Denied; sorted by duration, longest first;
    search "x"`. Empty text when nothing is set (or the text is not a view)."""
    view = _view(view)
    searches = [f'search "{text}"' for text in (*view.get("searches", []), view["query"]) if text]
    parts = [ak.filter_words(view["filters"]), _words_of_sort(view["sort"]), *searches]
    return "; ".join(part for part in parts if part)


# --- the cases that are kept ---------------------------------------------------------------------------------------------------


def _inside(case_log: pd.DataFrame, window: dict) -> pd.Series:
    """The cases that lie completely inside the window (as `ak._events_in_time_frame`): their first and last time (the case log's
    `start_time` and `end_time`) are inside it. A window that cannot be read, or a case log without those times, keeps every case."""
    origin = window.get("origin") or {}
    try:
        start = pd.Timestamp(origin["start"]) + pd.Timedelta(window["from"], origin["unit"])
        end = pd.Timestamp(origin["start"]) + pd.Timedelta(window["to"], origin["unit"])
        starts, ends = case_log["start_time"], case_log["end_time"]
    except (KeyError, TypeError, ValueError):
        return pd.Series(True, index=case_log.index)
    zone = getattr(starts.dt, "tz", None)
    if zone is None and start.tzinfo is not None:  # a case log in naive UTC
        start, end = start.tz_convert("UTC").tz_localize(None), end.tz_convert("UTC").tz_localize(None)
    elif zone is not None and start.tzinfo is None:
        start, end = start.tz_localize(zone), end.tz_localize(zone)
    return starts.ge(start) & ends.le(end)


def keep_cases(case_log: pd.DataFrame, window_and_filter: str) -> pd.DataFrame:
    """The case log that is kept: the cases completely inside the time window (as notebook 04's time frame) that the case log table's
    filters and search keep, in the order of `case_log`. The sort of the view orders the table and keeps no case out. No window and no
    filter keep every case; a filter on a column the case log does not have is ignored. The events follow from these cases, so the
    (large) filtered event log is no step's output."""
    data = _read(window_and_filter)
    window = data.get("window")
    kept = case_log[_inside(case_log, window)] if isinstance(window, dict) else case_log
    return _select(kept, _view(data), sort=False)


# --- choices and charts --------------------------------------------------------------------------------------------------------


def choice(**settings) -> dict:
    """A step that only records what was chosen (the tab shown, say): it gives its arguments back."""
    return dict(settings)


def case_load_chart(periods: pd.DataFrame, counts: pd.DataFrame, settings: str):
    """The case load figure of `settings` (a step text) from the snapshots of all periods (`periods`) and their counts per activity:
    `activities` (the selected ones: the columns drawn), `period`, `window` ([first, last] of `periods`, None for all), `colours` (the
    changed ones), `labels` (activity to label, for all activities, in order; folds are in it too), and what the notebook needs to
    restore its controls: `axis`, `folds`. Nothing else is read."""
    from process_analysis.case_load_chart import case_load_figure

    data = _read(settings)
    labels = data.get("labels") if isinstance(data.get("labels"), dict) else {}
    if isinstance(data.get("activities"), list):
        counts = counts.reindex(columns=data["activities"], fill_value=0)
    first, last = 0, max(len(periods) - 1, 0)
    try:
        first, last = max(int(data["window"][0]), 0), min(int(data["window"][1]), last)
    except (KeyError, IndexError, TypeError, ValueError, OverflowError):
        pass
    shown = periods.iloc[first:last + 1]
    return case_load_figure(
        shown, counts.loc[shown.index], data.get("period") or "Monthly", list(labels),
        data.get("colours") if isinstance(data.get("colours"), dict) else {},
        window=(0, max(0, len(shown) - 1)), activity_labels=labels or None,
    )


def settings_of(adapter, step_name: str) -> dict:
    """What the latest `step_name` step recorded, for restoring controls: the data of its text argument (`settings`,
    `window_and_filter` or `view`, without the digest), or its own arguments (a `choice`). {} when the history has no such step or the
    text cannot be read."""
    params = ak.params_at(adapter, None, step_name)
    if params is None:
        return {}
    for name in _TEXT_ARGUMENTS:
        if name in params:
            return _read(params[name])
    return dict(params)


# --- recording only what changed -----------------------------------------------------------------------------------------------


def _same(a, b) -> bool:
    if a is b:
        return True
    if type(a) is not type(b):
        return False
    try:
        return bool(a.equals(b)) if isinstance(a, (pd.DataFrame, pd.Series)) else bool(a == b)
    except Exception:
        return False


def change_recorder(rt, adapter):
    """`(record, state_of)` as `ak.analyst_recorder` gives them, for a notebook whose cells run again and again: `record(targets,
    function, *args, name=None, **kwargs)` stores a step only when the call is not the latest one of its name. The latest one can be
    from this session (its result is then given again, the same object) or from the stored history (the function runs, and what it
    gives belongs to the stored step). Going from A to B and back to A stores three steps. (`ak.analyst_recorder` stores every call
    after the first new one: there a cell that runs again moves the step an annotation points at.)

    A stored call is compared as pmprov does, by the first 200 characters of each argument: give a step a text that starts with its
    digest (`step_text`) and says which data it is about. An argument that another step made (a chart) has to be older than the stored
    step: the view of a chart that was drawn again since is a new step."""
    from tracker.runtime import _param_fingerprint

    order: dict = {}  # state id -> its place in the history
    latest: dict = {}  # step name -> its latest step: state, fingerprint, and, once it ran in this session, its call and result
    for step in ak._stored_steps(rt):
        order[step["output_state_id"]] = len(order)
        latest[step["func_name"]] = {"state": step["output_state_id"], "fingerprint": step["param_fingerprint"], "call": None, "result": None}
    produced: dict = {}
    # pmprov links everything a session made to each new step, one small file each: hundreds of steps would take seconds each. What a
    # newer step of the same name has replaced is no longer linked (it stays in the history, with its own step).
    artifacts = getattr(rt, "_artifact_id_to_latest_state", {})

    def made_before(values, state) -> bool:
        """Whether every one of `values` that a step of this session gave was made before `state`."""
        return not any(
            step["call"] is not None and step["result"] is value and order[step["state"]] > order[state]
            for value in values if value is not None and not isinstance(value, (str, int, float)) for step in latest.values()
        )

    def is_known(known, args, kwargs) -> bool:
        if not made_before([*args, *kwargs.values()], known["state"]):
            return False
        if known["call"] is None:
            return known["fingerprint"] == _param_fingerprint(args, kwargs)
        earlier, named = known["call"]
        return (
            len(earlier) == len(args) and named.keys() == kwargs.keys()
            and all(_same(a, b) for a, b in zip(earlier, args)) and all(_same(named[key], kwargs[key]) for key in kwargs)
        )

    def record(targets, function, *args, name=None, **kwargs):
        label, args = name or function.__name__, list(args)
        known = latest.get(label)
        if known is not None and is_known(known, args, kwargs):
            if known["call"] is None:
                known["result"] = function(*args, **kwargs)
                known["call"] = (args, kwargs)
        else:
            had = set(artifacts)
            result = rt.trace_step(
                func=function, func_name=label, raw_line=f"{', '.join(targets)} = {label}(...)",
                args=args, kwargs=kwargs, targets=list(targets),
            )
            for artifact in (known or {}).get("artifacts", ()):  # what the step before it of this name made
                artifacts.pop(artifact, None)
            known = latest[label] = {
                "state": rt._current_state_id, "fingerprint": None, "call": (args, kwargs), "result": result,
                "artifacts": set(artifacts) - had,
            }
            order[known["state"]] = len(order)
        produced.update({target: known["state"] for target in targets})
        return known["result"]

    def state_of(target):
        """The recorded state that produced `target`: what an annotation about it is attached to."""
        return produced.get(target) or (adapter.latest_state_id() if adapter is not None else None) or "analysis"

    return record, state_of


def _found(table, drawn: pd.DataFrame) -> pd.DataFrame | None:
    """The rows of `drawn` (what the table was drawn with) that the table itself has just found for its filter, search and sort
    (`mo.ui.table._searched_manager`, private, marimo 0.25.2), or None when they cannot be told."""
    try:
        rows = _marimo_table()[3](table._searched_manager.data).index
        whole = _marimo_table()[3](table._manager.data).index
        return drawn.iloc[rows.to_numpy()] if whole.equals(pd.RangeIndex(len(drawn))) else None
    except Exception:
        return None


class Tables:
    """The tables of the notebook, each with a step name of its own: how the student filtered, sorted and searched it.

    marimo cannot open a table with a filter or a sort. So a table is drawn (again: a tab is opened, the log is filtered, the notebook
    is opened another day) with the rows the student left in it, the view is told above it with a "Clear" button, and what the student
    does next in the table is added to that view. The page reports a change of the table (`follow`) and a later cell records it
    (`now`): the cell that draws the table must not depend on the view, or the table is replaced while the student is using it.

    The step of a table (its first rows) has one argument, `view`: the filters, sort and search, and `about`, which says what the table
    shows (the state of the cases kept, the activities chosen). `settings_of` gives it back, so `about` also restores the controls."""

    def __init__(self, adapter, record, state_of, refresh=lambda: None):
        self._adapter, self._record, self._state_of, self._refresh = adapter, record, state_of, refresh
        self._views: dict = {}  # name -> the view of the whole table
        self._starts: dict = {}  # name -> the view it was drawn with
        self._drawn: dict = {}  # name -> (frame, about)
        self._kept: dict = {}  # name -> (frame, view, its rows)

    def view(self, name: str) -> dict:
        """How the table is shown now, or was left."""
        if name not in self._views:
            self._views[name] = _view(settings_of(self._adapter, name))
        return self._views[name]

    def _rows(self, name: str) -> pd.DataFrame:
        """All rows of the table as it is shown now; kept, because searching all events takes seconds."""
        frame, view = self._drawn[name][0], self.view(name)
        kept = self._kept.get(name)
        if kept is None or kept[0] is not frame or kept[1] != view:
            kept = self._kept[name] = (frame, view, _select(frame, view))
        return kept[2]

    def _step(self, name: str):
        about = self._drawn[name][1]

        def table(view):
            rows = self._rows(name)
            stored = rows.head(ROWS_STORED).copy()
            stored.attrs.update(pw_total_rows=len(rows), pw_total_columns=rows.shape[1])  # the size the report tells
            return stored

        return self._record([name], table, step_text({**about, **self.view(name)}), name=name)

    def draw(self, name: str, frame: pd.DataFrame, **about) -> pd.DataFrame:
        """The rows to show, recorded as the step `name`."""
        for other, (_, what) in list(self._drawn.items()):  # a table in a hidden tab, of cases that are no longer the ones kept
            if "of" in about and what.get("of", about["of"]) != about["of"]:
                del self._drawn[other]
                self._kept.pop(other, None)
        self._views[name] = self._starts[name] = _on_columns(self.view(name), frame.columns)
        self._drawn[name] = (frame, about)
        self._step(name)
        rows = self._rows(name)
        # marimo shows the row numbers as a column of their own ("Index0") when they have gaps or another order
        if rows.index.nlevels == 1 and rows.index.name is None and pd.api.types.is_integer_dtype(rows.index):
            rows = rows.reset_index(drop=True)
        return rows

    def follow(self, name: str, on_view, on_rows=None):
        """What `ak.follow_table` calls: keeps the new view, then calls `on_view(text)` (a `mo.state` setter), and `on_rows(text)` only
        when the rows that are kept can differ (not for another sort)."""
        start, drawn = self._starts[name], self._rows(name)
        frame = self._drawn[name][0]

        def changed(view, table=None):
            before, now = self.view(name), _within(start, view)
            self._views[name] = now
            # the search of all events takes seconds: take the rows the table has found (not with two sorts, where ties can differ)
            rows = None if table is None or (start["sort"] and view["sort"]) else _found(table, drawn)
            if rows is not None and name in self._drawn and self._drawn[name][0] is frame:
                self._kept[name] = (frame, now, rows)
            on_view(step_text(now))
            if on_rows is not None and {**before, "sort": []} != {**now, "sort": []}:
                on_rows(step_text(now))

        changed.with_table = True
        return changed

    def told(self, mo, name: str, clear, start: str = "As you left it") -> list:
        """The line above a table that was drawn with a view: the view in words and the button `clear`. [] for a table without one."""
        words = table_words(self._starts[name])
        if not words:
            return []
        line = mo.Html(f"<span><b>{html.escape(start)}:</b> {html.escape(words)}</span>")
        return [mo.hstack([line, clear], justify="start", align="center", gap=1)]

    def clear_button(self, mo, name: str):
        """The button that forgets the view. The cell that draws the table names it, so it draws the table again, with every row."""

        def clear(clicks):
            self._views[name] = dict(_NO_VIEW)
            return clicks + 1

        return mo.ui.button(value=0, on_click=clear, label="Clear")

    def now(self, name: str, drawn: str | None):
        """Record how the table is shown now. `drawn`: the state it was drawn as (its `artifact_id` on the page; None: not shown). Gives
        the one `now_as` of the table while it is shown differently from how it was drawn."""
        if drawn is None:
            return None
        before = self._state_of(name)
        shown = self._step(name)
        state = self._state_of(name)
        if state != before:
            self._refresh()  # the side panel knows the new step before an annotation is written on it
        if state == drawn:
            return None
        from provenance_widget.display import now_as

        return now_as(drawn, state, name, value=shown)


class Charts:
    """The Plotly charts of the notebook. Each takes two cells: one draws it (`draw`, then `show`), the other, which alone depends on
    the `FigureViews` of the page, records its legend and zoom as the step `<name>_view` (`now`)."""

    def __init__(self, adapter, record, state_of, refresh=lambda: None):
        self._adapter, self._record, self._state_of, self._refresh = adapter, record, state_of, refresh
        self._views: dict = {}  # state of a chart -> the view recorded for it, None when there is none
        self._settings: dict | None = None  # step name -> the settings it was recorded with last
        self._stored: set = set()  # the states of the history as it was before the first chart was drawn

    def settings(self, name: str) -> dict:
        """What the chart `name` was drawn with last, now or before the notebook was opened: what its controls start with. The history
        is read once, not at every call as with `settings_of` (after each new step that takes the whole history again)."""
        if self._settings is None:
            nodes = self._adapter.get_tree().nodes
            self._stored = set(nodes)
            self._settings = {step: settings_of(self._adapter, step) for step in {node.operation.name for node in nodes.values()}}
        return self._settings.get(name, {})

    def _recorded(self, name: str):
        from provenance_widget.figure_view import last_view

        state = self._state_of(name)
        if state not in self._views:  # only a chart of the stored history can have one already (reading the history takes time)
            self._views[state] = last_view(self._adapter, f"{name}_view", state) if state in self._stored else None
        return self._views[state]

    def draw(self, name: str, settings: dict, make):
        """The figure `make()` gives, recorded as the step `name`. `settings` (its argument, as a step text) has the value of every
        control of the chart and, as "of", the state of the data it is drawn from; `settings_of(adapter, name)` gives it back. The same
        settings again give the same figure, without drawing it."""

        def chart(settings):
            return make()

        self.settings(name)
        text = step_text(settings)
        figure = self._record([name], chart, text, name=name)
        self._settings[name] = _read(text)
        return figure

    def show(self, mo, name: str, figure):
        """The chart for the page, with the legend and zoom it was left with. Without the buttons that select bars with a box or a lasso:
        they change how the chart looks, and only the legend and the zoom are recorded."""
        from provenance_widget.display import show_chart
        from provenance_widget.figure_view import watched_view, with_view

        state, view = self._state_of(name), self._recorded(name)
        shown = with_view(figure, view or "{}")  # a copy: the recorded figure stays as it is
        # marimo adds those buttons to every chart of lines without points: these lines get points that are not seen
        shown.for_each_trace(lambda trace: trace.update(mode="lines+markers", marker={"size": 1, "opacity": 0}) if trace.mode == "lines" else None,
                             selector={"type": "scattergl"})
        shown = mo.as_html(shown.update_layout(modebar_remove=["select2d", "lasso2d"]))
        return watched_view(mo, show_chart(shown, artifact_id=state, artifact_name=name), state, view or "{}")

    def now(self, name: str, figure, reported: dict | None):
        """Record the legend and zoom the page reports (`figure_views.value`) when they changed, and give the one `now_as` of the chart.
        None when the chart is not shown (`figure` is None) or was never changed."""
        if figure is None:
            return None
        from provenance_widget.display import now_as
        from provenance_widget.figure_view import view_of, with_view

        state, step = self._state_of(name), f"{name}_view"
        recorded = self._recorded(name)
        view = view_of(reported, state) or recorded
        if view is None or (view == "{}" and recorded is None):
            return None
        self._record([step], with_view, figure, view, name=step)
        if view != recorded:
            self._views[state] = view
            self._refresh()  # the side panel knows the new step before an annotation is written on it
        return now_as(state, self._state_of(step), name, view=view)
