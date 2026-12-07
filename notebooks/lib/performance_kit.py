"""The analysis behind `04_lecture-performance.py`: last year's performance-mining views (`marimo_pm3.py`, `visualizations.py`,
`event_enricher.py`), rewritten so that everything is counted here, in pandas. A figure then carries bars (or one line per shown
case for the performance spectrum), never the events of the log: last year's charts gave Plotly every event and the browser ran
out of memory on large logs.

Every function takes an event log (one row per event) and the names of its columns, and none changes its input.
"""
from __future__ import annotations

from calendar import monthrange

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.colors import qualitative as _qualitative
from plotly.subplots import make_subplots

ORDER_CLASSES = ["first", "middle", "last", "only"]
ORDER_COLORS = {"first": "#2b7bba", "middle": "#c9a227", "last": "#d9603b", "only": "#7b5ea7"}
UNITS = {"h": ("hours", pd.Timedelta(hours=1)), "D": ("days", pd.Timedelta(days=1)), "W": ("weeks", pd.Timedelta(weeks=1))}
_PERIODS = {"D": "D", "W": "W", "MS": "M"}  # arrival periods: day, week (Monday to Sunday), month


def _naive_utc(times: pd.Series) -> pd.Series:
    """Times as naive UTC (periods and calendars are counted in UTC)."""
    if isinstance(times.dtype, pd.DatetimeTZDtype):
        return times.dt.tz_convert("UTC").dt.tz_localize(None)
    return times


def order_classes(log: pd.DataFrame, case_col: str, time_col: str, by: str | None = None) -> pd.Series:
    """Where each event stands, as "first", "middle", "last" or "only" (aligned to `log`'s index).

    `by=None`: its position in its case. `by=<column>`: its position among the events of its case that have the same value of that
    column, so "first" is the moment a case first reaches an activity (or a lifecycle state). Events with the same time keep their
    order in the log."""
    ordered = log.sort_values(time_col, kind="stable")
    keys = [ordered[case_col]] if by is None else [ordered[case_col], ordered[by]]
    groups = ordered.groupby(keys, sort=False, dropna=False)
    position = groups.cumcount()
    size = groups[time_col].transform("size")
    classes = np.select([size == 1, position == 0, position == size - 1], ["only", "first", "last"], default="middle")
    return pd.Series(classes, index=ordered.index, name="order_class").reindex(log.index)


def arrival_counts(log: pd.DataFrame, time_col: str, classes: pd.Series, freq: str = "W") -> pd.DataFrame:
    """Events per period (`freq`: "D", "W" or "MS") and order class: columns `period` (its start), `order_class`, `events`."""
    period = _naive_utc(log[time_col]).dt.to_period(_PERIODS[freq]).dt.start_time
    counts = pd.DataFrame({"period": period, "order_class": classes}).value_counts().rename("events").reset_index()
    return counts.sort_values(["period", "order_class"], ignore_index=True)


ARRIVAL_DAYS = 31  # per day, the chart opens on a month, as the case load's Daily window


def arrival_window(log: pd.DataFrame, case_col: str, time_col: str, freq: str) -> list[pd.Timestamp] | None:
    """The time range the arrival chart opens on. Per day ("D"), the `ARRIVAL_DAYS` days up to the day the last case starts
    (as the case load chart): years of days in one chart make bars thinner than a pixel. The range slider moves through the rest.
    Per week or month, and for no events, None: the whole log."""
    if freq != "D" or log.empty:
        return None
    last = _naive_utc(log.groupby(case_col, sort=False)[time_col].min()).max().normalize()
    half = pd.Timedelta(hours=12)  # a bar is drawn around the start of its day
    return [last - pd.Timedelta(days=ARRIVAL_DAYS - 1) - half, last + half]


def arrival_figure(
    counts: pd.DataFrame, title: str = "Number of events by position in case", legend_title: str = "Position",
    x_range: list | None = None,
) -> go.Figure:
    """Stacked bars per period. Order classes keep their order (first, middle, last, only); any other classes (activities) come
    most frequent first. The legend lists the traces from the top in that order. `x_range` (from `arrival_window`): the time range
    shown first; None shows every period."""
    names = list(counts["order_class"].unique())
    if set(names) <= set(ORDER_CLASSES):
        names, colors = ORDER_CLASSES, ORDER_COLORS
    else:
        totals = counts.groupby("order_class", sort=False)["events"].sum()
        names = sorted(names, key=lambda name: (-totals[name], str(name)))
        palette = _qualitative.Dark24 + _qualitative.Light24
        colors = {name: palette[i % len(palette)] for i, name in enumerate(names)}
    figure = go.Figure()
    for name in names:
        part = counts[counts["order_class"] == name]
        figure.add_trace(go.Bar(x=part["period"], y=part["events"], name=str(name), marker_color=colors[name]))
    figure.update_layout(
        barmode="stack", bargap=0.1, title=title, legend_title_text=legend_title, legend_traceorder="normal",
        yaxis_title="Number of events",
    )
    figure.update_xaxes(title="Date", rangeslider_visible=True)
    if x_range is not None:
        figure.update_xaxes(range=x_range)
    return figure


