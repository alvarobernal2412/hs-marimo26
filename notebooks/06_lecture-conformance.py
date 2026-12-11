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

    This notebook shows the patterns for conformance checking on the Sepsis cases: the event tables, one **Declare constraint** and
    the cases that violate it, and a **BPMN model** (a file of your own, or discovered from the log) that the log is aligned with.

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

    return HERE, ak, ck, du, mo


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
def _(HERE, ak, ck, mo):
    # The Sepsis log (in the notebooks folder, public), with the attributes that only some events fill folded into one column, as in
    # the initial analysis
    with mo.status.spinner(title="Loading the event log…"):
        event_log = ak.fold_local_data(ck.load_log(HERE / "data/SepsisCases2020EventLog.xes"))
    CASE, ACTIVITY, TIME = ak.CASE_ID, ak.ACTIVITY, ak.TIMESTAMP
    mo.md(
        f"Sepsis cases: **{event_log[CASE].nunique():,}** cases, **{len(event_log):,}** events, from "
        f"{event_log[TIME].min():%d %b %Y} to {event_log[TIME].max():%d %b %Y}."
    )
    return ACTIVITY, CASE, TIME, event_log


@app.cell(hide_code=True)
def _(ACTIVITY, CASE, TIME, ck, event_log):
    # The activities of every case, in order: what the constraints and the models are checked on
    traces = ck.case_traces(event_log, CASE, ACTIVITY, TIME)
    # the activities, the most frequent first
    activity_list = [str(a) for a in event_log[ACTIVITY].value_counts().index]
    return activity_list, traces


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Event Tables

    The following tables extract different views from the event log, as in the initial analysis. A _global_ attribute is available in
    each event. A _local_ attribute is available typically in one, sometimes in more than one activity schema. The _Case Inspection_
    view is optimized for inspecting one or more cases (filter the case column of the table) with event-specific data being folded into
    a single column. In the _Case Log_ view each row is a case of the log and only attributes that do never change in a case are shown.
    The _Raw Events_ view shows the raw, full event log for completeness only.
    """)
    return


@app.cell(hide_code=True)
def _(ACTIVITY, CASE, TIME, ak, event_log, mo):
    attribute_classes = ak.classify_attributes(event_log, CASE, ACTIVITY, TIME)
    event_views = ak.event_views(event_log, attribute_classes)
    case_log = ak.build_case_log(event_log, CASE, ACTIVITY, TIME, attribute_classes["case_features"]).reset_index()
    # The strip; each view is drawn by a cell of its own below (one table per cell).
    events_tab = mo.ui.tabs({_name: "" for _name in (
        "Global Attributes", "Local Attributes", "Case Inspection", "Case Log", "Raw Events")})
    events_tab
    return attribute_classes, case_log, event_views, events_tab


@app.cell(hide_code=True)
def _(du, event_views, events_tab):
    du.table(event_views["global"], page_size=15) if events_tab.value == "Global Attributes" else None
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
def _(du, event_views, events_tab):
    du.table(event_views["inspection"], page_size=15) if events_tab.value == "Case Inspection" else None
    return


@app.cell(hide_code=True)
def _(case_log, du, events_tab):
    du.table(case_log, page_size=15) if events_tab.value == "Case Log" else None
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

    All events of the cases that violate the constraint, as in the _Case Inspection_ view above (event-specific data folded into a
    single column). Filter the case column of the table to inspect one or more of them.
    """)
    return


@app.cell(hide_code=True)
def _(CASE, du, event_views, mo, violating_cases):
    _inspection = event_views["inspection"]
    _events = _inspection[_inspection[CASE].astype(str).isin(set(violating_cases[CASE].astype(str)))]
    du.table(_events, page_size=15, label="Events of the violating cases") if len(_events) else mo.md("_No case violates the constraint._")
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## BPMN Model

    How well the log fits a BPMN model. The model is **uploaded** from a `.bpmn` file of your own or **discovered** from the log with
    the inductive miner (a higher noise threshold leaves out rarer behaviour, for a simpler model). Only the activities chosen here are
    kept in the log before it is checked against the model (and the discovered model has only those). A red arrow goes back: a loop.
    """)
    return


@app.cell(hide_code=True)
def _(mo):
    model_source = mo.ui.radio(
        options=["Upload a .bpmn file", "Discover from the log"], value="Upload a .bpmn file", label="Model", inline=True,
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
        _shown = mo.md("_Upload a `.bpmn` file to check the log against it, or discover a model from the log._")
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
