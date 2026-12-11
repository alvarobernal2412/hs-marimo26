# /// script
# requires-python = ">=3.13"
# dependencies = [
#     "marimo>=0.25.2",
#     "pandas>=3.1.0",
#     "pyarrow>=15",
#     "numpy",
#     "altair>=5.5",
#     "vegafusion>=2.0",
#     "plotly>=7.1.0",
#     "anywidget",
# ]
#
# [tool.marimo.opengraph]
# title = "04 Lecture - Performance Analysis"
# ///

import marimo

__generated_with = "0.25.2"
app = marimo.App(width="full", app_title="04 Lecture - Performance Analysis", css_file="04_lecture-performance.css")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Performance Analysis

    This notebook shows the patterns for performance analysis on an event log: the domestic declarations of the BPI Challenge
    2020 or the Sepsis cases. Choose the log first, then narrow
    the log (a time frame and a case attribute); everything below is drawn from what you keep: how often activities repeat in a
    case (rework), the event tables, when cases arrive and close, how the events of one activity spread over the calendar, how
    many cases are open over time (case load), how long it takes from one activity to another (cycle time) and how that changes
    over the log (performance spectrum).

    Nothing is saved in this notebook. If marimo shows a message that something failed, or the page stops responding, reload the page.
    """)
    return


@app.cell(hide_code=True)
def _():
    import sys as _sys
    from pathlib import Path

    import altair as alt
    import marimo as mo
    import pandas as pd

    # large tables are charted (marimo's Visualize and Explore tabs) by vegafusion instead of being capped at 5,000 rows
    alt.data_transformers.enable("vegafusion")

    def _folder_of_this_notebook():
        try:
            folder = Path(str(mo.notebook_location()))
            if folder.is_dir():
                return folder
        except Exception:
            pass
        return Path.cwd()

    HERE = _folder_of_this_notebook()
    # the helper modules (`lib/`) and the libraries that come with the notebooks (`vendor/`: the case load visualization)
    for _folder in (HERE / "lib", HERE / "vendor"):
        if str(_folder) not in _sys.path:
            _sys.path.insert(0, str(_folder))
    import display_util as du
    import initial_analysis_kit as ak
    import performance_kit as pk

    return HERE, ak, du, mo, pd, pk


@app.cell(hide_code=True)
def _(HERE, ak, mo):
    # The version of the notebooks and the button that stops the app, on every page, before anything else
    stop_button = mo.ui.run_button(label="Stop the app")
    ak.app_bar(mo, HERE, stop_button)
    return (stop_button,)


@app.cell(hide_code=True)
def _(ak, mo, stop_button):
    # made here, not inside the helper: marimo answers the click of a button only when it is a variable of the notebook
    confirm_stop = mo.ui.button(label="Yes, stop the app", kind="danger", on_click=lambda _: ak.stop_app())
    ak.stop_confirmation(mo, confirm_stop) if stop_button.value else None
    return (confirm_stop,)


@app.cell(hide_code=True)
def _(mo):
    # The event logs of this notebook (places in the notebooks folder, both public). Choosing another log draws everything below
    # again for it.
    LOGS = {
        "Domestic declarations": "data/DomesticDeclarations.parquet",
        "Sepsis cases": "data/SepsisCases2020EventLog.xes",
    }
    log_picker = mo.ui.dropdown(
        options=LOGS, value="Domestic declarations", label="Choose an event log", allow_select_none=False,
    )
    log_picker
    return LOGS, log_picker


@app.cell(hide_code=True)
def _(HERE, ak, log_picker, mo):
    LOG_NAME = log_picker.selected_key
    with mo.status.spinner(title="Loading the event log…"):
        _path = HERE / log_picker.value
        full_log = ak.load_log(_path)
    CASE, ACTIVITY, TIME = ak.CASE_ID, ak.ACTIVITY, ak.TIMESTAMP
    # the lifecycle choices are offered only for a log with a lifecycle (the domestic declarations have none)
    HAS_LIFECYCLE = ak.ACTIVITY_EXTENDED in full_log.columns
    mo.md(
        f"{LOG_NAME}: **{full_log[CASE].nunique():,}** cases, **{len(full_log):,}** events, from "
        f"{full_log[TIME].min():%d %b %Y} to {full_log[TIME].max():%d %b %Y}."
    )
    return ACTIVITY, CASE, HAS_LIFECYCLE, LOG_NAME, TIME, full_log


@app.cell(hide_code=True)
def _(ACTIVITY, ak, event_log):
    def activity_column(with_lifecycle):
        """The activity, or the activity with its lifecycle transition ("A_Submitted_complete") to focus on one part of it."""
        return ak.ACTIVITY_EXTENDED if with_lifecycle and ak.ACTIVITY_EXTENDED in event_log.columns else ACTIVITY

    def activities_of(column):
        return sorted(str(value) for value in event_log[column].dropna().unique())

    return activities_of, activity_column


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Filter the Log

    Everything below is drawn from the log as filtered here. **Time frame**: only the cases that start and end inside it are kept
    (as in the initial analysis), so no case is cut in half at the edges. **Case log**: one row per case of that time frame. Filter it
    with the menu of a column (for example the amount of a declaration, or the age of a Sepsis patient): the rest of the notebook keeps only the cases the table keeps, as soon as the
    filter changes.
    """)
    return


@app.cell(hide_code=True)
def _(CASE, TIME, ak, full_log, mo):
    time_frame = ak.time_frame(full_log, CASE, TIME)
    window_origin = ak.window_origin(time_frame)
    case_window_slider = mo.ui.range_slider(
        start=0, stop=time_frame["stop"], step=1, value=[0, time_frame["stop"]],
        label=f"Time frame in {'days' if time_frame['unit'] == 'D' else 'hours'} after {time_frame['start']:%d %b %Y}",
        full_width=True, debounce=True,
    )
    case_window_slider
    return case_window_slider, time_frame, window_origin


@app.cell(hide_code=True)
def _(CASE, TIME, ak, case_window_slider, full_log, mo, pk, time_frame, window_origin):
    windowed_log = pk.filter_log(
        full_log, CASE, TIME, window=ak.time_frame_window(case_window_slider.value, time_frame["stop"]), origin=window_origin,
    )
    mo.stop(windowed_log.empty, mo.callout(mo.md("No case lies completely inside this time frame: widen it."), kind="warn"))
    return (windowed_log,)


