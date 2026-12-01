"""Bounded session caches for reversible event-sequence exclusions."""

from collections import OrderedDict
from dataclasses import dataclass, field
from functools import cached_property
from typing import Collection

import pandas as pd

from process_analysis.case_load import (
    PreparedLog, count_at_snapshots, elapsed_snapshots, exclude_activities, period_snapshots,
    relative_intervals,
)


@dataclass
class _View:
    log: PreparedLog
    counts: dict[str, pd.DataFrame] = field(default_factory=dict)
    elapsed_periods: dict[str, pd.DataFrame] = field(default_factory=dict)
    elapsed_counts: dict[str, pd.DataFrame] = field(default_factory=dict)

    @cached_property
    def elapsed_intervals(self) -> pd.DataFrame:
        return relative_intervals(self.log.intervals)


class ActivityExclusions:
    """Reuse prepared sequences and counts for recently visited selections.

    Original events are indexed lazily on the first exclusion. A cache miss
    materializes retained events and pairs consecutive positions within each
    case, without parsing timestamps, sorting, or grouping cases again.
    Keep only two derived logs by default to bound memory on large datasets;
    evict their snapshot counts together. The original and its calendar/counts
    remain available for reset. Callers must treat returned frames as read-only.
    """

    def __init__(self, original: PreparedLog, max_cached_selections: int = 2):
        if max_cached_selections < 1:
            raise ValueError("Cache must retain at least one selection.")
        self._original = _View(original)
        self._capacity = max_cached_selections
        self._views: OrderedDict[frozenset[str], _View] = OrderedDict()
        self._periods: dict[str, pd.DataFrame] = {}

    def _view(self, excluded: Collection[str]) -> _View:
        key = frozenset(excluded)
        if not key:
            return self._original
        if key not in self._views:
            # Validate and build before changing the cache, including eviction.
            self._views[key] = _View(exclude_activities(self._original.log, key))
            if len(self._views) > self._capacity:
                self._views.popitem(last=False)
        self._views.move_to_end(key)
        return self._views[key]

    def prepare(self, excluded: Collection[str]) -> PreparedLog:
        """Always derive from the original; selection order/duplicates do not matter."""
        return self._view(excluded).log

    def periods(self, granularity: str) -> pd.DataFrame:
        """Calendar bounds stay independent of exclusions and their counts."""
        if granularity not in self._periods:
            log = self._original.log
            self._periods[granularity] = period_snapshots(
                log.observation_start, log.observation_end, granularity,
            )
        return self._periods[granularity]

    def elapsed_periods(self, excluded: Collection[str], granularity: str) -> pd.DataFrame:
        view = self._view(excluded)
        if granularity not in view.elapsed_periods:
            view.elapsed_periods[granularity] = elapsed_snapshots(view.elapsed_intervals, granularity)
        return view.elapsed_periods[granularity]

    def counts(
        self, excluded: Collection[str], granularity: str, *, relative: bool = False,
    ) -> pd.DataFrame:
        """Compute each selection, time axis and granularity once per cached view."""
        periods = self.elapsed_periods(excluded, granularity) if relative else self.periods(granularity)
        view = self._view(excluded)
        counts = view.elapsed_counts if relative else view.counts
        if granularity not in counts:
            # Coarser snapshots are identical rows of an already counted finer
            # grid. Reuse them instead of regrouping/sorting all intervals.
            for cached in counts.values():
                if periods.index.isin(cached.index).all():
                    counts[granularity] = cached.reindex(periods.index)
                    break
            else:
                intervals = view.elapsed_intervals if relative else view.log.intervals
                counts[granularity] = count_at_snapshots(intervals, periods.index)
        return counts[granularity]
