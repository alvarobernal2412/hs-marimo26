"""Retrospective case load at UTC and elapsed-time boundaries."""

from dataclasses import dataclass
from datetime import date
from functools import cached_property
from pathlib import Path
from typing import Collection, Sequence

import numpy as np
import pandas as pd

from process_analysis.activity_labels import english_activity_labels


@dataclass
class PreparedLog:
    events: pd.DataFrame
    intervals: pd.DataFrame
    observation_start: pd.Timestamp
    observation_end: pd.Timestamp
    activity_labels: dict[str, str]

    @cached_property
    def _sequence_index(self):
        # Build once on the original, sorted log. Integer case codes make
        # reconnecting retained neighbours independent of string/groupby work.
        return (
            pd.factorize(self.events["case_id"], sort=False)[0],
            self.events.groupby("activity", sort=False).indices,
        )


def _interval_frame(current: pd.DataFrame, following: pd.DataFrame) -> pd.DataFrame:
    """Pair rows by position, including when their source indexes differ."""
    intervals = pd.DataFrame({
        "case_id": current["case_id"].array,
        "interval_start": current["timestamp"].array,
        "interval_end": following["timestamp"].array,
        "next_activity": following["activity"].array,
        "next_lifecycle": following["lifecycle"].array,
    })
    # Final events, single-event cases and tied timestamps add no load. Repeated
    # activities still determine later intervals, so never deduplicate them.
    return intervals.loc[
        intervals["interval_start"] < intervals["interval_end"]
    ].reset_index(drop=True)


def _case_intervals(ordered: pd.DataFrame) -> pd.DataFrame:
    """Build consecutive-event intervals from already ordered case sequences."""
    following = ordered.groupby("case_id", sort=False)[
        ["timestamp", "activity", "lifecycle"]
    ].shift(-1)
    return _interval_frame(ordered, following)


def exclude_activities(original: PreparedLog, excluded: Collection[str]) -> PreparedLog:
    """Remove events, then rebuild next-event relationships from the remainder.

    Always filter the original log to make exclusions reversible. Filtering
    preserves case/event order, repeats and lifecycle metadata. Removing the
    first/last event changes that case's observed lifetime. Calendar bounds and
    the label registry retain the original observation window for comparison.
    The lazy position index is reused across selections; reconstruction takes
    linear time without sorting or regrouping cases.
    """
    excluded = set(excluded)
    unknown = excluded - set(original.activity_labels)
    if unknown:
        raise ValueError(f"Unknown activities to exclude: {sorted(unknown)}")
    if not excluded:
        return original
    case_codes, activity_positions = original._sequence_index
    retained = np.ones(len(original.events), dtype=bool)
    for activity in excluded:
        # Derived logs keep the original label registry, including activities
        # with no remaining events. Excluding those again is a no-op.
        retained[activity_positions.get(activity, [])] = False
    positions = np.flatnonzero(retained)
    starts, ends = positions[:-1], positions[1:]
    same_case = case_codes[starts] == case_codes[ends]
    intervals = _interval_frame(
        original.events.iloc[starts[same_case]], original.events.iloc[ends[same_case]],
    )
    events = original.events.iloc[positions].reset_index(drop=True)
    return PreparedLog(
        events, intervals, original.observation_start, original.observation_end,
        original.activity_labels.copy(),
    )


def load_bpi2012(path: str | Path) -> PreparedLog:
    """Compatibility alias for the dataset-independent event-log loader."""
    from process_analysis.event_logs import load_event_log

    return load_event_log(path)


def prepare_log(
    events: pd.DataFrame,
    *,
    case_column: str = "case:concept:name",
    activity_column: str = "concept:name",
    timestamp_column: str = "time:timestamp",
    lifecycle_column: str | None = "lifecycle:transition",
    timestamp_format: str | None = None,
) -> PreparedLog:
    """Keep every event; timestamp ties retain the source event order.

    Activities are concept:name values. Lifecycle transitions are retained as
    event and next-event metadata, rather than combined into activity names.
    Naive timestamps, if supplied, are interpreted as UTC.
    """
    required = [case_column, activity_column, timestamp_column]
    if len(set(required)) != 3:
        raise ValueError("Case ID, activity and timestamp must use different columns.")
    if not events.columns.is_unique:
        raise ValueError("Event column names must be unique.")
    missing = set(required) - set(events.columns)
    if missing:
        raise ValueError(f"Missing event columns: {sorted(missing)}")
    if events.empty or events[required].isna().any().any():
        raise ValueError("A nonempty log with case IDs, activities and timestamps is required.")
    if lifecycle_column in required:
        raise ValueError("Lifecycle must use a separate column.")
    ordered = pd.DataFrame({
        "case_id": events[case_column].array,
        "activity": events[activity_column].array,
        "timestamp": events[timestamp_column].array,
        "lifecycle": events[lifecycle_column].array if lifecycle_column in events else pd.NA,
    })
    for column in ["case_id", "activity"]:
        ordered[column] = ordered[column].astype(str)
        if ordered[column].str.strip().eq("").any():
            raise ValueError("Case IDs and activities must not be blank.")
    try:
        ordered["timestamp"] = pd.to_datetime(
            ordered["timestamp"], utc=True, format=timestamp_format or "mixed",
        )
    except (ValueError, TypeError, OverflowError) as error:
        raise ValueError(
            "Cannot parse event timestamps. Check the timestamp column and format "
            "(for example %d/%m/%Y %H:%M:%S)."
        ) from error
    if ordered["timestamp"].isna().any():
        raise ValueError("Event timestamps must not be missing.")
    ordered["_source_order"] = range(len(ordered))
    ordered = ordered.sort_values(["case_id", "timestamp", "_source_order"]).drop(
        columns="_source_order"
    ).reset_index(drop=True)
    return PreparedLog(
        ordered, _case_intervals(ordered), ordered["timestamp"].min(), ordered["timestamp"].max(),
        english_activity_labels(ordered["activity"].unique().tolist()),
    )


