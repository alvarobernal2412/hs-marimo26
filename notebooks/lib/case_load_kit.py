"""The case load of `04_lecture-performance.py` counts a case from its first event.

The case load visualization (vendored in `vendor/process_analysis`) shows, at each point in time, the active cases by their next
selected activity. When activities are left out it rebuilds each case from the remaining events only, so a case started at its
first *selected* event: the time before it was not counted. Selecting only the activities that end a case (A_Pending, A_Denied,
A_Cancelled) then left every case with a single event and drew nothing. Here a case counts from its very first event: the time
up to its first selected activity is active time with that activity next. Between selected activities nothing changes. The
vendored copy stays as it was; `CaseLoadExclusions` is its cache with this rule.

`CaseLoads` and what comes with it is for `05_assignment-performance.py`, where every choice is recorded and comes back: the choices
are one plain dict (what its step records), and the periods and counts of the chart are read from that dict.
"""
from __future__ import annotations

from colorsys import hls_to_rgb
from dataclasses import replace
from typing import Collection

import numpy as np
import pandas as pd

from process_analysis.activity_exclusions import ActivityExclusions, _View
from process_analysis.activity_folding import activity_replacements, fold_activities
from process_analysis.case_load import PreparedLog, _interval_frame, exclude_activities, prepare_log, rank_activities
from process_analysis.case_load_chart import WINDOW_PERIODS, default_window


def exclude_from_case_start(original: PreparedLog, excluded: Collection[str]) -> PreparedLog:
    """`exclude_activities`, with each case counted from its first event (see the module)."""
    excluded = set(excluded)
    log = exclude_activities(original, excluded)  # validates; the retained events and the observation window
    if not excluded:
        return log
    case_codes, activity_positions = original._sequence_index
    retained = np.ones(len(original.events), dtype=bool)
    for activity in excluded:
        retained[activity_positions.get(activity, [])] = False
    positions = np.flatnonzero(retained)
    if not len(positions):
        return log
    # the events of a case are contiguous in the prepared log: the first position of each case
    first_of_case = np.flatnonzero(np.r_[True, case_codes[1:] != case_codes[:-1]])
    first_position = first_of_case[np.searchsorted(first_of_case, positions, side="right") - 1]
    previous = np.r_[-1, positions[:-1]]
    same_case = np.r_[False, case_codes[positions[1:]] == case_codes[positions[:-1]]]
    # the first retained event of a case is reached from the case's first event, when that one was left out
    leading = ~same_case & (first_position < positions)
    previous = np.where(same_case, previous, first_position)
    keep = same_case | leading
    intervals = _interval_frame(original.events.iloc[previous[keep]], original.events.iloc[positions[keep]])
    return PreparedLog(log.events, intervals, log.observation_start, log.observation_end, log.activity_labels)


class CaseLoadExclusions(ActivityExclusions):
    """The cache of the visualization, building each selection with `exclude_from_case_start`."""

    def _view(self, excluded: Collection[str]) -> _View:
        key = frozenset(excluded)
        if not key:
            return self._original
        if key not in self._views:
            self._views[key] = _View(exclude_from_case_start(self._original.log, key))
            if len(self._views) > self._capacity:
                self._views.popitem(last=False)
        self._views.move_to_end(key)
        return self._views[key]



# --- the window shown first and the colours, for both notebooks ------------------------------------------------------------------

def last_case_start(log: PreparedLog) -> pd.Timestamp | None:
    """When the last case of the log starts: the latest first event of a case. None for a log without events."""
    if log.events.empty:
        return None
    return log.events.groupby("case_id", sort=False)["timestamp"].min().max()


def busy_window(
    periods: pd.DataFrame, granularity: str, last_start: pd.Timestamp | None, *, relative: bool = False,
) -> tuple[int, int]:
    """The periods the time window shows first (inclusive positions in `periods`), as wide as the vendored `default_window`.

    The vendored window shows the last periods of the calendar. But a log is cut when it is extracted: after its last case starts,
    no cases come in and the load only runs down, to the few late cases still open (the domestic declarations: one case for the
    last two months, a flat row of ones at Daily). The window here ends with the period in which the last case starts. Relative
    time starts at zero, as there; when that period is not among `periods` (a time frame before or after it), the last periods."""
    count = len(periods)
    if relative or last_start is None or not count:
        return default_window(count, granularity, relative=relative)
    starts = periods["period_start"]
    if last_start < starts.iloc[0] or last_start >= periods.index[-1]:
        return default_window(count, granularity)
    last = int(starts.searchsorted(last_start, side="right")) - 1
    return max(0, last - WINDOW_PERIODS[granularity] + 1), last


# Eight colours that are told apart, also in colour blindness when next to each other in this order, and the first five from each
# other with normal vision; each has a contrast of at least 3 with white (checked with the dataviz skill's validator).
PALETTE = ["#c75400", "#1b8fb0", "#5b8c00", "#6a4ce2", "#c2187a", "#a87900", "#2b6cd4", "#00897b"]


def activity_colours(activities: Collection[str], ranked: Collection[str] = ()) -> dict[str, str]:
    """One colour per activity. The first activities of `ranked` (the busiest of the whole log, so that a selection or a filter
    changes no colour) get `PALETTE` in its order: the activities shown at first are among them. Each other activity, in
    alphabetical order, a hue around the colour wheel (those of the vendored `default_activity_colors`, which have a saturation of
    0.28 and read as grey), saturated and darkened until it has a contrast of at least 3.2 with white."""
    activities = set(activities)
    busiest = [activity for activity in dict.fromkeys(ranked) if activity in activities][:len(PALETTE)]
    colours = dict(zip(busiest, PALETTE))
    for index, activity in enumerate(sorted(activities - set(busiest))):
        hue, lightness = (0.61 + index * 0.38196601125) % 1, (0.48, 0.45, 0.54)[index % 3]
        while _contrast_on_white(hls_to_rgb(hue, lightness, 0.68)) < 3.2:
            lightness -= 0.01
        colours[activity] = "#" + "".join(f"{round(channel * 255):02x}" for channel in hls_to_rgb(hue, lightness, 0.68))
    return colours


