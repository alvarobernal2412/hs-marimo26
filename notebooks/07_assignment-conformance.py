# /// script
# requires-python = ">=3.13"
# dependencies = [
#     "marimo>=0.25.2",
#     "pmprov[duckdb,parquet,graph]>=0.10.0",
#     "marimo-pmprov[pdf]>=0.17.0",
#     "pandas>=3.1.0",
#     "pyarrow>=15",
#     "numpy",
#     "altair>=5.5",
#     "vegafusion>=2.0",
#     "pytz",
#     "plotly>=7.1.0",
#     "kaleido>=1.0.0",
#     "pm4py",
#     "anywidget",
# ]
#
# [tool.marimo.opengraph]
# title = "07 Assignment - Conformance Checking"
# ///

import marimo

__generated_with = "0.25.2"
app = marimo.App(width="full", app_title="07 Assignment - Conformance Checking")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Conformance Checking

    This notebook shows the patterns for conformance checking on an event log: the event tables, and one **Declare constraint** with
    the cases that violate it.

    Your work is saved automatically: what you choose, what you do in the tables, and your annotations. You can close this page and continue later. If marimo shows a message that something failed, or the page stops
    responding, reload the page: your work comes back as you left it.
    """)
    return


@app.cell(hide_code=True)
def _():
    import marimo as mo
    import os as _os
    import shutil as _shutil
    import sys as _sys
    import tempfile as _tempfile
    import urllib.request as _request
    import warnings as _warnings
    from pathlib import Path

    def _folder_of_this_notebook():
        try:
            folder = Path(str(mo.notebook_location()))
            if folder.is_dir():
                return folder
        except Exception:
            pass
        return Path.cwd()

    HERE = _folder_of_this_notebook()

    # The provenance panel's library (marimo-pmprov, the module `provenance_widget`): the copy that comes with the notebooks
    # (vendor/) is found before the installed one, so a start that brings the notebooks up to date brings it up to date too.
    _vendor = HERE / "vendor"
    if _vendor.is_dir() and str(_vendor) not in _sys.path:
        _sys.path.insert(0, str(_vendor))
    from tracker import init_marimo
    from provenance_widget.pmprov_adapter import PmprovAdapter
    from provenance_widget.widget import ProvenancePanel
    from provenance_widget.display import show_table
    from provenance_widget.portable import relocate_artifacts
    from provenance_widget.sync import Sync
    RAW_URL = "https://raw.githubusercontent.com/alvarobernal2412/bpm/main/"

    def project_file(relative, refresh=False):
        """A file of this project: next to the notebook in a local checkout, otherwise downloaded from the repository (molab
        delivers only the notebook file). The log is downloaded once, the small files each time, so they are current."""
        local = HERE / relative
        if local.exists():
            return local
        cached = Path(_tempfile.gettempdir()) / "bpm-project-files" / relative
        if refresh or not cached.exists():
            cached.parent.mkdir(parents=True, exist_ok=True)
            part = cached.with_name(cached.name + ".part")
            with _request.urlopen(RAW_URL + relative, timeout=600) as response, open(part, "wb") as out:
                _shutil.copyfileobj(response, out)
            part.replace(cached)
        return cached

    _kit_file = project_file("bpm_kit.py", refresh=True)
    if str(_kit_file.parent) not in _sys.path:
        _sys.path.insert(0, str(_kit_file.parent))
    import bpm_kit as kit

    kit.use_project_files(project_file)

    # the helper modules of the analysis (the `lib/` folder of the repository), found next to the notebook or downloaded
    _lib = [project_file(f"lib/{name}.py", refresh=True) for name in (
        "temporal_characteristics_util", "data_quality_util", "display_util", "initial_analysis_kit", "performance_kit", "performance_record",
        "conformance_kit")]
    if str(_lib[0].parent) not in _sys.path:
        _sys.path.insert(0, str(_lib[0].parent))
    import altair as alt
    import conformance_kit as ck
    import display_util as du
    import initial_analysis_kit as ak
    import performance_kit as pk
    import performance_record as pr

    # large tables are charted (marimo's Visualize) by vegafusion instead of being capped at 5,000 rows
    alt.data_transformers.enable("vegafusion")

    # The course server that keeps each student's work. Set PMPROV_SYNC_URL to another address, or to an empty value to work
    # without a server (the work then stays in ./provenance next to the notebook).
    SYNC_URL = ak.course_server(_os.environ.get("PMPROV_SYNC_URL", "https://provenance.alvispace.com"))
    # (a student who said no to sharing has no server here, however the notebook was started: see ak.course_server)

    # pmprov warns that its cell rewriting is not active; the steps are recorded explicitly with record() below
    _warnings.filterwarnings("ignore", message=r"init_marimo\(\) was called but patch_marimo_ast_compile")
    return (
        HERE,
        Path,
        PmprovAdapter,
        ProvenancePanel,
        SYNC_URL,
        Sync,
        ak,
        ck,
        du,
        init_marimo,
        kit,
        mo,
        pk,
        pr,
        project_file,
        relocate_artifacts,
        show_table,
    )


@app.cell(hide_code=True)
def _(HERE, ak, mo):
    # The version of the notebooks and the button that stops the app, on every page, before anything else (also before a key is entered)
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
def _(SYNC_URL, kit, mo):
    key_box = mo.ui.anywidget(kit.KeyBox()) if SYNC_URL else None
    mo.vstack([mo.md("### Your key"), key_box]) if key_box is not None else mo.md("")
    return (key_box,)


@app.cell(hide_code=True)
def _(HERE, Path, SYNC_URL, Sync, ak, key_box, kit, mo):
    # With a server, nothing starts until there is a key; then the student's earlier work is brought back before anything opens
    # the provenance database.
    sync = None
    if SYNC_URL:
        _key = (key_box.value.get("key") or "").strip()
        mo.stop(not _key, mo.callout(mo.md("Enter your key above to start."), kind="info"))
        PROVENANCE_DIR = ak.session_folder(_key, ak.CONFORMANCE_NOTEBOOK)
        sync = Sync(ak.sync_url(SYNC_URL, ak.CONFORMANCE_NOTEBOOK), _key, PROVENANCE_DIR)
        sync.restore()
        mo.stop(sync.status.state == "unauthorized", mo.callout(mo.md(sync.status.message), kind="danger"))
    else:
        PROVENANCE_DIR = Path(kit.os.environ.get("PMPROV_DIR") or HERE / "provenance")
    (PROVENANCE_DIR / "artifacts").mkdir(parents=True, exist_ok=True)
    # which notebook this is, and a hash of its file: saved with the work, so the course server knows what version made it
    _info_file = ak.write_notebook_info(PROVENANCE_DIR, ak.CONFORMANCE_NOTEBOOK, globals().get("__file__"))  # kept, so it is not shown
    return PROVENANCE_DIR, sync


@app.cell(hide_code=True)
def _(PROVENANCE_DIR, ak, init_marimo, kit, relocate_artifacts):
    # a history that was downloaded from another machine points at that machine's folders
    relocate_artifacts(PROVENANCE_DIR / "provenance.db", PROVENANCE_DIR / "artifacts")
    rt = init_marimo(
        history_name=ak.CONFORMANCE_HISTORY_NAME,
        branch_name="main",
        db_path=str(PROVENANCE_DIR / "provenance.db"),
        artifact_dir=str(PROVENANCE_DIR / "artifacts"),
        fresh=False,  # continue the stored history of this name after a restart
    )
    return (rt,)


@app.cell(hide_code=True)
def _(PmprovAdapter, ProvenancePanel, rt):
    adapter = PmprovAdapter(rt)
    # the student can annotate, edit and export; there is no other mode in this notebook
    panel = ProvenancePanel(
        source=adapter,
        mode="analyst",
        tabs=["curated"],
        # marimo's Visualize on every table, and the charts built there recorded and brought back on their own tables. The panel
        # finds a table's cell by the artifact_name written in it, so every table is shown by a cell of its own (see the README).
        capture_charts=True,
        empty_hint=(
            "No annotations yet. Press Anchor, click the table (or a cell of it) or the chart (or a part of it) the annotation is about, write it with tags "
            "(for example intent or finding) and press Add."
        ),
    )
    return adapter, panel


@app.cell(hide_code=True)
def _(mo, panel):
    # mo.sidebar(...) has to be the last bare expression of its cell to render
    mo.sidebar(panel.sidebar())
    return


@app.cell(hide_code=True)
def _(mo, rt, sync):
    # saving starts once the history is open, and goes on a few seconds after every change
    if sync is not None:
        sync.settle = lambda: rt.storage._executor.submit(lambda: None).result()
        sync.start()
    save_tick = mo.ui.refresh(default_interval="5s", label="")
    return (save_tick,)


@app.cell(hide_code=True)
def _(mo, save_tick, sync):
    save_tick  # runs again every few seconds
    _parts = []
    if sync is not None:
        _kind = {"saved": "success", "idle": "neutral", "pending": "info", "conflict": "danger"}.get(sync.status.state, "warn")
        _parts.append(mo.callout(mo.md(sync.status.message), kind=_kind))
    mo.vstack(_parts + [save_tick.style(display="none")])  # the timer has to be on the page to tick, but it is not a control
    return


@app.cell(hide_code=True)
def _(adapter, panel, pr, rt):
    # Every step of the analysis goes through record(...): it runs the step and stores it when it is not the latest one of its name
    # already, so that an annotation can be attached to the table or chart the step produced. A cell that runs again adds nothing.
    # `tables` records what the student does in a table (filter, sort, search).
    record, state_of = pr.change_recorder(rt, adapter)
    tables = pr.Tables(adapter, record, state_of, panel.refresh)
    return record, state_of, tables


@app.cell(hide_code=True)
def _(mo, tables):
    # Two for every table: the state its page reports to, and the button that shows all its rows again. They are made here, once, so
    # that a table that is drawn again keeps them. (The cell that draws a table never reads its state, see `pr.Tables`.)
    get_global, set_global = mo.state("")
    get_local, set_local = mo.state("")
    get_inspection, set_inspection = mo.state("")
    get_case_log, set_case_log = mo.state("")
    get_raw, set_raw = mo.state("")
    get_violating, set_violating = mo.state("")
    get_violation, set_violation = mo.state("")
    clear_global = tables.clear_button(mo, "global_attributes")
    clear_local = tables.clear_button(mo, "local_attributes")
    clear_inspection = tables.clear_button(mo, "case_inspection")
    clear_case_log = tables.clear_button(mo, "case_log")
    clear_raw = tables.clear_button(mo, "raw_events")
    clear_violating = tables.clear_button(mo, "violating_cases")
    clear_violation = tables.clear_button(mo, "violation_inspection")
    return (
        clear_case_log,
        clear_global,
        clear_inspection,
        clear_local,
        clear_raw,
        clear_violating,
        clear_violation,
        get_case_log,
        get_global,
        get_inspection,
        get_local,
        get_raw,
        get_violating,
        get_violation,
        set_case_log,
        set_global,
        set_inspection,
        set_local,
        set_raw,
        set_violating,
        set_violation,
    )


@app.cell(hide_code=True)
def _(HERE, ak, mo, project_file, record):
    # The log is not public and not part of the package: the launcher downloads it with the course code. Without it, say so.
    mo.stop(ak.log_is_missing(HERE), mo.callout(mo.md(ak.MISSING_LOG), kind="warn"))
    # Load the event log; the step records the name of the file, not a folder of somebody's computer
    def load_event_log(name):
        return ak.load_event_log(project_file(name))

    full_log = record(["full_log"], load_event_log, ak.DHANA)
    CASE, ACTIVITY, TIME = ak.CASE_ID, ak.ACTIVITY, ak.TIMESTAMP
    mo.md(
        f"Event log: **{full_log[CASE].nunique():,}** cases, **{len(full_log):,}** events, from "
        f"{full_log[TIME].min():%d %b %Y} to {full_log[TIME].max():%d %b %Y}."
    )
    return ACTIVITY, CASE, TIME, full_log


@app.cell(hide_code=True)
def _(ACTIVITY, CASE, TIME, ak, full_log, mo, pk, state_of):
    # The attributes that only some events fill, folded into one column as in the initial analysis. It follows from the log, so it is
    # not a step of its own: every table below is drawn from the step that loaded the log (`log_state`).
    with mo.status.spinner(title="Preparing the event tables…"):
        event_log = ak.fold_local_data(full_log)
    attribute_classes = ak.classify_attributes(event_log, CASE, ACTIVITY, TIME)
    event_views = ak.event_views(event_log, attribute_classes)
    # the case log of the initial analysis, and how each case ended
    case_log = ak.build_case_log(event_log, CASE, ACTIVITY, TIME, attribute_classes["case_features"])
    case_log["application_outcome"] = pk.application_outcome(event_log, CASE, TIME, ACTIVITY)
    case_log = case_log.reset_index()
    log_state = state_of("full_log")
    return attribute_classes, case_log, event_log, event_views, log_state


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
def _(adapter, full_log, mo, pr):
    _ = full_log  # appears with the log
    # The strip; what a tab shows is drawn by a cell of its own below (one table per cell).
    _names = ("Global Attributes", "Local Attributes", "Case Inspection", "Case Log", "Raw Events")
    _saved = pr.settings_of(adapter, "events_tab").get("tab")
    events_tab = mo.ui.tabs({_name: "" for _name in _names}, value=_saved if _saved in _names else _names[0])
    events_tab
    return (events_tab,)


@app.cell(hide_code=True)
def _(events_tab, pr, record):
    events_shown = record(["events_shown"], pr.choice, tab=events_tab.value, name="events_tab")["tab"]
    return (events_shown,)


@app.cell(hide_code=True)
def _(ak, clear_global, du, event_views, events_shown, log_state, mo, set_global, show_table, state_of, tables):
    clear_global  # "Clear" draws the table again
    _shown = global_drawn = None
    if events_shown == "Global Attributes":
        _rows = tables.draw("global_attributes", event_views["global"], of=log_state)
        global_drawn = state_of("global_attributes")
        _shown = mo.vstack([
            *tables.told(mo, "global_attributes", clear_global),
            show_table(
                ak.follow_table(du.table(_rows, page_size=15), tables.follow("global_attributes", set_global)),
                artifact_id=global_drawn, artifact_name="global_attributes",
            ),
        ])
    _shown
    return (global_drawn,)


@app.cell(hide_code=True)
def _(get_global, global_drawn, tables):
    get_global()
    tables.now("global_attributes", global_drawn)
    return


@app.cell(hide_code=True)
def _(adapter, attribute_classes, mo, pr):
    _saved = pr.settings_of(adapter, "local_attributes")  # the step of the table has the choices too
    _activities = attribute_classes["activity_list"]
    _recorded = _saved.get("activities", _activities[:1])
    _chosen = [activity for activity in _recorded if activity in _activities]
    if _recorded and not _chosen:  # nothing of it is offered any more (none chosen is a choice too)
        _chosen = _activities[:1]
    activity_multiselect = mo.ui.multiselect(options=_activities, value=_chosen, label="Select activities to see local attributes")
    hide_case_features_checkbox = mo.ui.checkbox(
        label="Hide attributes that are also case-level attributes", value=bool(_saved.get("hide_case_attributes", False)),
    )
    return activity_multiselect, hide_case_features_checkbox


@app.cell(hide_code=True)
def _(
    activity_multiselect,
    ak,
    attribute_classes,
    clear_local,
    du,
    event_log,
    events_shown,
    hide_case_features_checkbox,
    log_state,
    mo,
    set_local,
    show_table,
    state_of,
    tables,
):
    clear_local  # "Clear" draws the table again
    _shown = local_drawn = None
    if events_shown == "Local Attributes":
        _activities, _hide = list(activity_multiselect.value), bool(hide_case_features_checkbox.value)
        _rows = tables.draw(
            "local_attributes", ak.local_attribute_view(event_log, _activities, attribute_classes, _hide),
            of=log_state, activities=_activities, hide_case_attributes=_hide,
        )
        local_drawn = state_of("local_attributes")
        _shown = mo.vstack([
            activity_multiselect, hide_case_features_checkbox,
            *tables.told(mo, "local_attributes", clear_local),
            show_table(
                ak.follow_table(du.table(_rows, page_size=15), tables.follow("local_attributes", set_local)),
                artifact_id=local_drawn, artifact_name="local_attributes",
            ) if _activities else mo.md("_No activities selected._"),
        ])
    _shown
    return (local_drawn,)


@app.cell(hide_code=True)
def _(get_local, local_drawn, tables):
    get_local()
    tables.now("local_attributes", local_drawn)
    return


@app.cell(hide_code=True)
def _(ak, clear_inspection, du, event_views, events_shown, log_state, mo, set_inspection, show_table, state_of, tables):
    clear_inspection  # "Clear" draws the table again
    _shown = inspection_drawn = None
    if events_shown == "Case Inspection":
        _rows = tables.draw("case_inspection", event_views["inspection"], of=log_state)
        inspection_drawn = state_of("case_inspection")
        _shown = mo.vstack([
            *tables.told(mo, "case_inspection", clear_inspection),
            show_table(
                ak.follow_table(du.table(_rows, page_size=15), tables.follow("case_inspection", set_inspection)),
                artifact_id=inspection_drawn, artifact_name="case_inspection",
            ),
        ])
    _shown
    return (inspection_drawn,)


@app.cell(hide_code=True)
def _(get_inspection, inspection_drawn, tables):
    get_inspection()
    tables.now("case_inspection", inspection_drawn)
    return


@app.cell(hide_code=True)
def _(ak, case_log, clear_case_log, du, events_shown, log_state, mo, set_case_log, show_table, state_of, tables):
    clear_case_log  # "Clear" draws the table again
    _shown = case_log_drawn = None
    if events_shown == "Case Log":
        _rows = tables.draw("case_log", case_log, of=log_state)
        case_log_drawn = state_of("case_log")
        _shown = mo.vstack([
            *tables.told(mo, "case_log", clear_case_log),
            show_table(
                ak.follow_table(du.table(_rows, page_size=15), tables.follow("case_log", set_case_log)),
                artifact_id=case_log_drawn, artifact_name="case_log",
            ),
        ])
    _shown
    return (case_log_drawn,)


@app.cell(hide_code=True)
def _(case_log_drawn, get_case_log, tables):
    get_case_log()
    tables.now("case_log", case_log_drawn)
    return


@app.cell(hide_code=True)
def _(ak, clear_raw, du, event_log, events_shown, log_state, mo, set_raw, show_table, state_of, tables):
    clear_raw  # "Clear" draws the table again
    _shown = raw_drawn = None
    if events_shown == "Raw Events":
        _rows = tables.draw("raw_events", event_log, of=log_state)
        raw_drawn = state_of("raw_events")
        _shown = mo.vstack([
            *tables.told(mo, "raw_events", clear_raw),
            show_table(
                ak.follow_table(du.table(_rows, page_size=15, max_columns=None), tables.follow("raw_events", set_raw)),
                artifact_id=raw_drawn, artifact_name="raw_events",
            ),
        ])
    _shown
    return (raw_drawn,)


@app.cell(hide_code=True)
def _(get_raw, raw_drawn, tables):
    get_raw()
    tables.now("raw_events", raw_drawn)
    return


@app.cell(hide_code=True)
def _(ACTIVITY, full_log):
    # the activities of the log, the most frequent first
    activity_list = [str(a) for a in full_log[ACTIVITY].value_counts().index]
    return (activity_list,)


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
def _(activity_list, adapter, ck, mo, pr):
    _saved = pr.settings_of(adapter, "violating_cases")  # the step of the table has the choices

    def _pick(saved, default):
        return saved if saved in activity_list else default

    declare_first = mo.ui.dropdown(
        options=activity_list, value=_pick(_saved.get("activity"), activity_list[0]), label="Activity A", searchable=True,
        allow_select_none=False,
    )
    _templates = list(ck.DECLARE_TEMPLATES)
    declare_template = mo.ui.dropdown(
        options=_templates, value=_saved.get("template") if _saved.get("template") in _templates else "response",
        label="Declare constraint", allow_select_none=False,
    )
    declare_second = mo.ui.dropdown(
        options=activity_list, value=_pick(_saved.get("target"), activity_list[min(1, len(activity_list) - 1)]), label="Activity B",
        searchable=True, allow_select_none=False,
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
def _(
    ak,
    clear_violating,
    declare_first,
    declare_second,
    declare_template,
    du,
    log_state,
    mo,
    set_violating,
    show_table,
    state_of,
    tables,
    violating_cases,
):
    clear_violating  # "Clear" draws the table again
    # drawn also without a row: its step has the constraint that was checked
    _rows = tables.draw(
        "violating_cases", violating_cases, of=log_state, template=declare_template.value, activity=declare_first.value,
        target=declare_second.value,
    )
    violating_drawn = state_of("violating_cases")
    mo.vstack([
        *tables.told(mo, "violating_cases", clear_violating),
        show_table(
            ak.follow_table(du.table(_rows, page_size=10, label="Cases that violate the constraint"), tables.follow("violating_cases", set_violating)),
            artifact_id=violating_drawn, artifact_name="violating_cases",
        ),
    ])
    return (violating_drawn,)


@app.cell(hide_code=True)
def _(get_violating, tables, violating_drawn):
    get_violating()
    tables.now("violating_cases", violating_drawn)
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
def _(
    CASE,
    ak,
    clear_violation,
    declare_first,
    declare_second,
    declare_template,
    du,
    event_views,
    log_state,
    mo,
    set_violation,
    show_table,
    state_of,
    tables,
    violating_cases,
):
    clear_violation  # "Clear" draws the table again
    _inspection = event_views["inspection"]
    _events = _inspection[_inspection[CASE].astype(str).isin(set(violating_cases[CASE].astype(str)))]
    # drawn also without a row: its step has the constraint that was checked
    _rows = tables.draw(
        "violation_inspection", _events, of=log_state,
        constraint=f"{declare_template.value}({declare_first.value}, {declare_second.value})",
    )
    violation_drawn = state_of("violation_inspection")
    mo.vstack([
        *tables.told(mo, "violation_inspection", clear_violation),
        show_table(
            ak.follow_table(du.table(_rows, page_size=15, label="Events of the violating cases"), tables.follow("violation_inspection", set_violation)),
            artifact_id=violation_drawn, artifact_name="violation_inspection",
        ),
    ])
    return (violation_drawn,)


@app.cell(hide_code=True)
def _(get_violation, tables, violation_drawn):
    get_violation()
    tables.now("violation_inspection", violation_drawn)
    return


if __name__ == "__main__":
    app.run()