def period_snapshots(start: pd.Timestamp, end: pd.Timestamp, granularity: str) -> pd.DataFrame:
    """Period metadata indexed by the next boundary used for counting.

    Weeks run Monday through Sunday. No snapshot exceeds the last event, so
    the final incomplete period is omitted. The first period may be partial.
    """
    offsets = {
        "Hourly": pd.offsets.Hour(),
        "Daily": pd.offsets.Day(),
        "Weekly": pd.offsets.Week(weekday=0),
        "Monthly": pd.offsets.MonthBegin(),
    }
    if granularity not in offsets:
        raise ValueError(f"Unknown granularity: {granularity}")
    start, end = (pd.to_datetime(bound, utc=True) for bound in (start, end))
    if pd.isna(start) or pd.isna(end):
        raise ValueError("The observation window requires a start and end timestamp.")
    offset = offsets[granularity]
    # Only whole clock boundaries are candidates. Floor the bounds before
    # generating them so sub-microsecond observations need no lossy cast.
    clock = "h" if granularity == "Hourly" else "D"
    origin, last = (bound.as_unit("us").floor(clock) for bound in (start, end))
    snapshots = pd.date_range(origin, last, freq=offset, unit="us", name="snapshot")
    snapshots = snapshots[snapshots > start]
    period_start = snapshots - offset
    # Hourly ending dates belong to the hour just completed, including 23:00
    # counted at the following midnight. Keep existing calendar-date metadata.
    if granularity == "Hourly":
        try:
            period_end = snapshots - pd.Timedelta(nanoseconds=1)
        except pd.errors.OutOfBoundsDatetime:
            # Microsecond timestamps can extend past the nanosecond date range.
            period_end = snapshots - pd.Timedelta(microseconds=1)
        labels = period_start.strftime("%d %b %Y %H:%M") + " – " + snapshots.strftime("%H:%M")
    else:
        period_end = snapshots - pd.Timedelta(days=1)
        if granularity == "Monthly":
            labels = period_start.strftime("%b %Y")
        elif granularity == "Weekly":
            labels = period_start.strftime("%d %b %Y") + " – " + period_end.strftime("%d %b %Y")
        else:
            labels = period_start.strftime("%d %b %Y")
    return pd.DataFrame({
        "period_start": period_start, "period_end": period_end, "period": labels,
    }, index=snapshots)


def relative_intervals(intervals: pd.DataFrame) -> pd.DataFrame:
    """Shift each case to zero at its first retained event's timestamp."""
    # The earliest positive interval starts at the first retained timestamp,
    # even if multiple events share that timestamp. Cases without one add no load.
    origins = intervals.groupby("case_id", sort=False)["interval_start"].transform("min")
    return intervals.assign(
        interval_start=intervals["interval_start"] - origins,
        interval_end=intervals["interval_end"] - origins,
    )


def elapsed_snapshots(intervals: pd.DataFrame, granularity: str) -> pd.DataFrame:
    """Sample at zero and fixed steps before the longest retained case ends."""
    steps = {
        "Hourly": (pd.Timedelta(hours=1), "Hour"),
        "Daily": (pd.Timedelta(days=1), "Day"),
        "Weekly": (pd.Timedelta(weeks=1), "Week"),
        "Monthly": (pd.Timedelta(days=30), "30-day period"),
    }
    if granularity not in steps:
        raise ValueError(f"Unknown granularity: {granularity}")
    step, label = steps[granularity]
    end = intervals["interval_end"].max()
    snapshots = pd.TimedeltaIndex([], name="snapshot")
    period_ends = snapshots
    if pd.notna(end):
        snapshots = pd.timedelta_range(start=pd.Timedelta(0), end=end, freq=step, name="snapshot")
        snapshots = snapshots[snapshots < end]
        period_ends = snapshots[1:].append(pd.TimedeltaIndex([end]))
    return pd.DataFrame({
        "period_start": snapshots,
        "period_end": period_ends,
        "period": [f"{label} {index}" for index in range(len(snapshots))],
    }, index=snapshots)