def filter_log(
    log: pd.DataFrame, case_col: str, time_col: str, window=None, origin: dict | None = None, column: str | None = None, values=(),
    cases=None,
) -> pd.DataFrame:
    """The events of the cases that lie completely inside `window` (a [from, to] in `origin["unit"]` counted from
    `origin["start"]`, as the time-frame slider of the initial analysis) and, when `values` is not empty, that have one of `values`
    in `column` (a case-level attribute), and, when `cases` is given, whose case id is one of `cases` (the cases a filtered case
    log kept). None or no values keep everything."""
    keep = pd.Series(True, index=log.index)
    if window is not None and origin:
        start = pd.Timestamp(origin["start"]) + pd.Timedelta(window[0], origin["unit"])
        end = pd.Timestamp(origin["start"]) + pd.Timedelta(window[1], origin["unit"])
        times = log.groupby(case_col, sort=False)[time_col]
        keep &= times.transform("min").ge(start) & times.transform("max").le(end)
    if column is not None and len(values):
        cases = log.loc[log[column].isin(list(values)), case_col].unique()
        keep &= log[case_col].isin(cases)
    if cases is not None:
        keep &= log[case_col].isin(list(cases))
    return log if keep.all() else log[keep]


def activity_day_counts(log: pd.DataFrame, time_col: str, activity_col: str, activity) -> pd.Series:
    """How many events of `activity` happened on each day (UTC) on which it happened at all."""
    days = _naive_utc(log.loc[log[activity_col] == activity, time_col]).dt.normalize()
    per_day = days.value_counts().sort_index()
    per_day.index = pd.DatetimeIndex(per_day.index, name="day")
    return per_day.rename("events")


def activity_load_figure(per_day: pd.Series, title: str) -> go.Figure:
    figure = go.Figure(go.Bar(x=per_day.index, y=per_day.to_numpy(), marker_color="#2b7bba"))
    figure.update_layout(title=f"Number of events per day: {title}", bargap=0.1, yaxis_title="Number of events")
    figure.update_xaxes(title="Date", rangeslider_visible=True)
    return figure


def available_years(per_day: pd.Series) -> list[int]:
    return sorted({int(year) for year in pd.DatetimeIndex(per_day.index).year})


def calendar_heatmap(
    per_day: pd.Series, year: int, title: str, colorscale="Plasma", log_scale: bool = False, value_format: str = ".0f",
    row_spacing: float = 0.12,
) -> go.Figure:
    """One year as twelve month grids (weeks × weekdays), coloured by the value of each day (last year's `calendar_heatmap`).
    Days without a value count as 0. With `log_scale`, colours follow log1p(value); hover shows the value."""
    index = pd.DatetimeIndex(per_day.index)
    if index.tz is not None:
        index = index.tz_convert("UTC").tz_localize(None)
    series = pd.Series(per_day.to_numpy(dtype=float), index=index.normalize())
    series = series[series.index.year == year].groupby(level=0).sum()
    all_days = pd.date_range(f"{year}-01-01", f"{year}-12-31", freq="D")
    values = series.reindex(all_days).fillna(0.0).to_numpy()
    colors = np.log1p(np.clip(values, 0, None)) if log_scale else values
    zmin, zmax = float(colors.min()), float(colors.max())
    if zmin == zmax:
        zmax = zmin + 1.0

    names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    weekdays = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    weeks = [f"W{i + 1}" for i in range(6)]
    figure = make_subplots(rows=3, cols=4, horizontal_spacing=0.03, vertical_spacing=row_spacing, subplot_titles=names)
    for month in range(1, 13):
        first_weekday, days = monthrange(year, month)
        z = np.full((6, 7), np.nan)
        text = [["" for _ in range(7)] for _ in range(6)]
        custom = [[None for _ in range(7)] for _ in range(6)]
        for day in range(1, days + 1):
            date = pd.Timestamp(year=year, month=month, day=day)
            row, col = (day + first_weekday - 1) // 7, date.weekday()
            at = (date - all_days[0]).days
            z[row, col] = colors[at]
            text[row][col] = str(day)
            custom[row][col] = [date.strftime("%Y-%m-%d"), float(values[at])]
        figure.add_trace(
            go.Heatmap(
                z=z, x=weekdays, y=weeks, text=text, texttemplate="%{text}", textfont={"size": 10}, customdata=custom,
                hovertemplate="<b>%{customdata[0]}</b><br>Value: %{customdata[1]:" + value_format + "}<extra></extra>",
                coloraxis="coloraxis", showscale=False, xgap=2, ygap=2,
            ),
            row=(month - 1) // 4 + 1, col=(month - 1) % 4 + 1,
        )
    figure.update_xaxes(showgrid=False, zeroline=False)
    figure.update_yaxes(autorange="reversed", showgrid=False, zeroline=False)
    figure.update_layout(
        coloraxis={"colorscale": colorscale, "cmin": zmin, "cmax": zmax,
                   "colorbar": {"title": "Events (log1p)" if log_scale else "Events", "len": 0.9}},
        title=f"{title} — {year}", height=620, plot_bgcolor="white", margin={"l": 40, "r": 20, "t": 70, "b": 30},
    )
    return figure


