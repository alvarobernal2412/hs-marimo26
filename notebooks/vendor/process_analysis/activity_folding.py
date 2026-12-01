"""Relabel groups of activities in their recorded case sequences."""

from collections.abc import Collection, Mapping

from process_analysis.case_load import PreparedLog


def activity_replacements(
    labels: Mapping[str, str], folds: Mapping[str, Collection[str]],
) -> dict[str, str]:
    """Validate disjoint folds and map each member to its shared name."""
    reserved = set(labels) | set(labels.values())
    replacements = {}
    for name, members in folds.items():
        if not name.strip():
            raise ValueError("Enter a name for the folded activity.")
        if name in reserved:
            raise ValueError("Choose a name that differs from existing activities.")
        members = set(members)
        if len(members) < 2:
            raise ValueError("Select at least two activities to fold.")
        if members - labels.keys() or members.intersection(replacements):
            raise ValueError("Select activities that are still available to fold.")
        replacements.update(dict.fromkeys(members, name))
    return replacements


def fold_activities(
    original: PreparedLog, folds: Mapping[str, Collection[str]],
) -> PreparedLog:
    """Replace activity names in events and intervals, preserving their order."""
    if not folds:
        return original

    replacements = activity_replacements(original.activity_labels, folds)
    names = {activity: replacements.get(activity, activity) for activity in original.activity_labels}
    labels = {
        activity: label for activity, label in original.activity_labels.items()
        if activity not in replacements
    }
    labels.update({name: name for name in folds})
    return PreparedLog(
        original.events.assign(activity=original.events["activity"].map(names)),
        original.intervals.assign(next_activity=original.intervals["next_activity"].map(names)),
        original.observation_start, original.observation_end, labels,
    )