@app.cell(hide_code=True)
def _(ACTIVITY, CASE, TIME, ak, windowed_log):
    # the case log of the initial analysis
    case_log = ak.build_case_log(
        windowed_log, CASE, ACTIVITY, TIME, ak.classify_attributes(windowed_log, CASE, ACTIVITY, TIME)["case_features"]
    ).reset_index()
    return (case_log,)


@app.cell(hide_code=True)
def _(ak, case_log, du, mo):
    # The column filters of the case log, as plain data: the rest of the notebook follows them as they change (`ak.follow_filters`).
    # Made with the table: a new time frame makes a new table without filters, and the filter starts again from none.
    get_case_filters, set_case_filters = mo.state([])
    case_table = ak.follow_filters(du.table(case_log, page_size=5, label="Case log"), set_case_filters)
    case_table
    return case_table, get_case_filters


@app.cell(hide_code=True)
def _(CASE, TIME, ak, case_log, full_log, get_case_filters, mo, pk, windowed_log):
    case_filters = get_case_filters()
    kept_case_log = ak.filter_log(case_log, case_filters)
    event_log = pk.filter_log(windowed_log, CASE, TIME, cases=kept_case_log[CASE]) if case_filters else windowed_log
    mo.stop(
        event_log.empty,
        mo.callout(mo.md("The filter keeps no case: change it in the case log."), kind="warn"),
    )
    _filter = f" Filter: {ak.filter_words(case_filters)}." if case_filters else " No filter applied."
    mo.md(
        f"Kept **{event_log[CASE].nunique():,}** of {full_log[CASE].nunique():,} cases (**{len(event_log):,}** events), from "
        f"{event_log[TIME].min():%d %b %Y} to {event_log[TIME].max():%d %b %Y}.{_filter}"
    )
    return case_filters, event_log, kept_case_log


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Event Tables

    The tables of the initial analysis, for the log as filtered above. **Global Attributes**: the attributes every activity fills.
    **Local Attributes**: the attributes common to the schemas of the chosen activities. **Case Inspection**: all events of one
    case; use the column menu of the table to freeze the columns you want to keep in view. **Case Log**: one row per case kept.
    **Raw Events**: the whole log.
    """)
    return


@app.cell(hide_code=True)
def _(ACTIVITY, CASE, TIME, ak, event_log, mo):
    attribute_classes = ak.classify_attributes(event_log, CASE, ACTIVITY, TIME)
    events_tab = mo.ui.tabs({_name: "" for _name in (
        "Global Attributes", "Local Attributes", "Case Inspection", "Case Log", "Raw Events")})
    events_tab
    return attribute_classes, events_tab


@app.cell(hide_code=True)
def _(attribute_classes, du, event_log, events_tab):
    _columns = [
        column for column in attribute_classes["mandatory"] + attribute_classes["standard"]
        if column not in attribute_classes["case_features"]
    ]
    du.table(event_log[_columns], page_size=15) if events_tab.value == "Global Attributes" else None
    return


@app.cell(hide_code=True)
def _(attribute_classes, mo):
    _activities = attribute_classes["activity_list"]
    activity_multiselect = mo.ui.multiselect(
        options=_activities, value=_activities[:1], label="Select activities to see local attributes"
    )
    hide_case_features_checkbox = mo.ui.checkbox(label="Hide attributes that are also case-level attributes")
    return activity_multiselect, hide_case_features_checkbox


@app.cell(hide_code=True)
def _(activity_multiselect, ak, attribute_classes, du, event_log, events_tab, hide_case_features_checkbox, mo):
    _shown = None
    if events_tab.value == "Local Attributes":
        _table = ak.local_attribute_view(
            event_log, list(activity_multiselect.value), attribute_classes, bool(hide_case_features_checkbox.value)
        )
        _shown = mo.vstack([
            activity_multiselect, hide_case_features_checkbox,
            du.table(_table, page_size=15) if activity_multiselect.value else mo.md("_No activities selected._"),
        ])
    _shown
    return


@app.cell(hide_code=True)
def _(CASE, event_log, mo):
    _cases = sorted(str(case) for case in event_log[CASE].unique())
    inspected_case = mo.ui.dropdown(options=_cases, value=_cases[0], label="Select case", searchable=True)
    return (inspected_case,)


@app.cell(hide_code=True)
def _(ACTIVITY, CASE, TIME, du, event_log, events_tab, inspected_case, mo):
    _shown = None
    if events_tab.value == "Case Inspection":
        _events = event_log[event_log[CASE].astype(str) == inspected_case.value]
        _first = [CASE, ACTIVITY, TIME]
        _shown = mo.vstack([
            inspected_case,
            du.table(_events[_first + [c for c in _events.columns if c not in _first]], page_size=20, max_columns=None),
        ])
    _shown
    return


@app.cell(hide_code=True)
def _(du, events_tab, kept_case_log):
    du.table(kept_case_log, page_size=15) if events_tab.value == "Case Log" else None
    return


@app.cell(hide_code=True)
def _(du, event_log, events_tab):
    du.table(event_log, page_size=15, max_columns=None) if events_tab.value == "Raw Events" else None
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Rework Analysis

    How often each activity happens in each case. Tick the checkbox to include the lifecycle transition in the activity.
    **Occurrences per case**: one row per case, one column per activity; sort or filter it to find cases with a high or a specific
    number of repetitions. **Most in one case**: the highest number of occurrences of each activity in one case.
    **Distribution**: how many cases have an activity once, twice, and so on.
    """)
    return


@app.cell(hide_code=True)
def _(HAS_LIFECYCLE, mo):
    rework_lifecycle = mo.ui.checkbox(label="Include activity lifecycle?", value=False)
    rework_lifecycle if HAS_LIFECYCLE else None
    return (rework_lifecycle,)


@app.cell(hide_code=True)
def _(CASE, activity_column, event_log, mo, pk, rework_lifecycle):
    incidence = pk.activity_incidence(event_log, CASE, activity_column(rework_lifecycle.value))
    # one strip; what a tab shows is drawn by a cell of its own below (one table per cell, as in the initial analysis)
    rework_tab = mo.ui.tabs({_name: "" for _name in ("Occurrences per case", "Most in one case", "Distribution")})
    rework_tab
    return incidence, rework_tab


@app.cell(hide_code=True)
def _(du, incidence, rework_tab):
    du.table(
        incidence.reset_index(), page_size=10, max_columns=None, label="Occurrences of each activity per case"
    ) if rework_tab.value == "Occurrences per case" else None
    return


@app.cell(hide_code=True)
def _(du, incidence, rework_tab):
    du.table(
        incidence.max().rename("most in one case").rename_axis("activity").reset_index(), page_size=10
    ) if rework_tab.value == "Most in one case" else None
    return


