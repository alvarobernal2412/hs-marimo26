"""English display labels for BPI Challenge 2012; source IDs stay unchanged.

Work activity names are translated from Dutch. Application and offer status
codes are expanded for readability. Keep the namespaces to distinguish, for
example, an accepted application from an accepted offer. Unknown names pass
through verbatim so an unmapped activity never disappears from the analysis.
"""


BPI2012_ACTIVITY_LABELS = {
    "A_SUBMITTED": "Application: Submitted",
    "A_PARTLYSUBMITTED": "Application: Partially submitted",
    "A_PREACCEPTED": "Application: Pre-accepted",
    "A_ACCEPTED": "Application: Accepted",
    "A_FINALIZED": "Application: Finalized",
    "A_APPROVED": "Application: Approved",
    "A_REGISTERED": "Application: Registered",
    "A_ACTIVATED": "Application: Activated",
    "A_DECLINED": "Application: Declined",
    "A_CANCELLED": "Application: Cancelled",
    "O_SELECTED": "Offer: Selected",
    "O_CREATED": "Offer: Created",
    "O_SENT": "Offer: Sent",
    "O_SENT_BACK": "Offer: Sent back",
    "O_ACCEPTED": "Offer: Accepted",
    "O_DECLINED": "Offer: Declined",
    "O_CANCELLED": "Offer: Cancelled",
    "W_Afhandelen leads": "Work: Process leads",
    "W_Beoordelen fraude": "Work: Assess fraud",
    "W_Completeren aanvraag": "Work: Complete application",
    "W_Nabellen incomplete dossiers": "Work: Call about incomplete files",
    "W_Nabellen offertes": "Work: Call about offers",
    "W_Valideren aanvraag": "Work: Validate application",
    "W_Wijzigen contractgegevens": "Work: Change contract details",
}


def english_activity_labels(activities: list[str]) -> dict[str, str]:
    """Build display metadata once for the original activities in a log."""
    return {
        activity: BPI2012_ACTIVITY_LABELS.get(activity, activity)
        for activity in activities
    }


def activity_options(activities: list[str], labels: dict[str, str]) -> dict[str, str]:
    """Keep every ID selectable even when raw names collide with display labels."""
    options = {}
    for activity in activities:
        label = labels.get(activity, activity)
        candidate = f"{label} [{activity}]" if label != activity else activity
        while candidate in options:
            candidate += f" [{activity}]"
        options[candidate] = activity
    return options


def activity_groups(options: dict[str, str]) -> dict[str, list[str]]:
    """Group selector labels by the first token of their original activity ID."""
    groups: dict[str, list[str]] = {}
    for label, activity in options.items():
        tokens = activity.replace("_", " ", 1).split(maxsplit=1)
        prefix = tokens[0] if tokens else activity
        groups.setdefault(prefix, []).append(label)
    return dict(sorted(groups.items(), key=lambda item: (item[0].casefold(), item[0])))
