"""The stops of the guided tutorial and how a student's maps are matched to them.

The recorded tutorial history is the answer key: each step that carries an annotation tagged `goal` is a stop. The notebook passes the
data in (the adapter of the recorded history, the log, the controls as they are now); nothing here knows marimo.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import bpm_kit as kit
import initial_analysis_kit as ak

GOAL = "goal"
PASSED = "This is the map of stop {k}, “{title}”, which you have passed. Its annotations are under Annotations found."
DETOUR = "This map is not the next stop on the road. Look around as long as you like; the road picks up where you left it."
WRONG_FILTER = "The settings are right, but the filter keeps other events than this stop: it keeps the cases {cases}."
LOG_LABELS = {"data/dfg-example.xes": "DFG example", "data/SepsisCases2020EventLog.xes": "Sepsis cases"}
SETTING_KEYS = ("activities", "map_type", "allow_loops", "show_empty", "folds", "case_notion", "activity_column", "time_frame", "filter")


@dataclass(frozen=True)
class Stop:
    id: str  # the recorded step (state) that carries the goal annotation
    title: str
    goal: str
    annotations: tuple[str, ...]  # the annotation ids (`annotationId` in the panel's tree JSON) of the step's other annotations
    log: str
    settings: dict | None  # None for a stop without a map


def _settings_at(adapter, state_id: str) -> dict:
    """The settings the recorded map of `state_id` was drawn with, in the keys of the drawn settings of notebook 03. The map's own
    `case_notion` argument is "application", so the case column comes from the `to_lcm_log` step."""
    drawn = ak.params_at(adapter, state_id, "draw_map") or {}
    lcm = ak.params_at(adapter, state_id, "to_lcm_log") or {}
    keys = ("activities", "map_type", "allow_loops", "show_empty", "folds")
    found = kit.normalise_settings({k: drawn[k] for k in keys if k in drawn})
    return {
        **{k: found[k] for k in keys},
        "case_notion": lcm.get("case_column", ak.CASE_ID),
        "activity_column": lcm.get("activity_column", ak.ACTIVITY),
        "time_frame": lcm.get("window"),
        "filter": ak.recorded_filter_at(adapter, state_id),
    }


def stops_of(adapter) -> list[Stop]:
    """One stop per recorded step with an annotation tagged `goal` (text "<title>\\n<goal>"), in history order."""
    stops, log = [], None
    for state_id, node in adapter.get_tree().nodes.items():
        if node.operation.name == "choose_log":
            log = node.params.get("name")
        goals = [a for a in node.annotations if GOAL in [t.name for t in a.tags]]
        if not goals:
            continue
        title, _, goal = goals[0].note.partition("\n")
        annotations = tuple(a.annotation_id for a in node.annotations if a is not goals[0])
        settings = _settings_at(adapter, state_id) if node.operation.name == "draw_map" else None
        stops.append(Stop(state_id, title, goal, annotations, log, settings))
    return stops


def _canonical(settings: dict, names: list[str]) -> dict:
    """The settings without the filter, in a form that compares equal when they mean the same map."""
    s = kit.normalise_settings(settings)
    window = s.get("time_frame")
    return {
        "activities": frozenset(names if s["activities"] is None else s["activities"]),
        "map_type": s["map_type"], "allow_loops": s["allow_loops"], "show_empty": s["show_empty"],
        "folds": {name: frozenset(members) for name, members in s["folds"].items()},
        "case_notion": s["case_notion"], "activity_column": s.get("activity_column") or ak.ACTIVITY,
        "time_frame": None if window is None else tuple(window),
    }


def same_map(drawn: dict, target: dict, names: list[str]) -> bool:
    """Every setting but the filter is the same. No activities chosen and all of them are the same; activities and the members of a
    fold are compared as sets."""
    return _canonical(drawn, names) == _canonical(target, names)


def same_events(log, filter_a, filter_b) -> bool:
    """Whether the two filters keep the same events of `log`."""
    return set(ak.filter_log(log, filter_a).index) == set(ak.filter_log(log, filter_b).index)


def _cases(log, filters) -> list[str]:
    return list(ak.filter_log(log, filters)[ak.CASE_ID].unique())


@dataclass
class Progress:
    current: int = 0  # the index of the next stop to reach; len(stops) once every stop is reached
    steps: int = 0
    detours: int = 0
    log: str | None = None
    drawn: dict | None = None

    def to_json(self) -> str:
        return json.dumps(asdict(self))

    @staticmethod
    def from_json(text: str) -> "Progress":
        """The progress saved as `to_json` wrote it; a damaged file gives a fresh one."""
        try:
            data = json.loads(text)
            progress = Progress(**{k: data[k] for k in ("current", "steps", "detours", "log", "drawn")})
        except (ValueError, TypeError, KeyError):
            return Progress()
        counts = (progress.current, progress.steps, progress.detours)
        ok = all(isinstance(n, int) and not isinstance(n, bool) for n in counts)
        ok = ok and isinstance(progress.log, (str, type(None))) and isinstance(progress.drawn, (dict, type(None)))
        return progress if ok else Progress()


def on_log(progress: Progress, stops: list[Stop], name: str) -> tuple[Progress, int | None, str]:
    """A log was chosen: counts a step, records the log and forgets the drawn settings (they were for the other log). Returns the
    index of the stop reached (a stop without a map is reached by choosing its log), else None, and the message."""
    new = replace(progress, steps=progress.steps + 1, log=name, drawn=None)
    if new.current < len(stops) and stops[new.current].settings is None and stops[new.current].log == name:
        return replace(new, current=new.current + 1), new.current, ""
    return new, None, ""


def _matches(stop: Stop, progress: Progress, log_frame, drawn: dict, names: list[str]) -> bool:
    return (
        stop.settings is not None and progress.log == stop.log and same_map(drawn, stop.settings, names)
        and same_events(log_frame, drawn.get("filter") or [], stop.settings["filter"])
    )


def on_map(progress: Progress, stops: list[Stop], log_frame, drawn: dict, names: list[str]) -> tuple[Progress, int | None, str]:
    """A map was drawn: counts a step and records the settings. The current stop is reached when the log, the settings and the events
    the filter keeps are those of the stop. Returns the new progress, the index reached (or None) and the message."""
    new = replace(progress, steps=progress.steps + 1, drawn=drawn)
    if new.current >= len(stops):
        return new, None, ""
    if _matches(stops[new.current], new, log_frame, drawn, names):
        return replace(new, current=new.current + 1), new.current, ""
    for k, stop in enumerate(stops[: new.current], start=1):
        if _matches(stop, new, log_frame, drawn, names):
            return new, None, PASSED.format(k=k, title=stop.title)
    target = stops[new.current]
    new = replace(new, detours=new.detours + 1)
    if target.settings is not None and new.log == target.log and same_map(drawn, target.settings, names):
        return new, None, WRONG_FILTER.format(cases=", ".join(_cases(log_frame, target.settings["filter"])))
    return new, None, DETOUR


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def next_step(progress: Progress, stops: list[Stop], now: dict, log_name: str | None, log_frame, names: list[str]) -> dict:
    """What to do next to reach the current stop, as the `next` of the guide trait: `{"label", "targets"}`, or `{}` when every stop
    is reached. `now` holds the controls as they are now (the keys of the drawn settings, `filter` is the drawn filter)."""
    if progress.current >= len(stops):
        return {}
    stop = stops[progress.current]
    if log_name != stop.log:
        label = LOG_LABELS.get(stop.log, stop.log)
        return {"label": f"Choose “{label}” in the log picker.", "targets": [{"control": "log"}]}
    target = stop.settings
    if target is None:
        return {}
    wanted, got = _canonical(target, names), _canonical(now, names)
    if got["activity_column"] != wanted["activity_column"]:
        return {"label": f"Set the activity column to `{wanted['activity_column']}`.", "targets": [{"control": "activity_column"}]}
    if got["map_type"] != wanted["map_type"]:
        label = {v: k for k, v in kit.MAP_TYPES.items()}[wanted["map_type"]]
        return {"label": f"Set the abstraction to {label}.", "targets": [{"control": "abstraction"}]}
    if got["activities"] != wanted["activities"]:
        chosen = [n for n in names if n in wanted["activities"]]
        return {"label": f"Select the activities {_join(chosen)}.", "targets": [{"control": "activities"}]}
    words = {"allow_loops": "self-loops", "show_empty": "empty traces", "folds": "folds", "case_notion": "the case notion", "time_frame": "the time frame"}
    other = [words[key] for key in got if key in words and got[key] != wanted[key]]
    if other:
        return {"label": f"Set {_join(other)} as the stop needs.", "targets": [{"control": "settings"}]}
    refresh = {"control": "refresh"}
    column = {"artifactName": "event_log", "granularity": "column", "detail": ak.CASE_ID}
    if same_events(log_frame, now.get("filter") or [], target["filter"]):
        return {"label": "Press Refresh visualization.", "targets": [refresh]}
    if same_events(log_frame, [], target["filter"]):
        return {"label": "Clear the filter, then press Refresh visualization.", "targets": [column, refresh]}
    cases = _join(_cases(log_frame, target["filter"]))
    return {"label": f"Filter the {ak.CASE_ID} column to keep {cases}, then press Refresh visualization.", "targets": [column, refresh]}


def tutorial_folder(base: Path | None = None) -> Path:
    """The folder of the tutorial (`provenance/`, the student's history, and `progress.json`). A `server.pid` inside holds the pid of
    the server that uses it; another pid (or none) means a past session, so the folder is emptied first."""
    folder = Path(base) if base is not None else Path(tempfile.gettempdir()) / "hs-marimo26-tutorial"
    folder.mkdir(parents=True, exist_ok=True)
    pid_file, mine = folder / "server.pid", str(os.getpid())
    if not pid_file.is_file() or pid_file.read_text().strip() != mine:
        for child in folder.iterdir():
            if child.is_dir():
                shutil.rmtree(child)
            else:
                child.unlink()
        pid_file.write_text(mine)
    return folder