@app.cell(hide_code=True)
def _(incidence, mo):
    _columns = list(incidence.columns)
    rework_activity = mo.ui.dropdown(options=_columns, value=_columns[0], label="Select activity", searchable=True)
    return (rework_activity,)


@app.cell(hide_code=True)
def _(incidence, mo, pk, rework_activity, rework_tab):
    rework_chart = pk.count_histogram(incidence[rework_activity.value], f"How often {rework_activity.value} happens in a case")
    mo.vstack([rework_activity, rework_chart]) if rework_tab.value == "Distribution" else None
    return (rework_chart,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Case Arrival-Closure

    ### Activity Load

    Each event is counted in the period it happened. **Colour by position in case**: coloured by where it stands, the **first**
    event of its case (the case arrives), a **middle** one, the **last** one (the case closes) or the **only** one. With
    **Position of an event among** set to a column (for example the activity, or the lifecycle state on/off), an event's position
    is counted among the events of its case with the same value of that column: **first** is then the moment a case first reaches
    that activity or state. **Only the value** narrows the chart to one value of that column.

    **Colour by activity** (or activity with lifecycle): one colour per activity, most frequent first. Click an entry of the
    legend to hide or show it; double-click it to see only that activity, for example per day to see the load of one activity.
    """)
    return


@app.cell(hide_code=True)
def _(ACTIVITY, HAS_LIFECYCLE, ak, full_log, mo):
    # made from the whole log, not the filtered one: a new filter keeps the choices made here
    _columns = [ACTIVITY, ak.ACTIVITY_EXTENDED, ak.LIFECYCLE_STATE, ak.LIFECYCLE] + [
        column for column in full_log.columns
        if column not in (ak.CASE_ID, ak.TIMESTAMP) and full_log[column].dtype == "string" and full_log[column].nunique() <= 50
    ]
    _options = {"the case": ""} | {column: column for column in dict.fromkeys(_columns) if column in full_log.columns}
    arrival_column = mo.ui.dropdown(options=_options, value="the case", label="Position of an event among")
    arrival_period = mo.ui.dropdown(options={"Day": "D", "Week": "W", "Month": "MS"}, value="Week", label="Period")
    arrival_colour = mo.ui.dropdown(
        options=["Position in case", "Activity", *(["Activity with lifecycle"] if HAS_LIFECYCLE else [])],
        value="Position in case", label="Colour by",
    )
    return arrival_colour, arrival_column, arrival_period


@app.cell(hide_code=True)
def _(activities_of, arrival_colour, arrival_column, arrival_period, mo):
    arrival_value = mo.ui.dropdown(
        options=activities_of(arrival_column.value) if arrival_column.value else [],
        label="Only the value", searchable=True, allow_select_none=True, disabled=not arrival_column.value,
    )
    _by_position = arrival_colour.value == "Position in case"
    mo.hstack(
        [arrival_colour, *([arrival_column, arrival_value] if _by_position else []), arrival_period], justify="start", gap=2
    )
    return (arrival_value,)


@app.cell(hide_code=True)
def _(
    CASE,
    TIME,
    activity_column,
    arrival_colour,
    arrival_column,
    arrival_period,
    arrival_value,
    event_log,
    pk,
):
    if arrival_colour.value == "Position in case":
        _by = arrival_column.value or None
        _classes = pk.order_classes(event_log, CASE, TIME, by=_by)
        _events = event_log
        if _by and arrival_value.value is not None:
            _keep = event_log[_by] == arrival_value.value
            _events, _classes = event_log[_keep], _classes[_keep]
        _title = "Number of events by position in case"
        if _by:
            _title = f"Number of events by position among the events of a case with the same {_by}"
            if arrival_value.value is not None:
                _title += f" ({arrival_value.value})"
        arrival_chart = pk.arrival_figure(
            pk.arrival_counts(_events, TIME, _classes, arrival_period.value), _title,
            x_range=pk.arrival_window(_events, CASE, TIME, arrival_period.value),
        )
    else:
        _column = activity_column(arrival_colour.value == "Activity with lifecycle")
        arrival_chart = pk.arrival_figure(
            pk.arrival_counts(event_log, TIME, event_log[_column], arrival_period.value),
            f"Number of events by {arrival_colour.value.lower()}", legend_title="Activity",
            x_range=pk.arrival_window(event_log, CASE, TIME, arrival_period.value),
        )
    arrival_chart
    return (arrival_chart,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Activity Heatmap

    The events of one activity per day, as a calendar: one grid per month, one row per week. Choose the activity and the year;
    tick the checkbox to choose an activity together with its lifecycle transition. Days without events take the lowest colour of the scale.
    """)
    return


@app.cell(hide_code=True)
def _(HAS_LIFECYCLE, mo):
    heatmap_lifecycle = mo.ui.checkbox(label="Include activity lifecycle?", value=False)
    heatmap_lifecycle if HAS_LIFECYCLE else None
    return (heatmap_lifecycle,)


@app.cell(hide_code=True)
def _(activities_of, activity_column, heatmap_lifecycle, mo):
    heatmap_column = activity_column(heatmap_lifecycle.value)
    _activities = activities_of(heatmap_column)
    heatmap_activity = mo.ui.dropdown(options=_activities, value=_activities[0], label="Select activity", searchable=True)
    return heatmap_activity, heatmap_column


@app.cell(hide_code=True)
def _(TIME, event_log, heatmap_activity, heatmap_column, mo, pk):
    heatmap_per_day = pk.activity_day_counts(event_log, TIME, heatmap_column, heatmap_activity.value)
    _years = [str(year) for year in pk.available_years(heatmap_per_day)]
    mo.stop(not _years, mo.hstack([heatmap_activity, mo.md("The activity has no events.")], justify="start", gap=2))
    calendar_year = mo.ui.dropdown(options=_years, value=_years[0], label="Select year")
    calendar_log_scale = mo.ui.checkbox(label="Logarithmic colours", value=False)
    mo.hstack([heatmap_activity, calendar_year, calendar_log_scale], justify="start", gap=2)
    return calendar_log_scale, calendar_year, heatmap_per_day


