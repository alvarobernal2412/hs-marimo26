# /// script
# requires-python = ">=3.13"
# dependencies = [
#     "marimo>=0.25.2",
#     "pandas>=3.1.0",
#     "pyarrow>=15",
#     "altair>=5.5",
#     "vegafusion>=2.0",
#     "plotly>=7.1.0",
#     "pm4py",
# ]
#
# [tool.marimo.opengraph]
# title = "06 Lecture - Conformance Checking"
# ///

import marimo

__generated_with = "0.25.2"
app = marimo.App(width="full", app_title="06 Lecture - Conformance Checking")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Conformance Checking

    This notebook shows the patterns for conformance checking on an event log: the Sepsis cases or the purchasing example. Choose
    the log first, then narrow it (a time frame and a case attribute); everything below is checked on what you keep: one **Declare
    constraint** and the cases that violate it, a **Declare model** discovered from the log, and a **BPMN model** (discovered from
    the log or a file of your own) that the log is aligned with.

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
    # the helper modules (`lib/`)
    if str(HERE / "lib") not in _sys.path:
        _sys.path.insert(0, str(HERE / "lib"))
    import conformance_kit as ck
    import display_util as du
    import initial_analysis_kit as ak
    import performance_kit as pk

    return HERE, ak, ck, du, mo, pk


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
    # The event logs of this notebook (places in the notebooks folder, both public). Choosing another log checks everything below
    # again for it.
    LOGS = {
        "Sepsis cases": "data/SepsisCases2020EventLog.xes",
        "Purchasing example": "data/Purchasing-Example.csv",
    }
    log_picker = mo.ui.dropdown(options=LOGS, value="Sepsis cases", label="Choose an event log", allow_select_none=False)
    log_picker
    return (log_picker,)


@app.cell(hide_code=True)
def _(HERE, ak, ck, log_picker, mo):
    with mo.status.spinner(title="Loading the event log…"):
        full_log = ck.load_log(HERE / log_picker.value)
    CASE, ACTIVITY, TIME = ak.CASE_ID, ak.ACTIVITY, ak.TIMESTAMP
    mo.md(
        f"{log_picker.selected_key}: **{full_log[CASE].nunique():,}** cases, **{len(full_log):,}** events, from "
        f"{full_log[TIME].min():%d %b %Y} to {full_log[TIME].max():%d %b %Y}."
    )
    return ACTIVITY, CASE, TIME, full_log


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Filter the Log

    Everything below is checked on the log as filtered here. **Time frame**: only the cases that start and end inside it are kept
    (as in the initial analysis), so no case is cut in half at the edges. **Case log**: one row per case of that time frame. Filter it
    with the menu of a column (for example the age of a Sepsis patient): the rest of the notebook keeps only the cases the table
    keeps, as soon as the filter changes.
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
    return (get_case_filters,)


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
    return event_log, kept_case_log


@app.cell(hide_code=True)
def _(ACTIVITY, CASE, TIME, ck, event_log):
    # The activities of every case kept, in order: what the constraints and the models are checked on
    traces = ck.case_traces(event_log, CASE, ACTIVITY, TIME)
    # the activities, the most frequent first
    activity_list = [str(a) for a in event_log[ACTIVITY].value_counts().index]
    return activity_list, traces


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
    ## Declare Constraint

    Check one binary Declare constraint between two activities, **A** and **B**, and see how many cases violate it.
    **Fitness** of a case: 1 when the constraint is never violated, lower the more of its activations are violated; the fitness of
    the log is the mean over the cases. The table lists the cases that violate the constraint: sort or filter it.
    """)
    return


@app.cell(hide_code=True)
def _(activity_list, ck, mo):
    declare_first = mo.ui.dropdown(options=activity_list, value=activity_list[0], label="Activity A", searchable=True)
    declare_template = mo.ui.dropdown(options=list(ck.DECLARE_TEMPLATES), value="response", label="Declare constraint")
    declare_second = mo.ui.dropdown(
        options=activity_list, value=activity_list[min(1, len(activity_list) - 1)], label="Activity B", searchable=True,
    )
    mo.hstack([declare_first, declare_template, declare_second], justify="start", gap=2)
    return declare_first, declare_second, declare_template


@app.cell(hide_code=True)
def _(ACTIVITY, CASE, TIME, ck, declare_first, declare_second, declare_template, event_log, mo):
    declare_result = ck.check_declare(
        event_log, CASE, ACTIVITY, TIME, declare_template.value, declare_first.value, declare_second.value,
    )
    violating_cases = declare_result[declare_result["fitness"] < 1.0].sort_values(["fitness", CASE]).reset_index(drop=True)
    _summary = ck.declare_summary(declare_result)
    mo.md(
        f"`{declare_template.value}({declare_first.value}, {declare_second.value})`: "
        f"{ck.declare_meaning(declare_template.value, declare_first.value, declare_second.value)}.  \n"
        f"**Fitness:** {_summary['fitness']:.3f} · **Violating cases:** {_summary['violating']:,} of {_summary['cases']:,}"
    )
    return (violating_cases,)


@app.cell(hide_code=True)
def _(du, mo, violating_cases):
    du.table(violating_cases, page_size=10, label="Cases that violate the constraint") if len(violating_cases) else mo.md(
        "_No case violates the constraint._"
    )
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Inspection of Violating Cases

    All events of one case that violates the constraint. Use the column menu of the table to freeze the columns you want to keep
    in view.
    """)
    return


