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
import json
from types import SimpleNamespace

import numpy as np
import pandas as pd

import display_util as du
import initial_analysis_kit as ak

DIGEST = "_digest"  # sorts before every other (lower case) key, so it is in the first characters of a text
_TEXT_ARGUMENTS = ("settings", "window_and_filter", "view")  # the arguments of recorded steps that are JSON text
_NO_VIEW = {"filters": [], "sort": [], "query": ""}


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
    return {"filters": ak._filters_from(data.get("filters")), "sort": sort, "query": query if isinstance(query, str) else ""}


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


def table_view(frame: pd.DataFrame, view: str, rows: int = 200) -> pd.DataFrame:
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
    parts = [ak.filter_words(view["filters"]), _words_of_sort(view["sort"]), f'search "{view["query"]}"' if view["query"] else ""]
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