@app.cell(hide_code=True)
def _(calendar_log_scale, calendar_year, heatmap_activity, heatmap_per_day, pk):
    calendar_chart = pk.calendar_heatmap(
        heatmap_per_day, int(calendar_year.value), f"Occurrences of {heatmap_activity.value}", log_scale=calendar_log_scale.value
    )
    calendar_chart
    return (calendar_chart,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Case Load

    The number of active cases over time, grouped by the next recorded activity of each case
    (case load visualization by Marcel Hollenstein). Choose the activities to analyse, then click **Submit**.
    The chart covers the time frame chosen at the top of the notebook; the time window slider under the chart moves through its
    periods.
    """)
    return


@app.cell(hide_code=True)
def _():
    # The case load visualization (`process_analysis`, in vendor/: put on the path by the first cell)
    from html import escape

    from case_load_kit import CaseLoadExclusions, activity_colours, busy_window, last_case_start
    from process_analysis.activity_folding import activity_replacements, fold_activities
    from process_analysis.activity_picker import ActivityPicker
    from process_analysis.color_picker import ColorPicker
    from process_analysis.case_load import (
        case_load_table,
        filter_periods,
        prepare_log,
        rank_activities,
    )
    from process_analysis.activity_labels import (
        activity_groups,
        activity_options as make_activity_options,
    )
    from process_analysis.case_load_chart import (
        case_load_figure,
        resolve_activity_colors,
    )

    return (
        CaseLoadExclusions,
        ActivityPicker,
        activity_colours,
        busy_window,
        last_case_start,
        ColorPicker,
        activity_groups,
        activity_replacements,
        case_load_figure,
        case_load_table,
        escape,
        filter_periods,
        fold_activities,
        make_activity_options,
        prepare_log,
        rank_activities,
        resolve_activity_colors,
    )


@app.cell(hide_code=True)
def _(mo):
    def section(content, class_name=""):
        return mo.Html(f'<section class="pa-section {class_name}">{content}</section>')

    def hint(text):
        return mo.md(text).style({
            "color": "var(--pa-muted)", "font-size": "0.85rem",
            "font-family": "ui-sans-serif, system-ui, sans-serif",
        })

    return hint, section


@app.cell(hide_code=True)
def _(ACTIVITY, CASE, TIME, ak, event_log, mo, prepare_log):
    # The case load is computed from the log loaded above (its own notebook chose a file and its columns here)
    with mo.status.spinner(title="Preparing the case load…"):
        original_log = prepare_log(
            event_log, case_column=CASE, activity_column=ACTIVITY, timestamp_column=TIME, lifecycle_column=ak.LIFECYCLE,
        )
    return (original_log,)


@app.cell(hide_code=True)
def _(LOG_NAME, mo, original_log, section):
    section(mo.Html(
        f'<div class="pa-source"><span>{LOG_NAME}</span>'
        f'<span>{original_log.events.case_id.nunique():,} cases · '
        f'{len(original_log.events):,} events</span></div>'
    ), "pa-overview")
    return


@app.cell(hide_code=True)
def _(CaseLoadExclusions, original_log):
    # a case counts from its first event, also when activities before its first selected one are left out (`lib/case_load_kit.py`)
    original_cache = CaseLoadExclusions(original_log)
    return (original_cache,)


@app.cell(hide_code=True)
def _(CaseLoadExclusions, analysis_log, original_cache, original_log):
    exclusion_cache = original_cache if analysis_log is original_log else CaseLoadExclusions(analysis_log)
    return (exclusion_cache,)


@app.cell(hide_code=True)
def _(mo):
    reset_exclusions = mo.ui.button(
        value=0, on_click=lambda count: count + 1, label="Reset view",
    )
    return (reset_exclusions,)


@app.cell(hide_code=True)
def _(mo, reset_exclusions):
    _reset_count = reset_exclusions.value
    time_axis = mo.ui.dropdown(
        options=["Calendar time", "Relative time"], value="Calendar time",
        label="Time axis", full_width=True,
    )
    return (time_axis,)


@app.cell(hide_code=True)
def _(time_axis):
    relative_time = time_axis.value == "Relative time"
    return (relative_time,)


@app.cell(hide_code=True)
def _(make_activity_options, original_cache, original_log, rank_activities):
    _all_order = rank_activities(original_cache.counts([], "Monthly"), original_log.activity_labels)
    original_activity_options = dict(sorted(
        make_activity_options(_all_order, original_log.activity_labels).items(),
        key=lambda item: (item[0].casefold(), item[0]),
    ))
    initial_activities = [activity for activity in original_activity_options.values() if activity in _all_order[:5]]
    return initial_activities, original_activity_options


@app.cell(hide_code=True)
def _(mo, original_log, reset_exclusions):
    _reset_count = reset_exclusions.value
    _log = original_log
    get_activity_preset, set_activity_preset = mo.state(None)
    return get_activity_preset, set_activity_preset


@app.cell(hide_code=True)
def _(mo, original_log, reset_exclusions):
    _reset_count = reset_exclusions.value
    _log = original_log
    get_activity_folds, set_activity_folds = mo.state({})
    get_fold_review, set_fold_review = mo.state((None, False), allow_self_loops=True)
    # A fold can restore its prior member choices until a filter explicitly targets it.
    fold_selection_to_restore = {}
    return (
        fold_selection_to_restore, get_activity_folds, get_fold_review,
        set_activity_folds, set_fold_review,
    )


@app.cell(hide_code=True)
def _(fold_activities, get_activity_folds, original_log):
    activity_folds = get_activity_folds()
    analysis_log = fold_activities(original_log, activity_folds)
    return activity_folds, analysis_log


@app.cell(hide_code=True)
def _(analysis_log, make_activity_options, original_activity_options, original_log):
    if analysis_log is original_log:
        activity_options = original_activity_options
    else:
        activity_options = dict(sorted(
            make_activity_options(list(analysis_log.activity_labels), analysis_log.activity_labels).items(),
            key=lambda item: (item[0].casefold(), item[0]),
        ))
    return (activity_options,)


@app.cell(hide_code=True)
def _(activity_groups, activity_options, fold_selection_to_restore, mo, set_activity_preset):
    def _quick_select(ids):
        fold_selection_to_restore.clear()
        set_activity_preset(ids)

    activity_quick_selects = {
        prefix: mo.ui.button(
            on_click=lambda _, ids=[activity_options[label] for label in labels]: _quick_select(ids),
            label=f"Select all {prefix}",
            tooltip=f"Select only these {len(labels)} activities and update the chart.",
        )
        for prefix, labels in activity_groups(activity_options).items()
    }
    return (activity_quick_selects,)


@app.cell(hide_code=True)
def _(fold_selection_to_restore, mo, reset_exclusions, set_activity_preset):
    _reset_count = reset_exclusions.value

    def _include_all(count):
        fold_selection_to_restore.clear()
        set_activity_preset(None)
        return count + 1

    include_all_activities = mo.ui.button(
        value=0,
        on_click=_include_all,
        label="Include all activities",
    )
    return (include_all_activities,)


@app.cell(hide_code=True)
def _(analysis_log, selected_activities):
    excluded_activities = tuple(sorted(set(analysis_log.activity_labels) - set(selected_activities)))
    return (excluded_activities,)


@app.cell(hide_code=True)
def _(excluded_activities, exclusion_cache):
    prepared = exclusion_cache.prepare(excluded_activities)
    return (prepared,)


@app.cell(hide_code=True)
def _(escape, hint, mo, original_log, prepared, selected_activities):
    _summary = (
        f"{len(selected_activities)} of {len(prepared.activity_labels)} activities · "
        f"{len(prepared.events):,} of {len(original_log.events):,} events retained"
    )
    if prepared.events.empty:
        selection_status = mo.callout("No activities selected. Choose activities and click Submit, or include all activities.", kind="info")
    elif prepared.intervals.empty:
        selection_status = mo.vstack([
            hint(_summary),
            mo.callout("No active cases remain for this selection.", kind="info"),
        ])
    else:
        selection_status = hint(_summary)
    _next_activities = set(prepared.intervals["next_activity"])
    activities_without_waiting_time = [
        activity for activity in selected_activities if activity not in _next_activities
    ]
    selection_explanation = ""
    if activities_without_waiting_time:
        _names = ", ".join(prepared.activity_labels[a] for a in activities_without_waiting_time)
        selection_explanation = (
            f"No active time leads to these activities in the selected case sequences: {_names}. "
            "They are the first event of their cases (a case counts from its first event), "
            "or they happen at the same timestamp as the event before them, which adds no active time."
        )
        selection_status = mo.vstack([
            selection_status, mo.callout(mo.Html(escape(selection_explanation)), kind="info"),
        ])
    return activities_without_waiting_time, selection_explanation, selection_status


@app.cell(hide_code=True)
def _(excluded_activities, exclusion_cache):
    _excluded = excluded_activities

    def snapshot_data(granularity, *, relative=False):
        return exclusion_cache.counts(_excluded, granularity, relative=relative)

    return (snapshot_data,)


@app.cell(hide_code=True)
def _(mo, original_cache, original_log, reset_exclusions):
    _reset_count = reset_exclusions.value
    _default_period = next((period for period in ["Monthly", "Weekly", "Daily", "Hourly"]
        if not original_cache.periods(period).empty), "Daily")
    granularity = mo.ui.dropdown(
        options=["Hourly", "Daily", "Weekly", "Monthly"], value=_default_period,
        label="Period", full_width=True,
    )
    # the one timeline is the time frame at the top of the notebook: the case load covers all of the filtered log
    date_range = (original_log.observation_start.date(), original_log.observation_end.date())
    return date_range, granularity


@app.cell(hide_code=True)
def _(
    activity_options,
    get_activity_preset,
    include_all_activities,
    initial_activities,
):
    activity_defaults = get_activity_preset()
    if activity_defaults is None:
        activity_defaults = list(activity_options.values()) if include_all_activities.value else initial_activities
    return (activity_defaults,)


@app.cell(hide_code=True)
def _(
    ActivityPicker,
    activity_defaults,
    activity_options,
    fold_selection_to_restore,
    mo,
):
    def _record_filter_changes(change):
        changed = set(change.old) ^ set(change.new)
        for activity in changed.union(change.owner.selection_targets):
            fold_selection_to_restore.pop(activity, None)

    _picker = ActivityPicker(
        options=list(activity_options.items()),
        selected=activity_defaults,
    )
    _picker.observe(_record_filter_changes, names="selected")
    activities = mo.ui.anywidget(_picker)
    return (activities,)


@app.cell(hide_code=True)
def _(activities, activity_options):
    # The picker synchronizes only the submitted selection.
    _valid_ids = set(activity_options.values())
    selected_activities = [
        activity for activity in dict.fromkeys(activities.value["selected"])
        if activity in _valid_ids
    ]
    return (selected_activities,)


@app.cell(hide_code=True)
def _(
    activity_folds,
    activity_replacements,
    fold_selection_to_restore,
    get_fold_review,
    mo,
    original_activity_options,
    original_log,
    selected_activities,
    set_activity_folds,
    set_activity_preset,
    set_fold_review,
):
    _assigned = {activity for members in activity_folds.values() for activity in members}
    _available = {
        label: activity for label, activity in original_activity_options.items()
        if activity not in _assigned
    }

    def _check_fold(name, members):
        name = name.strip()
        members = tuple(dict.fromkeys(members))
        if name in activity_folds:
            raise ValueError("This folded activity name is already in use.")
        activity_replacements(original_log.activity_labels, {**activity_folds, name: members})
        return name, members

    def _validate_fold(values):
        values = values or {}
        try:
            _check_fold(values.get("name", ""), [_available[label] for label in values.get("members", [])])
        except KeyError:
            return "Select activities that are still available to fold."
        except ValueError as error:
            return str(error)
        return None

    def newly_included_activities(members):
        selected = set(selected_activities)
        if selected.isdisjoint(members):
            return []
        return [activity for activity in members if activity not in selected]

    def apply_activity_fold(name, members):
        name, members = _check_fold(name, members)
        fold_selection_to_restore[name] = tuple(activity for activity in selected_activities if activity in members)
        set_activity_preset(list(dict.fromkeys(
            name if activity in members else activity for activity in selected_activities
        )))
        set_fold_review((None, False))
        set_activity_folds({**activity_folds, name: members})

    def _submit_fold(values):
        if values is None:
            return
        name, members = _check_fold(values["name"], values["members"])
        if newly_included_activities(members):
            set_fold_review(((name, members), True))
        else:
            apply_activity_fold(name, members)

    def _unfold(name):
        members = fold_selection_to_restore.pop(name, ()) or activity_folds[name]
        selection = []
        for activity in selected_activities:
            selection.extend(members if activity == name else (activity,))
        set_activity_preset(selection)
        set_fold_review((None, False))
        set_activity_folds({group: members for group, members in activity_folds.items() if group != name})

    fold_form = None
    _pending, _keep_open = get_fold_review()
    if _pending is None and len(_available) >= 2:
        fold_form = mo.md("{members}\n\n{name}").batch(
            members=mo.ui.multiselect(_available, label="Activities to fold", full_width=True),
            name=mo.ui.text(label="New activity name", placeholder="e.g. Release", full_width=True),
        ).form(
            bordered=False, submit_button_label="Fold activities", validate=_validate_fold, on_change=_submit_fold,
        )
    unfold_buttons = {
        name: mo.ui.button(label="Unfold", on_click=lambda _, name=name: _unfold(name))
        for name in activity_folds
    }
    return apply_activity_fold, fold_form, newly_included_activities, unfold_buttons


@app.cell(hide_code=True)
def _(
    activity_folds,
    apply_activity_fold,
    escape,
    fold_form,
    get_fold_review,
    hint,
    mo,
    newly_included_activities,
    original_log,
    set_fold_review,
    unfold_buttons,
):
    _pending, _keep_open = get_fold_review()
    confirm_fold = None
    cancel_fold = None
    fold_preview = ""
    if _pending is not None:
        _name, _members = _pending
        _new_members = newly_included_activities(_members)
        _names = ", ".join(original_log.activity_labels[activity] for activity in _new_members)
        fold_preview = (
            f"Folding as {_name} will also include events from {_names}."
            if _new_members else f"Ready to apply the fold as {_name}."
        )
        confirm_fold = mo.ui.button(label="Apply fold", on_click=lambda _: apply_activity_fold(*_pending))
        cancel_fold = mo.ui.button(label="Cancel", on_click=lambda _: set_fold_review((None, True)))
        _editor = mo.vstack([
            mo.callout(mo.Html(escape(fold_preview)), kind="warn" if _new_members else "info"),
            mo.hstack([confirm_fold, cancel_fold], justify="start", wrap=True),
        ])
    else:
        _editor = fold_form if fold_form is not None else hint("At least two available activities are needed to create another fold.")

    _rows = []
    for _name, _members in activity_folds.items():
        _member_names = ", ".join(original_log.activity_labels[activity] for activity in _members)
        _rows.append(mo.vstack([
            mo.Html(f"<strong>{escape(_name)}</strong><br>{escape(_member_names)}").style({
                "overflow-wrap": "anywhere",
            }),
            unfold_buttons[_name],
        ], gap=0.25))
    folding_panel = mo.accordion({"Activity folding": mo.vstack([
        hint("Choose two or more activities to replace with a shared name in this analysis."),
        _editor,
        *_rows,
    ])}, expanded=bool(activity_folds) or _keep_open)
    return cancel_fold, confirm_fold, fold_preview, folding_panel


@app.cell(hide_code=True)
def _(
    activities,
    activity_quick_selects,
    date_range,
    granularity,
    hint,
    include_all_activities,
    mo,
    relative_time,
    reset_exclusions,
    section,
    selection_status,
    time_axis,
):
    _time_filters = (
        [hint("Each case starts at its first event.")] if relative_time else []
    )
    if relative_time and granularity.value == "Monthly":
        _time_filters.append(hint("Monthly uses fixed 30-day periods."))
    # Its own notebook shows these controls in the sidebar; here they sit above the chart of their section.
    section(mo.vstack([
        mo.hstack([time_axis, granularity, *_time_filters], justify="start", align="end", wrap=True, gap=1),
        activities,
        hint("Quick selects replace the selection and apply immediately."),
        mo.hstack(list(activity_quick_selects.values()), justify="start", wrap=True),
        mo.hstack([include_all_activities, reset_exclusions], justify="start", wrap=True),
        selection_status,
    ], gap=1), "pa-controls")
    return


@app.cell(hide_code=True)
def _(
    ColorPicker,
    activity_colours,
    mo,
    original_cache,
    original_log,
    rank_activities,
    reset_exclusions,
):
    _reset_count = reset_exclusions.value
    # Use the complete original registry so exclusions never reassign colors
    # or discard a custom color that should reappear after a reset.
    # the busiest activities get the most distinct colours (`lib/case_load_kit.py`)
    default_colors = activity_colours(
        list(original_log.activity_labels), rank_activities(original_cache.counts([], "Monthly"), original_log.activity_labels),
    )
    color_inputs = mo.ui.dictionary({
        activity: mo.ui.anywidget(ColorPicker(color=color, default_color=color))
        for activity, color in default_colors.items()
    })
    return color_inputs, default_colors


@app.cell(hide_code=True)
def _(original_log, reset_exclusions):
    _reset_count = reset_exclusions.value
    _log = original_log
    fold_color_values = {}
    return (fold_color_values,)


@app.cell(hide_code=True)
def _(activity_folds, ColorPicker, default_colors, fold_color_values, mo):
    fold_default_colors = {name: default_colors[members[0]] for name, members in activity_folds.items()}
    for _unfolded in fold_color_values.keys() - activity_folds.keys():
        del fold_color_values[_unfolded]
    def _save_colors(values):
        fold_color_values.update({name: value["color"] for name, value in values.items()})

    fold_color_inputs = mo.ui.dictionary({
        name: mo.ui.anywidget(ColorPicker(color=fold_color_values.get(name, color), default_color=color))
        for name, color in fold_default_colors.items()
    }, on_change=_save_colors)
    return fold_color_inputs, fold_default_colors


@app.cell(hide_code=True)
def _(analysis_log, make_activity_options, mo, reset_exclusions):
    _reset_count = reset_exclusions.value
    _labels = analysis_log.activity_labels
    _all_activity_options = make_activity_options(sorted(_labels, key=_labels.get), _labels)
    color_activity = mo.ui.dropdown(
        options=_all_activity_options,
        value=next(iter(_all_activity_options), None),
        searchable=True, label="Activity to recolor", full_width=True,
        disabled=not _all_activity_options,
    )
    return (color_activity,)


@app.cell(hide_code=True)
def _(color_inputs, default_colors, fold_color_inputs, fold_default_colors, resolve_activity_colors):
    activity_colors, _invalid_colors = resolve_activity_colors({**default_colors, **fold_default_colors}, {
        **{activity: color_inputs[activity].value["color"] for activity in default_colors},
        **{name: fold_color_inputs[name].value["color"] for name in fold_default_colors},
    })
    return (activity_colors,)


@app.cell(hide_code=True)
def _(color_activity, color_inputs, fold_color_inputs, hint, mo):
    if color_activity.value is not None:
        _activity = color_activity.value
        _inputs = color_inputs if _activity in color_inputs else fold_color_inputs
        color_panel = mo.vstack([
            color_activity,
            _inputs[_activity],
            hint("Pick a swatch or choose any color. Changes apply automatically."),
        ])
    else:
        color_panel = hint("No next activities available to recolor.")
    return (color_panel,)


@app.cell(hide_code=True)
def _(
    busy_window, date_range, filter_periods, granularity, last_case_start, make_window_slider, original_cache, original_log,
):
    calendar_periods = original_cache.periods(granularity.value)
    calendar_visible_periods = filter_periods(calendar_periods, *date_range)
    # the window opens where the last case starts, not on the late cases a log ends with (`lib/case_load_kit.py`)
    calendar_window_slider = make_window_slider(
        calendar_visible_periods, granularity.value,
        busy_window(calendar_visible_periods, granularity.value, last_case_start(original_log)),
    )
    return calendar_periods, calendar_visible_periods, calendar_window_slider


@app.cell(hide_code=True)
def _(excluded_activities, exclusion_cache, granularity, make_window_slider, relative_time):
    elapsed_periods = None
    elapsed_window_slider = None
    if relative_time:
        elapsed_periods = exclusion_cache.elapsed_periods(excluded_activities, granularity.value)
        elapsed_window_slider = make_window_slider(
            elapsed_periods, granularity.value, busy_window(elapsed_periods, granularity.value, None, relative=True),
        )
    return elapsed_periods, elapsed_window_slider


@app.cell(hide_code=True)
def _(calendar_periods, elapsed_periods, relative_time):
    periods = elapsed_periods if relative_time else calendar_periods
    return (periods,)


@app.cell(hide_code=True)
def _(granularity, relative_time, snapshot_data):
    snapshot_counts = snapshot_data(granularity.value, relative=relative_time)
    return (snapshot_counts,)


@app.cell(hide_code=True)
def _(selected_activities, snapshot_counts):
    # Every selected activity gets its own segment, including zero-count ones.
    # Unselected events have already been removed; no residual bucket is added.
    grouped_counts = snapshot_counts.reindex(columns=selected_activities, fill_value=0)
    return (grouped_counts,)


@app.cell(hide_code=True)
def _(calendar_visible_periods, elapsed_periods, relative_time):
    visible_periods = elapsed_periods if relative_time else calendar_visible_periods
    return (visible_periods,)


@app.cell(hide_code=True)
def _(mo):
    def make_window_slider(periods, granularity, window):
        return mo.ui.range_slider(
            start=0, stop=max(1, len(periods) - 1), step=1,
            value=list(window),
            debounce=False, show_value=False, full_width=True,
            disabled=len(periods) < 2, label="Time window",
        )

    return (make_window_slider,)


@app.cell(hide_code=True)
def _(calendar_window_slider, elapsed_window_slider, relative_time):
    window_slider = elapsed_window_slider if relative_time else calendar_window_slider
    return (window_slider,)


@app.cell(hide_code=True)
def _(window_slider):
    selected_window = tuple(int(index) for index in window_slider.value)
    return (selected_window,)


@app.cell(hide_code=True)
def _(
    activity_colors,
    analysis_log,
    case_load_figure,
    granularity,
    grouped_counts,
    mo,
    selected_window,
    visible_periods,
):
    # Counts retain the full analysis range. Send only the visible bars to the
    # browser; the separate slider can navigate to every retained snapshot.
    _first, _last = selected_window
    displayed_periods = visible_periods.iloc[_first:_last + 1]
    figure = case_load_figure(
        displayed_periods, grouped_counts.loc[displayed_periods.index],
        granularity.value, list(analysis_log.activity_labels), activity_colors,
        window=(0, max(0, len(displayed_periods) - 1)),
        activity_labels=analysis_log.activity_labels,
    )
    chart = mo.ui.plotly(figure, config={
        "displaylogo": False, "responsive": True, "scrollZoom": False,
        "displayModeBar": "hover",
        "modeBarButtonsToRemove": [
            "zoom2d", "pan2d", "select2d", "lasso2d", "zoomIn2d", "zoomOut2d",
            "autoScale2d", "resetScale2d",
        ],
    })
    return chart, displayed_periods


@app.cell(hide_code=True)
def _(
    chart,
    escape,
    granularity,
    grouped_counts,
    hint,
    mo,
    prepared,
    relative_time,
    section,
    selected_window,
    visible_periods,
    window_slider,
):
    activities_without_visible_load = []
    activity_window_message = ""
    if visible_periods.empty:
        _caption = (
            "No active case intervals for this selection." if relative_time else "No periods in this date range."
        )
        _endpoints = hint("")
    else:
        _first, _last = selected_window
        _format = "%d %b %Y %H:%M" if granularity.value == "Hourly" else "%d %b %Y"

        def _label(duration_or_date):
            return str(duration_or_date) if relative_time else duration_or_date.strftime(_format)

        _starts, _ends = visible_periods["period_start"], visible_periods["period_end"]
        _basis = "since case start" if relative_time else "UTC"
        _caption = (
            f"{_label(_starts.iloc[_first])} – {_label(_ends.iloc[_last])} "
            f"· {_last - _first + 1} periods · {_basis}"
        )
        _endpoints = mo.hstack([
            hint(_label(_starts.iloc[0])), hint(_label(_ends.iloc[-1])),
        ])
        _window_counts = grouped_counts.loc[visible_periods.index[_first:_last + 1]]
        activities_without_visible_load = _window_counts.columns[~_window_counts.any()].tolist()
        if activities_without_visible_load:
            _names = ", ".join(prepared.activity_labels[a] for a in activities_without_visible_load)
            activity_window_message = (
                f"No active cases at {granularity.value.lower()} snapshots in this visible window for: {_names}. "
                "These activities remain selected and in the legend."
            )
    section(mo.vstack([
        mo.Html(f'<div class="pa-plot">{chart}</div>'),
        mo.vstack([
            hint(_caption), window_slider, _endpoints,
            mo.Html(escape(activity_window_message)),
        ], gap=0.4).style({"padding": "0.75rem 0.25rem 0"}),
    ], gap=0.25), "pa-chart")
    return activities_without_visible_load, activity_window_message


@app.cell(hide_code=True)
def _(folding_panel, mo):
    folding_panel
    return


@app.cell(hide_code=True)
def _(color_panel, hint, mo):
    mo.accordion({
        "Activity colors": color_panel,
        "Notes": hint("""
            In Calendar time, bars count active cases at the next period boundary (UTC),
            either the next hour or the following midnight.
            Weeks run Monday–Sunday; the final incomplete period is omitted.
            The time frame at the top of the notebook sets the dates.

            In Relative time, each case starts at zero at its first event.
            Bars count active cases at the beginning of each elapsed period across all
            retained cases. Monthly uses 30-day periods. The slider changes the visible
            window in either view.

            Colors show each case's next recorded activity among those selected.
            Removing an activity removes its events and rebuilds the case sequences.
            Edit the activity selection, then click Submit to update the chart.
            A case counts from its first event: the time before its first selected
            activity is active time with that activity next.
            Repeated activities and lifecycle transitions remain in order.
            Cases count during [event time, next event time); the final event ends
            the observed lifetime. This is a retrospective view of the log.

            The initial five activities are ranked by monthly snapshot counts.
            The activity list is alphabetical. Quick selects replace the selection
            with a group from the current dataset and update the chart immediately.
            Include all activities clears the activity filter. Reset view restores
            the initial selection, time axis, period, window and colors, and clears folds.
        """),
    }, multiple=True)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Cycle Time Analysis

    ### Delay Histogram

    The time from one point of a case to another, for every case that has both: from the first or last occurrence of an activity
    (or the first or last event of the case) to the first or last occurrence of another. Tick the checkbox to include the lifecycle
    transition in the activity and focus on one part of its lifecycle.
    """)
    return