def count_at_snapshots(
    intervals: pd.DataFrame, snapshots: pd.DatetimeIndex | pd.TimedeltaIndex,
) -> pd.DataFrame:
    """Count starts <= t minus ends <= t for each next activity.

    Prepared intervals never overlap within a case. Binary searches avoid an
    interval-by-snapshot cross join and correctly implement [start, end).
    """
    if snapshots.empty:
        activities = sorted(intervals["next_activity"].dropna().unique())
        return pd.DataFrame(index=snapshots, columns=activities, dtype="int64")

    counts = {}
    endpoint_index = pd.TimedeltaIndex if isinstance(snapshots, pd.TimedeltaIndex) else pd.DatetimeIndex
    sorted_snapshots = snapshots.is_monotonic_increasing
    groups = intervals.groupby("next_activity", sort=True, observed=True)[
        ["interval_start", "interval_end"]
    ]
    for activity, endpoints in groups:
        starts = endpoint_index(endpoints["interval_start"])
        ends = endpoint_index(endpoints["interval_end"])
        if (
            sorted_snapshots and len(endpoints) >= len(snapshots)
            and starts.unit == ends.unit == snapshots.unit
        ):
            # For dense activities, find the first snapshot at or after each
            # endpoint. Add starts and subtract ends there before accumulating.
            first = snapshots.searchsorted(starts)
            past_last = snapshots.searchsorted(ends)
            size = len(snapshots) + 1
            changes = np.bincount(first, minlength=size) - np.bincount(past_last, minlength=size)
            counts[activity] = changes[:-1].cumsum()
        else:
            # Flooring a query to endpoint precision preserves the <= test.
            counts[activity] = starts.sort_values().searchsorted(
                snapshots.as_unit(starts.unit), side="right",
            ) - ends.sort_values().searchsorted(snapshots.as_unit(ends.unit), side="right")
    return pd.DataFrame(counts, index=snapshots, dtype="int64")


def rank_activities(monthly_counts: pd.DataFrame, activities: Collection[str] = ()) -> list[str]:
    """Rank by monthly load, including registered activities absent from counts."""
    totals = monthly_counts.sum()
    return sorted(set(totals.index) | set(activities), key=lambda activity: (-totals.get(activity, 0), activity))


def group_activities(counts: pd.DataFrame, selected: Sequence[str]) -> pd.DataFrame:
    """Selected segments plus a residual segment; totals are always preserved.

    None is an internal residual key, allowing an actual activity named Other.
    """
    selected = list(dict.fromkeys(selected))
    unknown = set(selected) - set(counts.columns)
    if unknown:
        raise ValueError(f"Unknown activities: {sorted(unknown)}")
    grouped = counts.loc[:, selected].copy()
    grouped[None] = counts.drop(columns=selected).sum(axis=1).astype("int64")
    # pandas string indexes otherwise coerce None to NaN on insertion.
    grouped.columns = pd.Index([*selected, None], dtype=object)
    return grouped


def filter_periods(periods: pd.DataFrame, start: date, end: date) -> pd.DataFrame:
    """Filter inclusively by the calendar date on which each period ends."""
    dates = periods["period_end"].to_numpy(dtype="datetime64[D]")
    return periods.loc[(dates >= np.datetime64(start, "D")) & (dates <= np.datetime64(end, "D"))]


def case_load_table(periods: pd.DataFrame, counts: pd.DataFrame) -> pd.DataFrame:
    """Export exact counts with UTC or elapsed metadata and activity IDs.

    Activity column prefixes keep log IDs distinct from metadata and Other.
    The caller supplies date-filtered data, independently of the chart viewport.
    """
    if not periods.index.equals(counts.index):
        raise ValueError("Case counts must be aligned with the period snapshots.")
    metadata = {"period": periods["period"]}
    if isinstance(periods.index, pd.TimedeltaIndex):
        metadata.update(
            elapsed_period_start=periods["period_start"], elapsed_period_end=periods["period_end"],
            elapsed_snapshot=periods.index,
        )
    else:
        metadata.update(period_start_utc=periods["period_start"], snapshot_utc=periods.index)
    metadata["total_active_cases"] = counts.sum(axis=1).astype("int64")
    activity_counts = counts.set_axis([
        "residual:Other" if activity is None else f"activity:{activity}"
        for activity in counts.columns
    ], axis=1)
    return pd.concat([pd.DataFrame(metadata, index=periods.index), activity_counts], axis=1)
