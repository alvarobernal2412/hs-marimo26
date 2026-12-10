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

    This notebook shows the patterns for conformance checking on an event log. Narrow the log first (a time frame and the case log);
    everything below is checked on what you keep: the event tables, one **Declare constraint** and the cases that violate it, a
    **Declare model** discovered from the log, and a **BPMN model** (discovered from the log or a file of your own) that the log is
    aligned with.

    Your work is saved automatically: the filters, what you do in the tables and the charts, the model file you upload, and your
    annotations. You can close this page and continue later. If marimo shows a message that something failed, or the page stops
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
    from provenance_widget.figure_view import FigureViews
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
        FigureViews,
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
def _(FigureViews, mo):
    # shows nothing: tells the notebook the legend and the zoom of the charts (provenance_widget.figure_view)
    figure_views = mo.ui.anywidget(FigureViews())
    figure_views
    return (figure_views,)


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
    # `tables` and `charts` record what the student does in a table (filter, sort, search) and in a chart (legend, zoom).
    record, state_of = pr.change_recorder(rt, adapter)
    tables = pr.Tables(adapter, record, state_of, panel.refresh)
    charts = pr.Charts(adapter, record, state_of, panel.refresh)
    return charts, record, state_of, tables


@app.cell(hide_code=True)
def _(mo, tables):
    # Two for every table: the state its page reports to, and the button that shows all its rows again. They are made here, once, so
    # that a table that is drawn again keeps them. (The cell that draws a table never reads its state, see `pr.Tables`.)
    get_case_table, set_case_table = mo.state("")
    get_case_filter, set_case_filter = mo.state("")  # only what keeps cases out: sorting the case log draws nothing again
    get_global, set_global = mo.state("")
    get_local, set_local = mo.state("")
    get_inspection, set_inspection = mo.state("")
    get_raw, set_raw = mo.state("")
    get_violating, set_violating = mo.state("")
    get_violation, set_violation = mo.state("")
    get_declare_model, set_declare_model = mo.state("")
    get_aligned, set_aligned = mo.state("")
    get_steps, set_steps = mo.state("")
    clear_case_table = tables.clear_button(mo, "case_table")
    clear_global = tables.clear_button(mo, "global_attributes")
    clear_local = tables.clear_button(mo, "local_attributes")
    clear_inspection = tables.clear_button(mo, "case_inspection")
    clear_raw = tables.clear_button(mo, "raw_events")
    clear_violating = tables.clear_button(mo, "violating_cases")
    clear_violation = tables.clear_button(mo, "violation_inspection")
    clear_declare_model = tables.clear_button(mo, "declare_model")
    clear_aligned = tables.clear_button(mo, "aligned_variants")
    clear_steps = tables.clear_button(mo, "alignment_steps")
    return (
        clear_aligned,
        clear_case_table,
        clear_declare_model,
        clear_global,
        clear_inspection,
        clear_local,
        clear_raw,
        clear_steps,
        clear_violating,
        clear_violation,
        get_aligned,
        get_case_filter,
        get_case_table,
        get_declare_model,
        get_global,
        get_inspection,
        get_local,
        get_raw,
        get_steps,
        get_violating,
        get_violation,
        set_aligned,
        set_case_filter,
        set_case_table,
        set_declare_model,
        set_global,
        set_inspection,
        set_local,
        set_raw,
        set_steps,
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
def _(ACTIVITY, CASE, TIME, ak, full_log, pk):
    # Of the whole log, so that a new filter does not make the controls built from them again (and lose what was chosen)
    attribute_classes = ak.classify_attributes(full_log, CASE, ACTIVITY, TIME)
    # The case log of the initial analysis, and how each application ended. What is kept of it is a step; this is not.
    case_log = ak.build_case_log(full_log, CASE, ACTIVITY, TIME, attribute_classes["case_features"])
    case_log["application_outcome"] = pk.application_outcome(full_log, CASE, TIME, ACTIVITY)
    case_log = case_log.reset_index()

    def activity_column(with_lifecycle):
        """The activity, or the activity with its lifecycle transition ("A_Submitted_complete") to focus on one part of it."""
        return ak.ACTIVITY_EXTENDED if with_lifecycle else ACTIVITY

    return activity_column, attribute_classes, case_log


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Filter the Log

    Everything below is drawn from the log as filtered here. **Time frame**: only the cases that start and end inside it are kept
    (as in the initial analysis), so no case is cut in half at the edges. **Case log**: one row per case of that time frame. Filter it
    with the menu of a column, or with the search: the rest of the notebook keeps only the cases the table keeps, as soon as the
    filter changes.
    """)
    return


@app.cell(hide_code=True)
def _(CASE, TIME, adapter, ak, full_log, mo, pr):
    time_frame = ak.time_frame(full_log, CASE, TIME)
    window_origin = ak.window_origin(time_frame)
    # as it was left: the window of the cases kept last
    _saved = pr.settings_of(adapter, "keep_cases").get("window") or {}
    case_window_slider = mo.ui.range_slider(
        start=0, stop=time_frame["stop"], step=1,
        value=ak.time_frame_window([_saved.get("from"), _saved.get("to")], time_frame["stop"]) or [0, time_frame["stop"]],
        label=f"Time frame in {'days' if time_frame['unit'] == 'D' else 'hours'} after {time_frame['start']:%d %b %Y}",
        full_width=True, debounce=True,
    )
    case_window_slider
    return case_window_slider, time_frame, window_origin


@app.cell(hide_code=True)
def _(ak, case_window_slider, time_frame):
    case_window = ak.time_frame_window(case_window_slider.value, time_frame["stop"])  # None: the whole log
    return (case_window,)


@app.cell(hide_code=True)
def _(ak, case_log, case_window, clear_case_table, du, mo, pr, set_case_filter, set_case_table, show_table, state_of, tables, window_origin):
    # The cases of the time frame. It is drawn with the filter that is in force, which the student clears above it.
    clear_case_table  # "Clear" draws the table again
    _cases = pr.keep_cases(case_log, pr.window_and_filter(case_window, window_origin, {}))
    _rows = tables.draw("case_table", _cases, window=[*(case_window or [])])
    case_table_drawn = state_of("case_table")
    mo.vstack([
        *tables.told(mo, "case_table", clear_case_table, "Filter in force"),
        show_table(
            ak.follow_table(du.table(_rows, page_size=5, label="Case log"), tables.follow("case_table", set_case_table, set_case_filter)),
            artifact_id=case_table_drawn, artifact_name="case_table",
        ),
    ])
    return (case_table_drawn,)


@app.cell(hide_code=True)
def _(case_table_drawn, get_case_table, tables):
    get_case_table()  # runs when the student filters, sorts or searches the table; shows nothing
    tables.now("case_table", case_table_drawn)
    return


@app.cell(hide_code=True)
def _(CASE, TIME, case_log, case_window, clear_case_table, full_log, get_case_filter, mo, pk, pr, record, state_of, tables, window_origin):
    # The cases that are kept are a step, with the time frame and the filter as its argument. The events follow from them and are never
    # stored: they are the whole log again. `kept_state` is the step: everything drawn from `event_log` says it in its own step.
    get_case_filter(), clear_case_table  # runs again when the filter changes (not when the table is only sorted)
    _view = {**tables.view("case_table"), "sort": []}
    kept_case_log = record(
        ["kept_case_log"], pr.keep_cases, case_log, pr.window_and_filter(case_window, window_origin, _view), name="keep_cases",
    )
    kept_state = state_of("kept_case_log")
    _words = pr.table_words(_view)
    mo.stop(
        kept_case_log.empty,
        mo.callout(mo.md(
            "No case is kept. " + (
                'If "Filter in force" is written above the case log, press **Clear** next to it. Otherwise remove the filter or the '
                "search in the table. Or widen the time frame." if _words else "Widen the time frame."
            )
        ), kind="warn"),
    )
    event_log = pk.filter_log(full_log, CASE, TIME, cases=kept_case_log[CASE])
    mo.md(
        f"Kept **{len(kept_case_log):,}** of {len(case_log):,} cases (**{len(event_log):,}** events), from "
        f"{event_log[TIME].min():%d %b %Y} to {event_log[TIME].max():%d %b %Y}." + ("" if _words else " No filter applied.")
    )
    return event_log, kept_case_log, kept_state


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Event Tables

    The tables of the initial analysis, for the log as filtered above. **Global Attributes**: the attributes every activity fills.
    **Local Attributes**: the attributes common to the schemas of the chosen activities. **Case Inspection**: all events of one
    case; use the column menu of the table to freeze the columns you want to keep in view. **Raw Events**: every event of the
    cases kept.
    """)
    return