@app.cell(hide_code=True)
def _(HAS_LIFECYCLE, mo):
    delay_lifecycle = mo.ui.checkbox(label="Include activity lifecycle?", value=False)
    delay_lifecycle if HAS_LIFECYCLE else None
    return (delay_lifecycle,)


@app.cell(hide_code=True)
def _(activities_of, activity_column, delay_lifecycle, mo):
    ANY_EVENT = "Any event of the case"
    delay_column = activity_column(delay_lifecycle.value)
    _options = [ANY_EVENT] + activities_of(delay_column)
    _which = ["first", "last"]
    delay_from = mo.ui.dropdown(options=_options, value=ANY_EVENT, label="From", searchable=True)
    delay_from_which = mo.ui.dropdown(options=_which, value="first", label="occurrence")
    delay_to = mo.ui.dropdown(options=_options, value=ANY_EVENT, label="To", searchable=True)
    delay_to_which = mo.ui.dropdown(options=_which, value="last", label="occurrence")
    delay_unit = mo.ui.dropdown(options={"hours": "h", "days": "D", "weeks": "W"}, value="days", label="Unit")
    delay_bins = mo.ui.slider(start=10, stop=200, step=10, value=50, label="Bars", show_value=True)
    mo.vstack([
        mo.hstack([delay_from, delay_from_which, delay_to, delay_to_which], justify="start", gap=2),
        mo.hstack([delay_unit, delay_bins], justify="start", gap=2),
    ])
    return (
        ANY_EVENT,
        delay_bins,
        delay_column,
        delay_from,
        delay_from_which,
        delay_to,
        delay_to_which,
        delay_unit,
    )