def _case_times(log: pd.DataFrame, case_col: str, time_col: str, activity_col: str, end: tuple) -> pd.Series:
    activity, which = end
    events = log if activity is None else log[log[activity_col] == activity]
    return events.groupby(case_col, sort=False)[time_col].agg("min" if which == "first" else "max")


def case_delays(
    log: pd.DataFrame, case_col: str, time_col: str, activity_col: str, start: tuple, end: tuple, unit: str = "D"
) -> pd.DataFrame:
    """Per case, the time from `start` to `end`, each `(activity, "first" | "last")`; activity None means any event of the case.
    Columns `case` and `delay` (in `unit`: "h", "D" or "W"). Only cases that have both ends; a negative delay means `end` came
    before `start`."""
    both = pd.concat(
        {"start": _case_times(log, case_col, time_col, activity_col, start),
         "end": _case_times(log, case_col, time_col, activity_col, end)}, axis=1, join="inner",
    )
    delay = (both["end"] - both["start"]) / UNITS[unit][1]
    return pd.DataFrame({"case": both.index.to_numpy(), "delay": delay.to_numpy(dtype=float)})


def delay_histogram(delays: pd.DataFrame, bins: int = 50, unit: str = "D") -> go.Figure:
    """The delays ≥ 0, binned here (only the bars reach the browser). The title says how many negative delays are left out."""
    kept = delays["delay"][delays["delay"] >= 0].to_numpy()
    negative = int((delays["delay"] < 0).sum())
    if len(kept):
        counts, edges = np.histogram(kept, bins=bins)
    else:
        counts, edges = np.array([], dtype=int), np.array([0.0])
    figure = go.Figure(go.Bar(
        x=(edges[:-1] + edges[1:]) / 2, y=counts, width=np.diff(edges), marker_color="#2b7bba",
        customdata=np.column_stack([edges[:-1], edges[1:]]),
        hovertemplate="%{customdata[0]:.2f} – %{customdata[1]:.2f}: %{y} cases<extra></extra>",
    ))
    title = f"Delay of {len(kept):,} cases"
    if negative:
        title += f" ({negative:,} {'case' if negative == 1 else 'cases'} where the end came first left out)"
    figure.update_layout(title=title, bargap=0.05, xaxis_title=f"Delay in {UNITS[unit][0]}", yaxis_title="Number of cases")
    return figure


def spectrum_segments(
    log: pd.DataFrame, case_col: str, time_col: str, activity_col: str, source, target, unit: str = "D", limit: int = 2000
) -> tuple[pd.DataFrame, int]:
    """Per case: its first `source` event and the first `target` event at or after it, as times since the first event of the log
    (in `unit`), or as dates (naive UTC) when `unit` is None. Sorted by the source time; at most `limit` cases, taken evenly across them. Returns (segments, cases that have
    the pair)."""
    origin = log[time_col].min()
    log = log.assign(**{time_col: _naive_utc(log[time_col])}) if unit is None else log
    sources = log[log[activity_col] == source].groupby(case_col, sort=False)[time_col].min().rename("source")
    targets = log.loc[log[activity_col] == target, [case_col, time_col]].rename(columns={time_col: "target"})
    paired = targets.join(sources, on=case_col, how="inner").reset_index(drop=True)  # (an empty join takes the case as its index)
    # from an activity to itself: its next occurrence, not the same event again (which would only draw zero-length lines)
    paired = paired[paired["target"] > paired["source"]] if source == target else paired[paired["target"] >= paired["source"]]
    paired = paired.groupby(case_col, sort=False).agg(source=("source", "first"), target=("target", "min"))
    if unit is None:  # calendar time
        source_time, target_time = paired["source"].to_numpy(), paired["target"].to_numpy()
    else:
        length = UNITS[unit][1]
        source_time = ((paired["source"] - origin) / length).to_numpy(dtype=float)
        target_time = ((paired["target"] - origin) / length).to_numpy(dtype=float)
    segments = pd.DataFrame({"case": paired.index.to_numpy(), "source_time": source_time, "target_time": target_time}).sort_values(["source_time", "case"], ignore_index=True)
    total = len(segments)
    if total > limit:
        segments = segments.iloc[np.linspace(0, total - 1, max(limit, 0)).round().astype(int)].reset_index(drop=True)
    return segments, total


