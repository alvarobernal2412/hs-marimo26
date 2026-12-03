"""The case load of `04_lecture-performance.py` counts a case from its first event.

The case load visualization (vendored in `vendor/process_analysis`) shows, at each point in time, the active cases by their next
selected activity. When activities are left out it rebuilds each case from the remaining events only, so a case started at its
first *selected* event: the time before it was not counted. Selecting only the activities that end a case (A_Pending, A_Denied,
A_Cancelled) then left every case with a single event and drew nothing. Here a case counts from its very first event: the time
up to its first selected activity is active time with that activity next. Between selected activities nothing changes. The
vendored copy stays as it was; `CaseLoadExclusions` is its cache with this rule.
"""
from __future__ import annotations

from typing import Collection

import numpy as np

from process_analysis.activity_exclusions import ActivityExclusions, _View
from process_analysis.case_load import PreparedLog, _interval_frame, exclude_activities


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