@app.cell(hide_code=True)
def _(
    ANY_EVENT,
    CASE,
    TIME,
    delay_bins,
    delay_column,
    delay_from,
    delay_from_which,
    delay_to,
    delay_to_which,
    delay_unit,
    event_log,
    mo,
    pk,
):
    _start = (None if delay_from.value == ANY_EVENT else delay_from.value, delay_from_which.value)
    _end = (None if delay_to.value == ANY_EVENT else delay_to.value, delay_to_which.value)
    case_delays = pk.case_delays(event_log, CASE, TIME, delay_column, _start, _end, unit=delay_unit.value)
    mo.stop(case_delays.empty, mo.md("No case has both of these activities."))
    delay_chart = pk.delay_histogram(case_delays, bins=delay_bins.value, unit=delay_unit.value)
    delay_chart
    return (delay_chart,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Performance Spectrum

    One line per case, from its first occurrence of the **source** activity (top) to the first occurrence of the **target**
    activity after it (bottom), placed on the calendar (or, with **Time axis**, on the relative log time: the time since the first
    event of the log). Steep lines are fast cases, flat lines slow ones; how they change along the log shows how the performance between the two activities changes over
    time. Use the slider under the chart to zoom into a part of the log.
    """)
    return


@app.cell(hide_code=True)
def _(ACTIVITY, activities_of, mo):
    _activities = activities_of(ACTIVITY)
    # no pair is chosen for the student: the chart appears once a source and a target are chosen
    spectrum_source = mo.ui.dropdown(options=_activities, label="Source activity", searchable=True)
    spectrum_target = mo.ui.dropdown(options=_activities, label="Target activity", searchable=True)
    spectrum_unit = mo.ui.dropdown(
        options={"Calendar time": "", "Relative log time in hours": "h", "Relative log time in days": "D",
                 "Relative log time in weeks": "W"},
        value="Calendar time", label="Time axis",
    )
    mo.hstack([spectrum_source, spectrum_target, spectrum_unit], justify="start", gap=2)
    return spectrum_source, spectrum_target, spectrum_unit


@app.cell(hide_code=True)
def _(ACTIVITY, CASE, TIME, event_log, mo, pk, spectrum_source, spectrum_target):
    mo.stop(
        spectrum_source.value is None or spectrum_target.value is None,
        mo.md("_Choose a source and a target activity to draw the performance spectrum._"),
    )
    _, spectrum_total = pk.spectrum_segments(event_log, CASE, TIME, ACTIVITY, spectrum_source.value, spectrum_target.value, limit=0)
    mo.stop(
        spectrum_total == 0,
        mo.md(f"No case has **{spectrum_target.value}** at or after **{spectrum_source.value}**: choose other activities."),
    )
    spectrum_limit = mo.ui.slider(
        start=0, stop=spectrum_total, value=min(2000, spectrum_total), step=1, label="Cases shown", show_value=True, full_width=True
    )
    spectrum_limit
    return spectrum_limit, spectrum_total


@app.cell(hide_code=True)
def _(
    ACTIVITY,
    CASE,
    TIME,
    event_log,
    mo,
    pk,
    spectrum_limit,
    spectrum_source,
    spectrum_target,
    spectrum_total,
    spectrum_unit,
):
    _segments, _ = pk.spectrum_segments(
        event_log, CASE, TIME, ACTIVITY, spectrum_source.value, spectrum_target.value, unit=spectrum_unit.value or None,
        limit=spectrum_limit.value,
    )
    spectrum_chart = pk.spectrum_figure(_segments, spectrum_source.value, spectrum_target.value, spectrum_unit.value or None)
    mo.vstack([
        mo.md(f"Showing **{len(_segments):,}** of the **{spectrum_total:,}** cases that have both activities (spread evenly over the log)."),
        spectrum_chart,
    ])
    return (spectrum_chart,)


if __name__ == "__main__":
    app.run()