@app.cell(hide_code=True)
def _(adapter, full_log, mo, pr):
    _ = full_log  # appears with the log
    # The strip; what a tab shows is drawn by a cell of its own below (one table per cell).
    _names = ("Global Attributes", "Local Attributes", "Case Inspection", "Raw Events")
    _saved = pr.settings_of(adapter, "events_tab").get("tab")
    events_tab = mo.ui.tabs({_name: "" for _name in _names}, value=_saved if _saved in _names else _names[0])
    events_tab
    return (events_tab,)


@app.cell(hide_code=True)
def _(events_tab, pr, record):
    events_shown = record(["events_shown"], pr.choice, tab=events_tab.value, name="events_tab")["tab"]
    return (events_shown,)


@app.cell(hide_code=True)
def _(ak, attribute_classes, clear_global, du, event_log, events_shown, kept_state, mo, set_global, show_table, state_of, tables):
    clear_global  # "Clear" draws the table again
    _shown = global_drawn = None
    if events_shown == "Global Attributes":
        _columns = [
            column for column in attribute_classes["mandatory"] + attribute_classes["standard"]
            if column not in attribute_classes["case_features"]
        ]
        _rows = tables.draw("global_attributes", event_log[_columns], of=kept_state)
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
    kept_state,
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
            of=kept_state, activities=_activities, hide_case_attributes=_hide,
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
def _(CASE, adapter, kept_case_log, mo, pr):
    _cases = sorted(kept_case_log[CASE].astype(str))
    _saved = pr.settings_of(adapter, "case_inspection").get("case")
    inspected_case = mo.ui.dropdown(
        options=_cases, value=_saved if _saved in _cases else _cases[0], label="Select case", searchable=True, allow_select_none=False,
    )
    return (inspected_case,)