def _contrast_on_white(rgb) -> float:
    r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb)
    return 1.05 / (0.2126 * r + 0.7152 * g + 0.0722 * b + 0.05)


# --- the choices of the assignment -----------------------------------------------------------------------------------------------

AXES = ["Calendar time", "Relative time"]
PERIODS = ["Hourly", "Daily", "Weekly", "Monthly"]


def in_order(names) -> list[str]:
    return sorted(names, key=lambda name: (name.casefold(), name))


def folded(activities: Collection[str], folds: dict) -> list[str]:
    """The activities with the members of each fold replaced by its name, in alphabetical order."""
    members = {activity for group in folds.values() for activity in group}
    return in_order([activity for activity in activities if activity not in members] + list(folds))


def new_fold(activities: Collection[str], folds: dict, name: str, members) -> tuple[str, list[str]]:
    """The name and members of one more fold; a ValueError says in plain words why it cannot be made."""
    name, members = str(name).strip(), list(dict.fromkeys(members))
    if name in folds:
        raise ValueError("This folded activity name is already in use.")
    activity_replacements({activity: activity for activity in activities}, {**folds, name: members})
    return name, members


def choices_of(saved: dict, activities: Collection[str], defaults: dict) -> dict:
    """The choices (`axis`, `period`, `activities`, `folds`) a recorded step had, as far as they are still possible, else `defaults`."""
    folds = {}
    for name, members in (saved["folds"] if isinstance(saved.get("folds"), dict) else {}).items():
        try:
            name, members = new_fold(activities, folds, name, members)
            folds[name] = members
        except (TypeError, ValueError):
            pass
    chosen = saved.get("activities")
    selected = None
    if isinstance(chosen, list):
        possible = folded(activities, folds)
        selected = [activity for activity in dict.fromkeys(chosen) if activity in possible]
    if selected is None or (chosen and not selected):  # none selected is a choice too
        folds, selected = {}, list(defaults["activities"])
    return {
        "axis": saved["axis"] if saved.get("axis") in AXES else defaults["axis"],
        "period": saved["period"] if saved.get("period") in PERIODS else defaults["period"],
        "activities": selected, "folds": folds,
    }


class CaseLoad:
    """The case load of one log. Every method reads the choices from the same dict (`axis`, `period`, `activities`, `folds`)."""

    def __init__(self, log: PreparedLog):
        self.log = log
        self._original = CaseLoadExclusions(log)
        self._folds, self._cache = {}, self._original

    def _folded(self, choices: dict) -> CaseLoadExclusions:
        folds = choices["folds"]
        if folds != self._folds:
            self._cache = CaseLoadExclusions(fold_activities(self.log, folds)) if folds else self._original
            self._folds = {name: list(members) for name, members in folds.items()}
        return self._cache

    def labels(self, choices: dict) -> dict[str, str]:
        return {name: name for name in folded(self.log.activity_labels, choices["folds"])}

    def _left_out(self, choices: dict) -> tuple[str, ...]:
        return tuple(sorted(set(self.labels(choices)) - set(choices["activities"])))

    def prepared(self, choices: dict) -> PreparedLog:
        """The events and intervals of the activities chosen."""
        return self._folded(choices).prepare(self._left_out(choices))

    def periods(self, choices: dict) -> pd.DataFrame:
        if choices["axis"] == "Relative time":
            return self._folded(choices).elapsed_periods(self._left_out(choices), choices["period"])
        return self._original.periods(choices["period"])

    def counts(self, choices: dict) -> pd.DataFrame:
        return self._folded(choices).counts(self._left_out(choices), choices["period"], relative=choices["axis"] == "Relative time")


class CaseLoads:
    """The case load of the whole log or of the cases kept of it. The activities are always those of the whole log, so that a filter
    changes neither the choices nor the colours. One log is kept prepared."""

    def __init__(self, full_log: pd.DataFrame, case: str, activity: str, time: str, lifecycle: str | None):
        self._full = full_log
        self._columns = {"case_column": case, "activity_column": activity, "timestamp_column": time, "lifecycle_column": lifecycle}
        self.activities = in_order(str(name) for name in full_log[activity].dropna().unique())
        self._latest, self._defaults, self._ranked = (None, None), None, None

    def of(self, events: pd.DataFrame) -> CaseLoad:
        if self._latest[0] is not events:
            log = prepare_log(events, **self._columns)
            self._latest = (events, CaseLoad(replace(log, activity_labels={name: name for name in self.activities})))
        return self._latest[1]

    def ranked(self) -> list[str]:
        """The activities of the whole log, the highest monthly load first."""
        if self._ranked is None:
            every = {"axis": AXES[0], "period": "Monthly", "activities": self.activities, "folds": {}}
            self._ranked = list(rank_activities(self.of(self._full).counts(every), self.activities))
        return self._ranked

    def defaults(self) -> dict:
        """The choices of a new history, and of "Reset view": the five activities with the highest monthly load of the whole log."""
        if self._defaults is None:
            load = self.of(self._full)
            every = {"axis": AXES[0], "activities": self.activities, "folds": {}}
            top = self.ranked()[:5]
            period = next((name for name in PERIODS[::-1] if not load.periods({**every, "period": name}).empty), "Daily")
            self._defaults = {"axis": AXES[0], "period": period, "activities": [name for name in self.activities if name in top], "folds": {}}
        return self._defaults