def spectrum_figure(segments: pd.DataFrame, source, target, unit: str = "D") -> go.Figure:
    """One line per case from the source (top) to the target (bottom), in one WebGL trace."""
    count = len(segments)
    x = np.empty(3 * count, dtype=object)
    x[0::3], x[1::3] = segments["source_time"].to_numpy(), segments["target_time"].to_numpy()
    y = np.tile(np.array([1, 0, None], dtype=object), count)
    # every point of a line (the gap after it too) carries its case id, so a line can be named from the pointer position
    cases = np.repeat(segments["case"].to_numpy(dtype=object), 3)
    figure = go.Figure(go.Scattergl(
        x=x, y=y, customdata=cases, mode="lines", line={"width": 1, "color": "rgba(43, 123, 186, 0.45)"}, hoverinfo="skip",
    ))
    figure.update_yaxes(tickvals=[0, 1], ticktext=[str(target), str(source)], range=[-0.1, 1.1])
    figure.update_xaxes(title="Date" if unit is None else f"Relative log time in {UNITS[unit][0]}", rangeslider_visible=True)
    figure.update_layout(title=f"Performance spectrum: {source} → {target}", height=420)
    return figure


def activity_incidence(log: pd.DataFrame, case_col: str, activity_col: str) -> pd.DataFrame:
    """How often each activity happens in each case (cases × activities)."""
    table = log.groupby([case_col, activity_col], sort=True, observed=True).size().unstack(fill_value=0)
    table.columns.name = None
    return table


def count_histogram(values: pd.Series, title: str) -> go.Figure:
    """How many cases have each value (for example: how often an activity happens in a case)."""
    counts = values.value_counts().sort_index()
    figure = go.Figure(go.Bar(x=counts.index.to_list(), y=counts.to_numpy(), marker_color="#2b7bba"))
    figure.update_layout(title=title, bargap=0.2, xaxis_title=str(values.name), yaxis_title="Number of cases")
    return figure


def message_figure(text: str) -> go.Figure:
    """A chart that only says why there is nothing to draw, so that this too is a step that can be annotated."""
    figure = go.Figure()
    figure.add_annotation(text=text, x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False, font={"size": 14})
    figure.update_xaxes(visible=False, fixedrange=True)
    figure.update_yaxes(visible=False, fixedrange=True)
    figure.update_layout(height=140, margin={"l": 20, "r": 20, "t": 20, "b": 20}, plot_bgcolor="rgba(0,0,0,0)")
    return figure


# the groups of activities a case's chart can be narrowed to (the label of the choice and the prefix it stands for)
ACTIVITY_SHORTCUTS = {"A_ application": "A_", "O_ offer": "O_", "W_ workflow": "W_", "All": ""}
APPLICATION_OUTCOMES = ("A_Pending", "A_Denied", "A_Cancelled")


def application_outcome(
    log: pd.DataFrame, case_col: str, time_col: str, activity_col: str, outcomes=APPLICATION_OUTCOMES
) -> pd.Series:
    """Per case (indexed by the case id): the last of `outcomes` that happened in it (how the application ended), missing when
    none did. Named `application_outcome`, a column for the case log."""
    ends = log.loc[log[activity_col].isin(list(outcomes)), [case_col, time_col, activity_col]]
    last = ends.sort_values(time_col, kind="stable").groupby(case_col, sort=False)[activity_col].last()
    cases = pd.Index(log[case_col].unique(), name=case_col)
    return last.reindex(cases).astype("string").rename("application_outcome")


def with_prefix(activities, prefix: str) -> list:
    """The activities whose name starts with `prefix` ("A_" applications, "O_" offers, "W_" workflow items; "" keeps all)."""
    return [activity for activity in activities if str(activity).startswith(prefix)]