@app.cell(hide_code=True)
def _(CASE, mo, violating_cases):
    _cases = violating_cases[CASE].tolist()
    violating_case = mo.ui.dropdown(options=_cases, value=_cases[0] if _cases else None, label="Select case", searchable=True)
    return (violating_case,)


@app.cell(hide_code=True)
def _(ACTIVITY, CASE, TIME, du, event_log, mo, violating_case):
    mo.stop(violating_case.value is None, mo.md("_No case violates the constraint._"))
    _events = event_log[event_log[CASE].astype(str) == violating_case.value]
    _first = [CASE, ACTIVITY, TIME]
    mo.vstack([
        violating_case,
        du.table(_events[_first + [c for c in _events.columns if c not in _first]], page_size=20, max_columns=None),
    ])
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Discover a Declare Model

    The Declare constraints that hold on the log with high probability. Choose the templates and the activities to look for, and how
    often a constraint must hold: **support**, the share of the cases where it applies, and **confidence**, the share of those where it
    holds. Each row of the table is a constraint between **activity** (A) and **target** (B; empty for a template of one activity).
    """)
    return


@app.cell(hide_code=True)
def _(activity_list, ck, mo):
    discovery_templates = mo.ui.multiselect(options=ck.DISCOVERY_TEMPLATES, value=list(ck.DECLARE_TEMPLATES), label="Templates")
    discovery_activities = mo.ui.multiselect(options=activity_list, value=activity_list[:10], label="Activities")
    discovery_support = mo.ui.slider(start=0.05, stop=1.0, step=0.05, value=0.8, label="Minimum support", show_value=True)
    discovery_confidence = mo.ui.slider(start=0.05, stop=1.0, step=0.05, value=0.8, label="Minimum confidence", show_value=True)
    mo.vstack([
        mo.hstack([discovery_templates, discovery_activities], justify="start", gap=2, wrap=True),
        mo.hstack([discovery_support, discovery_confidence], justify="start", gap=2),
    ])
    return discovery_activities, discovery_confidence, discovery_support, discovery_templates


@app.cell(hide_code=True)
def _(
    ACTIVITY,
    CASE,
    TIME,
    ck,
    discovery_activities,
    discovery_confidence,
    discovery_support,
    discovery_templates,
    du,
    event_log,
    mo,
):
    mo.stop(
        not discovery_templates.value or not discovery_activities.value, mo.md("_Choose at least one template and one activity._"),
    )
    with mo.status.spinner(title="Discovering the Declare model…"):
        declare_model = ck.discover_declare(
            event_log, CASE, ACTIVITY, TIME, templates=list(discovery_templates.value), activities=list(discovery_activities.value),
            min_support=discovery_support.value, min_confidence=discovery_confidence.value,
        )
    mo.vstack([
        mo.md(f"**{len(declare_model):,}** constraints found."),
        du.table(declare_model, page_size=15, label="Discovered Declare model"),
    ]) if len(declare_model) else mo.md("_No constraint holds this often: lower the minimum support or confidence._")
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## BPMN Model

    How well the log fits a BPMN model. The model is **discovered** from the log with the inductive miner (a higher noise
    threshold leaves out rarer behaviour, for a simpler model) or **uploaded** from a `.bpmn` file of your own. Only the activities
    chosen here are kept in the log before it is checked against the model (and the discovered model has only those). A red arrow
    goes back: a loop.
    """)
    return


@app.cell(hide_code=True)
def _(mo):
    model_source = mo.ui.radio(
        options=["Discover from the log", "Upload a .bpmn file"], value="Discover from the log", label="Model", inline=True,
    )
    model_upload = mo.ui.file(filetypes=[".bpmn"], kind="area", label="Drop a .bpmn file here, or click to choose one")
    model_noise = mo.ui.slider(start=0.0, stop=1.0, step=0.05, value=0.2, label="Noise threshold", show_value=True)
    return model_noise, model_source, model_upload