@app.cell(hide_code=True)
def _(
    ACTIVITY,
    CASE,
    TIME,
    ak,
    clear_inspection,
    du,
    event_log,
    events_shown,
    inspected_case,
    kept_state,
    mo,
    set_inspection,
    show_table,
    state_of,
    tables,
):
    clear_inspection  # "Clear" draws the table again
    _shown = inspection_drawn = None
    if events_shown == "Case Inspection":
        _events = event_log[event_log[CASE].astype(str) == inspected_case.value]
        _first = [CASE, ACTIVITY, TIME]
        _rows = tables.draw(
            "case_inspection", _events[_first + [c for c in _events.columns if c not in _first]], of=kept_state, case=inspected_case.value,
        )
        inspection_drawn = state_of("case_inspection")
        _shown = mo.vstack([
            inspected_case,
            *tables.told(mo, "case_inspection", clear_inspection),
            show_table(
                ak.follow_table(du.table(_rows, page_size=20, max_columns=None), tables.follow("case_inspection", set_inspection)),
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
def _(ak, clear_raw, du, event_log, events_shown, kept_state, mo, set_raw, show_table, state_of, tables):
    clear_raw  # "Clear" draws the table again
    _shown = raw_drawn = None
    if events_shown == "Raw Events":
        _rows = tables.draw("raw_events", event_log, of=kept_state)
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
def _(ACTIVITY, CASE, TIME, ck, event_log, full_log):
    # The activities of every case kept, in order: what the constraints and the models are checked on
    traces = ck.case_traces(event_log, CASE, ACTIVITY, TIME)
    # the activities of the whole log, the most frequent first: a new filter keeps the choices made below
    activity_list = [str(a) for a in full_log[ACTIVITY].value_counts().index]
    return activity_list, traces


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
    kept_state,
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
        "violating_cases", violating_cases, of=kept_state, template=declare_template.value, activity=declare_first.value,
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

    All events of one case that violates the constraint. Use the column menu of the table to freeze the columns you want to keep
    in view.
    """)
    return


@app.cell(hide_code=True)
def _(CASE, adapter, mo, pr, violating_cases):
    _cases = violating_cases[CASE].tolist()
    _saved = pr.settings_of(adapter, "violation_inspection").get("case")
    violating_case = mo.ui.dropdown(
        options=_cases, value=_saved if _saved in _cases else (_cases[0] if _cases else None), label="Select case", searchable=True,
    )
    return (violating_case,)


@app.cell(hide_code=True)
def _(
    ACTIVITY,
    CASE,
    TIME,
    ak,
    clear_violation,
    declare_first,
    declare_second,
    declare_template,
    du,
    event_log,
    kept_state,
    mo,
    set_violation,
    show_table,
    state_of,
    tables,
    violating_case,
):
    clear_violation  # "Clear" draws the table again
    violation_drawn = None
    mo.stop(violating_case.value is None, mo.md("_No case violates the constraint._"))
    _events = event_log[event_log[CASE].astype(str) == violating_case.value]
    _first = [CASE, ACTIVITY, TIME]
    _rows = tables.draw(
        "violation_inspection", _events[_first + [c for c in _events.columns if c not in _first]], of=kept_state,
        case=violating_case.value, constraint=f"{declare_template.value}({declare_first.value}, {declare_second.value})",
    )
    violation_drawn = state_of("violation_inspection")
    mo.vstack([
        violating_case,
        *tables.told(mo, "violation_inspection", clear_violation),
        show_table(
            ak.follow_table(du.table(_rows, page_size=20, max_columns=None), tables.follow("violation_inspection", set_violation)),
            artifact_id=violation_drawn, artifact_name="violation_inspection",
        ),
    ])
    return (violation_drawn,)


@app.cell(hide_code=True)
def _(get_violation, tables, violation_drawn):
    get_violation()
    tables.now("violation_inspection", violation_drawn)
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
def _(activity_list, adapter, ck, mo, pr):
    _saved = pr.settings_of(adapter, "declare_model")  # the step of the table has the choices
    _templates = [t for t in _saved.get("templates", list(ck.DECLARE_TEMPLATES)) if t in ck.DISCOVERY_TEMPLATES]
    _activities = [a for a in _saved.get("activities", activity_list[:10]) if a in activity_list]
    discovery_templates = mo.ui.multiselect(options=ck.DISCOVERY_TEMPLATES, value=_templates, label="Templates")
    discovery_activities = mo.ui.multiselect(options=activity_list, value=_activities, label="Activities")

    def _ratio(name):
        value = _saved.get(name)
        return value if isinstance(value, (int, float)) and 0.05 <= value <= 1.0 else 0.8

    discovery_support = mo.ui.slider(start=0.05, stop=1.0, step=0.05, value=_ratio("support"), label="Minimum support", show_value=True)
    discovery_confidence = mo.ui.slider(
        start=0.05, stop=1.0, step=0.05, value=_ratio("confidence"), label="Minimum confidence", show_value=True,
    )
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
    ak,
    ck,
    clear_declare_model,
    discovery_activities,
    discovery_confidence,
    discovery_support,
    discovery_templates,
    du,
    event_log,
    kept_state,
    mo,
    set_declare_model,
    show_table,
    state_of,
    tables,
):
    clear_declare_model  # "Clear" draws the table again
    _templates, _activities = list(discovery_templates.value), list(discovery_activities.value)
    with mo.status.spinner(title="Discovering the Declare model…"):
        _model = ck.discover_declare(
            event_log, CASE, ACTIVITY, TIME, templates=_templates, activities=_activities,
            min_support=discovery_support.value, min_confidence=discovery_confidence.value,
        )
    # drawn also without a row: its step has the choices
    _rows = tables.draw(
        "declare_model", _model, of=kept_state, templates=_templates, activities=_activities, support=discovery_support.value,
        confidence=discovery_confidence.value,
    )
    declare_model_drawn = state_of("declare_model")
    _found = (
        "_Choose at least one template and one activity._" if not _templates or not _activities
        else f"**{len(_model):,}** constraints found." if len(_model)
        else "_No constraint holds this often: lower the minimum support or confidence._"
    )
    mo.vstack([
        mo.md(_found),
        *tables.told(mo, "declare_model", clear_declare_model),
        show_table(
            ak.follow_table(du.table(_rows, page_size=15, label="Discovered Declare model"), tables.follow("declare_model", set_declare_model)),
            artifact_id=declare_model_drawn, artifact_name="declare_model",
        ),
    ])
    return (declare_model_drawn,)


@app.cell(hide_code=True)
def _(declare_model_drawn, get_declare_model, tables):
    get_declare_model()
    tables.now("declare_model", declare_model_drawn)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## BPMN Model

    How well the log fits a BPMN model. The model is **discovered** from the log with the inductive miner (a higher noise
    threshold leaves out rarer behaviour, for a simpler model) or **uploaded** from a `.bpmn` file of your own (it is saved with
    your work). Only the activities chosen here are kept in the log before it is checked against the model (and the discovered
    model has only those). A red arrow goes back: a loop.
    """)
    return


@app.cell(hide_code=True)
def _(charts, mo):
    _saved = charts.settings("bpmn_model")  # the step of the chart has the choices
    _sources = ["Discover from the log", "Upload a .bpmn file"]
    model_source = mo.ui.radio(
        options=_sources, value=_saved.get("source") if _saved.get("source") in _sources else _sources[0], label="Model", inline=True,
    )
    model_upload = mo.ui.file(filetypes=[".bpmn"], kind="area", label="Drop a .bpmn file here, or click to choose one")
    _noise = _saved.get("noise")
    model_noise = mo.ui.slider(
        start=0.0, stop=1.0, step=0.05, value=_noise if isinstance(_noise, (int, float)) and 0 <= _noise <= 1 else 0.2,
        label="Noise threshold", show_value=True,
    )
    return model_noise, model_source, model_upload


@app.cell(hide_code=True)
def _(adapter, ck, model_upload, pr, record):
    # The file that was uploaded last is a step of its own (its name and its text), so that it comes back when the notebook is
    # opened again: the upload box is empty then.
    if model_upload.value:
        _file = {"name": model_upload.name(), "content": model_upload.contents().decode("utf-8", errors="replace")}
    else:
        _file = pr.settings_of(adapter, "bpmn_upload")
    model_file = None
    if _file.get("content") and _file.get("name"):
        record(["model_file"], pr.choice, settings=pr.step_text(_file), name="bpmn_upload")
        model_file = {"name": str(_file["name"]), "content": str(_file["content"])}
    uploaded_model = None
    upload_problem = None
    if model_file is not None:
        try:
            uploaded_model = ck.read_bpmn(model_file["content"].encode("utf-8"))
        except Exception as _error:
            upload_problem = f"The file **{model_file['name']}** could not be read as a BPMN model ({_error})."
    return model_file, upload_problem, uploaded_model


@app.cell(hide_code=True)
def _(activity_list, charts, ck, mo, model_source, uploaded_model):
    # the activities kept: as they were chosen last for this kind of model; else the most frequent ones for a discovered model, the
    # model's own for an uploaded one
    _saved = charts.settings("bpmn_model")
    _upload = model_source.value == "Upload a .bpmn file"
    _default = activity_list[:8]
    if _upload and uploaded_model is not None:
        _default = [a for a in activity_list if a in set(ck.model_activities(uploaded_model))]
    if _saved.get("source") == model_source.value and isinstance(_saved.get("activities"), list):
        _default = [a for a in _saved["activities"] if a in activity_list]
    model_activities = mo.ui.multiselect(options=activity_list, value=_default, label="Activities kept in the log")
    return (model_activities,)


@app.cell(hide_code=True)
def _(
    charts,
    ck,
    kept_state,
    mo,
    model_activities,
    model_file,
    model_noise,
    model_source,
    model_upload,
    traces,
    upload_problem,
    uploaded_model,
):
    # A chart takes two cells. This one draws it; it must not depend on `figure_views`, or a click in the chart would draw it again.
    _discover = model_source.value == "Discover from the log"
    _activities = list(model_activities.value)
    _file_line = mo.md("")
    if model_file is not None and not _discover:
        _kept = "" if model_upload.value else " (saved with your work; upload another file to replace it)"
        _file_line = mo.md(f"Model file: **{model_file['name']}**{_kept}")
    _controls = mo.vstack([model_source, model_noise if _discover else mo.vstack([model_upload, _file_line]), model_activities])
    model_traces = ck.restrict(traces, _activities)
    bpmn_model = bpmn_chart = None
    _shown = None
    if not _activities:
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
        _title = "Discovered model" if _discover else f"Uploaded model: {model_file['name']}"
        _which = (
            {"noise": model_noise.value} if _discover
            else {"file": model_file["name"], "digest": ck.model_digest(model_file["content"].encode("utf-8"))}
        )
        _settings = {"source": model_source.value, "activities": _activities, "of": kept_state, **_which}
        bpmn_chart = charts.draw("bpmn_model", _settings, lambda: ck.bpmn_figure(bpmn_model, _title))
        _shown = ck.scrollable(mo, charts.show(mo, "bpmn_model", bpmn_chart))
    mo.vstack([_controls, _shown])
    return bpmn_chart, bpmn_model, model_traces


@app.cell(hide_code=True)
def _(bpmn_chart, charts, figure_views):
    # ... and this one records its legend and zoom when the student changes them (`bpmn_model_view`)
    charts.now("bpmn_model", bpmn_chart, figure_views.value)
    return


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
def _(adapter, mo, pr):
    _saved = pr.settings_of(adapter, "aligned_variants").get("max_variants")  # the step of the table has the choice
    align_variants = mo.ui.slider(
        start=10, stop=500, step=10, value=_saved if isinstance(_saved, int) and 10 <= _saved <= 500 else 100,
        label="Variants aligned (the most frequent)", show_value=True,
    )
    align_variants
    return (align_variants,)


@app.cell(hide_code=True)
def _(align_variants, bpmn_model, ck, mo, model_traces, state_of):
    mo.stop(bpmn_model is None)
    with mo.status.spinner(title="Aligning the log with the model…"):
        alignment = ck.align(model_traces, bpmn_model, max_variants=align_variants.value)
    model_state = state_of("bpmn_model")  # what the alignment is about
    mo.md(ck.alignment_words(alignment))
    return alignment, model_state


@app.cell(hide_code=True)
def _(
    ak,
    align_variants,
    alignment,
    clear_aligned,
    du,
    kept_state,
    mo,
    model_state,
    set_aligned,
    show_table,
    state_of,
    tables,
):
    clear_aligned  # "Clear" draws the table again
    _rows = tables.draw(
        "aligned_variants", alignment["variants"].drop(columns=["alignment", "cost"]), of=kept_state, model=model_state,
        max_variants=align_variants.value,
    )
    aligned_drawn = state_of("aligned_variants")
    mo.vstack([
        *tables.told(mo, "aligned_variants", clear_aligned),
        show_table(
            ak.follow_table(du.table(_rows, page_size=10, label="Aligned variants"), tables.follow("aligned_variants", set_aligned)),
            artifact_id=aligned_drawn, artifact_name="aligned_variants",
        ),
    ])
    return (aligned_drawn,)


@app.cell(hide_code=True)
def _(aligned_drawn, get_aligned, tables):
    get_aligned()
    tables.now("aligned_variants", aligned_drawn)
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
def _(adapter, alignment, ck, mo, pr):
    _options = ck.variant_options(alignment)
    _saved = pr.settings_of(adapter, "alignment_steps").get("variant")
    _label = next((label for label, rank in _options.items() if rank == _saved), next(iter(_options), None))
    inspected_variant = mo.ui.dropdown(options=_options, value=_label, label="Select variant", searchable=True)
    return (inspected_variant,)


@app.cell(hide_code=True)
def _(
    ak,
    alignment,
    ck,
    clear_steps,
    du,
    inspected_variant,
    kept_state,
    mo,
    model_state,
    set_steps,
    show_table,
    state_of,
    tables,
):
    clear_steps  # "Clear" draws the table again
    steps_drawn = None
    mo.stop(inspected_variant.value is None, mo.md("_No variant was aligned._"))
    _row = alignment["variants"].set_index("rank").loc[inspected_variant.value]
    _rows = tables.draw(
        "alignment_steps", ck.alignment_table(_row["alignment"]), of=kept_state, model=model_state, variant=int(inspected_variant.value),
    )
    steps_drawn = state_of("alignment_steps")
    mo.vstack([
        inspected_variant,
        mo.md(f"**Trace:** {_row['trace']}"),
        *tables.told(mo, "alignment_steps", clear_steps),
        show_table(
            ak.follow_table(du.table(_rows, page_size=20), tables.follow("alignment_steps", set_steps)),
            artifact_id=steps_drawn, artifact_name="alignment_steps",
        ),
    ])
    return (steps_drawn,)


@app.cell(hide_code=True)
def _(get_steps, steps_drawn, tables):
    get_steps()
    tables.now("alignment_steps", steps_drawn)
    return


if __name__ == "__main__":
    app.run()