@app.cell(hide_code=True)
def _(ck, model_source, model_upload):
    uploaded_model = None
    upload_problem = None
    if model_source.value == "Upload a .bpmn file" and model_upload.value:
        try:
            uploaded_model = ck.read_bpmn(model_upload.contents())
        except Exception as _error:
            upload_problem = f"The file **{model_upload.name()}** could not be read as a BPMN model ({_error})."
    return upload_problem, uploaded_model


@app.cell(hide_code=True)
def _(activity_list, ck, mo, model_source, uploaded_model):
    # the activities kept: the most frequent ones for a discovered model, the model's own for an uploaded one
    _default = activity_list[:8]
    if model_source.value == "Upload a .bpmn file" and uploaded_model is not None:
        _default = [a for a in activity_list if a in set(ck.model_activities(uploaded_model))]
    model_activities = mo.ui.multiselect(options=activity_list, value=_default, label="Activities kept in the log")
    return (model_activities,)


@app.cell(hide_code=True)
def _(ck, mo, model_activities, model_noise, model_source, model_upload, traces, upload_problem, uploaded_model):
    _discover = model_source.value == "Discover from the log"
    _controls = mo.vstack([model_source, model_noise if _discover else model_upload, model_activities])
    model_traces = ck.restrict(traces, model_activities.value)
    bpmn_model = None
    _shown = None
    if not model_activities.value:
        _shown = mo.md("_Choose at least one activity._")
    elif _discover:
        with mo.status.spinner(title="Discovering the BPMN model…"):
            bpmn_model = ck.discover_bpmn(model_traces, model_noise.value)
    elif upload_problem:
        _shown = mo.callout(mo.md(upload_problem), kind="danger")
    elif uploaded_model is None:
        _shown = mo.md("_Upload a `.bpmn` file to check the log against it._")
    else:
        bpmn_model = uploaded_model
    if bpmn_model is not None:
        _title = "Discovered model" if _discover else f"Uploaded model: {model_upload.name()}"
        _shown = ck.scrollable(mo, ck.bpmn_figure(bpmn_model, _title))
    mo.vstack([_controls, _shown])
    return bpmn_model, model_traces


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Alignments

    Every case of the log (with only the activities kept) is aligned with the model: the closest run of the model, step by step.
    A **log only** move is an event the model does not allow there, a **model only** move a step the model needs that the case
    does not have. **Fitness** is 1 for a case the model can replay, lower the more moves it needs. Cases with the same activities
    (a **variant**) share an alignment; the most frequent variants are aligned first. The table has one row per variant: filter
    the fitness to find the variants that do not fit.
    """)
    return


@app.cell(hide_code=True)
def _(mo):
    align_variants = mo.ui.slider(start=10, stop=500, step=10, value=200, label="Variants aligned (the most frequent)", show_value=True)
    align_variants
    return (align_variants,)


@app.cell(hide_code=True)
def _(align_variants, bpmn_model, ck, mo, model_traces):
    mo.stop(bpmn_model is None)
    with mo.status.spinner(title="Aligning the log with the model…"):
        alignment = ck.align(model_traces, bpmn_model, max_variants=align_variants.value)
    mo.md(ck.alignment_words(alignment))
    return (alignment,)


@app.cell(hide_code=True)
def _(alignment, du):
    du.table(alignment["variants"].drop(columns=["alignment", "cost"]), page_size=10, label="Aligned variants")
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Inspect an Alignment

    The steps of the alignment of one variant: what the log did, what the model did, and the kind of move. Variants that do not fit
    come first.
    """)
    return


@app.cell(hide_code=True)
def _(alignment, ck, mo):
    _options = ck.variant_options(alignment)
    inspected_variant = mo.ui.dropdown(options=_options, value=next(iter(_options), None), label="Select variant", searchable=True)
    return (inspected_variant,)


@app.cell(hide_code=True)
def _(alignment, ck, du, inspected_variant, mo):
    mo.stop(inspected_variant.value is None, mo.md("_No variant was aligned._"))
    _row = alignment["variants"].set_index("rank").loc[inspected_variant.value]
    mo.vstack([
        inspected_variant,
        mo.md(f"**Trace:** {_row['trace']}"),
        du.table(ck.alignment_table(_row["alignment"]), page_size=20),
    ])
    return


if __name__ == "__main__":
    app.run()
