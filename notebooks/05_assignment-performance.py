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
#     "anywidget",
# ]
#
# [tool.marimo.opengraph]
# title = "05 Assignment - Performance Analysis"
# ///

import marimo

__generated_with = "0.25.2"
app = marimo.App(width="full", app_title="05 Assignment - Performance Analysis", css_file="05_assignment-performance.css")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Performance Analysis

    This notebook shows the performance analysis patterns on the loan applications. Narrow the log first; everything below is drawn
    from the cases you keep.

    Your work is saved automatically: the filters, what you do in the tables and the charts, and your annotations. You can close this
    page and continue later. If marimo shows a message that something failed, or the page stops responding, reload the page: your work
    comes back as you left it.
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
        "case_load_kit")]
    if str(_lib[0].parent) not in _sys.path:
        _sys.path.insert(0, str(_lib[0].parent))
    import altair as alt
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
        PROVENANCE_DIR = ak.session_folder(_key, ak.PERFORMANCE_NOTEBOOK)
        sync = Sync(ak.sync_url(SYNC_URL, ak.PERFORMANCE_NOTEBOOK), _key, PROVENANCE_DIR)
        sync.restore()
        mo.stop(sync.status.state == "unauthorized", mo.callout(mo.md(sync.status.message), kind="danger"))
    else:
        PROVENANCE_DIR = Path(kit.os.environ.get("PMPROV_DIR") or HERE / "provenance")
    (PROVENANCE_DIR / "artifacts").mkdir(parents=True, exist_ok=True)
    # which notebook this is, and a hash of its file: saved with the work, so the course server knows what version made it
    _info_file = ak.write_notebook_info(PROVENANCE_DIR, ak.PERFORMANCE_NOTEBOOK, globals().get("__file__"))  # kept, so it is not shown
    return PROVENANCE_DIR, sync


@app.cell(hide_code=True)
def _(PROVENANCE_DIR, ak, init_marimo, kit, relocate_artifacts):
    # a history that was downloaded from another machine points at that machine's folders
    relocate_artifacts(PROVENANCE_DIR / "provenance.db", PROVENANCE_DIR / "artifacts")
    rt = init_marimo(
        history_name=ak.PERFORMANCE_HISTORY_NAME,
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
    get_case_log, set_case_log = mo.state("")
    get_raw, set_raw = mo.state("")
    get_occurrences, set_occurrences = mo.state("")
    get_most, set_most = mo.state("")
    clear_case_table = tables.clear_button(mo, "case_table")
    clear_global = tables.clear_button(mo, "global_attributes")
    clear_local = tables.clear_button(mo, "local_attributes")
    clear_inspection = tables.clear_button(mo, "case_inspection")
    clear_case_log = tables.clear_button(mo, "case_log")
    clear_raw = tables.clear_button(mo, "raw_events")
    clear_occurrences = tables.clear_button(mo, "rework_occurrences")
    clear_most = tables.clear_button(mo, "rework_most")
    return (
        clear_case_log,
        clear_case_table,
        clear_global,
        clear_inspection,
        clear_local,
        clear_most,
        clear_occurrences,
        clear_raw,
        get_case_filter,
        get_case_log,
        get_case_table,
        get_global,
        get_inspection,
        get_local,
        get_most,
        get_occurrences,
        get_raw,
        set_case_filter,
        set_case_log,
        set_case_table,
        set_global,
        set_inspection,
        set_local,
        set_most,
        set_occurrences,
        set_raw,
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
        f"Loan applications: **{full_log[CASE].nunique():,}** cases, **{len(full_log):,}** events, from "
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

    Everything below is drawn from the log as filtered here. **Time frame**: only the cases that start and end inside it are kept.
    **Case log**: one row per case of that time frame; `application_outcome` is how the application ended. Filter it with the menu of
    a column, or with the search: the rest of the notebook keeps only the cases the table keeps, as soon as the filter changes.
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
    case; use the column menu of the table to freeze the columns you want to keep in view. **Case Log**: one row per case kept.
    **Raw Events**: every event of the cases kept.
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
def _(ak, clear_case_log, du, events_shown, kept_case_log, kept_state, mo, set_case_log, show_table, state_of, tables):
    clear_case_log  # "Clear" draws the table again
    _shown = case_log_drawn = None
    if events_shown == "Case Log":
        _rows = tables.draw("case_log", kept_case_log, of=kept_state)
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
def _(adapter, full_log, mo, pr):
    _ = full_log  # appears with the log
    _names = ("Occurrences per case", "Most in one case", "Distribution")
    _saved = pr.settings_of(adapter, "rework_tab").get("tab")
    rework_lifecycle = mo.ui.checkbox(
        label="Include activity lifecycle?", value=bool(pr.settings_of(adapter, "rework_lifecycle").get("lifecycle", False)),
    )
    # one strip; what a tab shows is drawn by a cell of its own below (one table per cell)
    rework_tab = mo.ui.tabs({_name: "" for _name in _names}, value=_saved if _saved in _names else _names[0])
    mo.vstack([rework_lifecycle, rework_tab])
    return rework_lifecycle, rework_tab


@app.cell(hide_code=True)
def _(pr, record, rework_tab):
    rework_shown = record(["rework_shown"], pr.choice, tab=rework_tab.value, name="rework_tab")["tab"]
    return (rework_shown,)


@app.cell(hide_code=True)
def _(CASE, activity_column, event_log, pk, pr, record, rework_lifecycle):
    rework_with_lifecycle = record(
        ["rework_with_lifecycle"], pr.choice, lifecycle=bool(rework_lifecycle.value), name="rework_lifecycle",
    )["lifecycle"]
    incidence = pk.activity_incidence(event_log, CASE, activity_column(rework_with_lifecycle))
    return incidence, rework_with_lifecycle


@app.cell(hide_code=True)
def _(
    ak,
    clear_occurrences,
    du,
    incidence,
    kept_state,
    mo,
    rework_shown,
    rework_with_lifecycle,
    set_occurrences,
    show_table,
    state_of,
    tables,
):
    clear_occurrences  # "Clear" draws the table again
    _shown = occurrences_drawn = None
    if rework_shown == "Occurrences per case":
        _rows = tables.draw("rework_occurrences", incidence.reset_index(), of=kept_state, lifecycle=rework_with_lifecycle)
        occurrences_drawn = state_of("rework_occurrences")
        _shown = mo.vstack([
            *tables.told(mo, "rework_occurrences", clear_occurrences),
            show_table(
                ak.follow_table(
                    du.table(_rows, page_size=10, max_columns=None, label="Occurrences of each activity per case"),
                    tables.follow("rework_occurrences", set_occurrences),
                ),
                artifact_id=occurrences_drawn, artifact_name="rework_occurrences",
            ),
        ])
    _shown
    return (occurrences_drawn,)


@app.cell(hide_code=True)
def _(get_occurrences, occurrences_drawn, tables):
    get_occurrences()
    tables.now("rework_occurrences", occurrences_drawn)
    return


@app.cell(hide_code=True)
def _(ak, clear_most, du, incidence, kept_state, mo, rework_shown, rework_with_lifecycle, set_most, show_table, state_of, tables):
    clear_most  # "Clear" draws the table again
    _shown = most_drawn = None
    if rework_shown == "Most in one case":
        _most = incidence.max().rename("most in one case").rename_axis("activity").reset_index()
        _rows = tables.draw("rework_most", _most, of=kept_state, lifecycle=rework_with_lifecycle)
        most_drawn = state_of("rework_most")
        _shown = mo.vstack([
            *tables.told(mo, "rework_most", clear_most),
            show_table(
                ak.follow_table(du.table(_rows, page_size=10), tables.follow("rework_most", set_most)),
                artifact_id=most_drawn, artifact_name="rework_most",
            ),
        ])
    _shown
    return (most_drawn,)


@app.cell(hide_code=True)
def _(get_most, most_drawn, tables):
    get_most()
    tables.now("rework_most", most_drawn)
    return


@app.cell(hide_code=True)
def _(charts, incidence, mo):
    _columns = list(incidence.columns)
    _saved = charts.settings("rework_chart").get("activity")  # the step of the chart has the choice
    rework_activity = mo.ui.dropdown(
        options=_columns, value=_saved if _saved in _columns else _columns[0], label="Select activity", searchable=True, allow_select_none=False,
    )
    return (rework_activity,)


@app.cell(hide_code=True)
def _(charts, incidence, kept_state, mo, pk, rework_activity, rework_shown, rework_with_lifecycle):
    # A chart takes two cells. This one draws it; it must not depend on `figure_views`, or a click in the chart would draw it again.
    _shown = rework_chart = None
    if rework_shown == "Distribution":
        _activity = rework_activity.value
        rework_chart = charts.draw(
            "rework_chart", {"activity": _activity, "lifecycle": rework_with_lifecycle, "of": kept_state},
            lambda: pk.count_histogram(incidence[_activity], f"How often {_activity} happens in a case"),
        )
        _shown = mo.vstack([rework_activity, charts.show(mo, "rework_chart", rework_chart)])
    _shown
    return (rework_chart,)


@app.cell(hide_code=True)
def _(charts, figure_views, rework_chart):
    # ... and this one records its legend and zoom when the student changes them (`rework_chart_view`)
    charts.now("rework_chart", rework_chart, figure_views.value)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Load and Demand Analysis

    ### Case Arrival and Closure

    Each event is counted in the period it happened. **Colour by position in case**: coloured by where it stands, the **first**
    event of its case (the case arrives), a **middle** one, the **last** one (the case closes) or the **only** one. With
    **Position of an event among** set to a column (for example the activity, or the lifecycle state on/off), an event's position
    is counted among the events of its case with the same value of that column: **first** is then the moment a case first reaches
    that activity or state. **Only the value** narrows the chart to one value of that column.

    **Colour by activity** (or activity with lifecycle): one colour per activity, most frequent first. Click an entry of the
    legend to hide or show it; double-click it to see only that activity, for example per day to see the load of one activity.

    **Activities** narrows the chart to the application, offer or workflow activities. It is there when the chart is about activities.
    """)
    return


@app.cell(hide_code=True)
def _(full_log):
    def values_of(column):
        """The values of a column of the whole log, not the filtered one: a new filter keeps the choices made below."""
        return sorted(str(value) for value in full_log[column].dropna().unique())

    return (values_of,)


@app.cell(hide_code=True)
def _(ACTIVITY, ak, charts, full_log, mo, pk):
    _saved = charts.settings("arrival_chart")  # the step of the chart has the choices

    def _dropdown(options, saved, default, label):
        _label = next((name for name, value in options.items() if value == saved), default)
        return mo.ui.dropdown(options=options, value=_label, label=label, allow_select_none=False)

    _columns = [ACTIVITY, ak.ACTIVITY_EXTENDED, ak.LIFECYCLE_STATE, ak.LIFECYCLE] + [
        column for column in full_log.columns
        if column not in (ak.CASE_ID, ak.TIMESTAMP) and full_log[column].dtype == "string" and full_log[column].nunique() <= 50
    ]
    _options = {"the case": ""} | {column: column for column in dict.fromkeys(_columns) if column in full_log.columns}
    arrival_column = _dropdown(_options, _saved.get("column"), "the case", "Position of an event among")
    arrival_period = _dropdown({"Day": "D", "Week": "W", "Month": "MS"}, _saved.get("period"), "Week", "Period")
    _colours = {name: name for name in ("Position in case", "Activity", "Activity with lifecycle")}
    arrival_colour = _dropdown(_colours, _saved.get("colour"), "Position in case", "Colour by")
    _groups = list(pk.ACTIVITY_SHORTCUTS)
    arrival_group = mo.ui.radio(
        options=_groups, value=_saved.get("group") if _saved.get("group") in _groups else _groups[0], label="Activities", inline=True,
    )
    return arrival_colour, arrival_column, arrival_group, arrival_period


@app.cell(hide_code=True)
def _(ACTIVITY, ak, arrival_column, arrival_group, charts, mo, pk, values_of):
    _column = arrival_column.value
    _values = values_of(_column) if _column else []
    if _column in (ACTIVITY, ak.ACTIVITY_EXTENDED):
        _values = pk.with_prefix(_values, pk.ACTIVITY_SHORTCUTS[arrival_group.value])
    _saved = charts.settings("arrival_chart")
    _value = _saved.get("value") if _saved.get("column") == _column else None
    arrival_value = mo.ui.dropdown(
        options=_values, value=_value if _value in _values else None, label="Only the value", searchable=True, allow_select_none=True,
        disabled=not _column,
    )
    return (arrival_value,)


@app.cell(hide_code=True)
def _(ACTIVITY, ak, arrival_colour, arrival_column, arrival_group, arrival_period, arrival_value, mo):
    _by_position = arrival_colour.value == "Position in case"
    # whether the first and last event of a case are shown: those can be of any group
    arrival_about_activities = not _by_position or arrival_column.value in (ACTIVITY, ak.ACTIVITY_EXTENDED)
    mo.vstack([
        mo.hstack([arrival_colour, *([arrival_column, arrival_value] if _by_position else []), arrival_period], justify="start", gap=2),
        *([arrival_group] if arrival_about_activities else []),
    ])
    return (arrival_about_activities,)


@app.cell(hide_code=True)
def _(
    CASE,
    TIME,
    activity_column,
    arrival_about_activities,
    arrival_colour,
    arrival_column,
    arrival_group,
    arrival_period,
    arrival_value,
    charts,
    event_log,
    kept_state,
    mo,
    pk,
):
    _colour, _by, _value = arrival_colour.value, arrival_column.value or None, arrival_value.value
    _group, _prefix = arrival_group.value, pk.ACTIVITY_SHORTCUTS[arrival_group.value] if arrival_about_activities else ""

    def _draw():
        _by_position = _colour == "Position in case"
        _column = _by if _by_position else activity_column(_colour == "Activity with lifecycle")
        _keep = event_log[_column].str.startswith(_prefix).fillna(False).astype(bool) if _prefix else None
        if _by_position:
            _classes = pk.order_classes(event_log, CASE, TIME, by=_by)
            _title = "Number of events by position in case"
            if _by:
                _title = f"Number of events by position among the events of a case<br>with the same {_by}"
                if _value is not None:
                    _keep, _title = (event_log[_by] == _value).fillna(False).astype(bool), f"{_title} ({_value})"
        else:
            _classes, _title = event_log[_column], f"Number of events by {_colour.lower()}"
        if _prefix and not (_by_position and _value is not None):
            _title += f" ({_group} activities)"
        _events, _classes = (event_log, _classes) if _keep is None else (event_log[_keep], _classes[_keep])
        if _events.empty:
            _what = f"{_value} does not happen" if _by_position and _value is not None else f"No {_group} activity happens"
            return pk.message_figure(f"{_what} in the cases kept.")
        return pk.arrival_figure(
            pk.arrival_counts(_events, TIME, _classes, arrival_period.value), _title, legend_title="Position" if _by_position else "Activity",
        )

    arrival_chart = charts.draw(
        "arrival_chart",
        {"colour": _colour, "column": arrival_column.value, "value": _value, "period": arrival_period.value, "group": _group, "of": kept_state},
        _draw,
    )
    charts.show(mo, "arrival_chart", arrival_chart)
    return (arrival_chart,)


@app.cell(hide_code=True)
def _(arrival_chart, charts, figure_views):
    charts.now("arrival_chart", arrival_chart, figure_views.value)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Activity Heatmap

    The events of one activity per day, as a calendar: one grid per month, one row per week. Choose the activity and the year;
    tick the checkbox to choose an activity together with its lifecycle transition. Days without events take the lowest colour of the scale.
    """)
    return


@app.cell(hide_code=True)
def _(TIME, charts, full_log, mo):
    _saved = charts.settings("activity_heatmap")
    _years = [str(year) for year in sorted(full_log[TIME].dt.year.unique())]
    heatmap_lifecycle = mo.ui.checkbox(label="Include activity lifecycle?", value=bool(_saved.get("lifecycle", False)))
    heatmap_year = mo.ui.dropdown(
        options=_years, value=_saved.get("year") if _saved.get("year") in _years else _years[0], label="Select year", allow_select_none=False,
    )
    heatmap_log_scale = mo.ui.checkbox(label="Logarithmic colours", value=bool(_saved.get("log_scale", False)))
    return heatmap_lifecycle, heatmap_log_scale, heatmap_year


@app.cell(hide_code=True)
def _(activity_column, charts, heatmap_lifecycle, mo, values_of):
    _activities = values_of(activity_column(heatmap_lifecycle.value))
    _saved = charts.settings("activity_heatmap").get("activity")
    heatmap_activity = mo.ui.dropdown(
        options=_activities, value=_saved if _saved in _activities else _activities[0], label="Select activity", searchable=True,
        allow_select_none=False,
    )
    return (heatmap_activity,)


@app.cell(hide_code=True)
def _(heatmap_activity, heatmap_lifecycle, heatmap_log_scale, heatmap_year, mo):
    mo.vstack([heatmap_lifecycle, mo.hstack([heatmap_activity, heatmap_year, heatmap_log_scale], justify="start", gap=2)])
    return


@app.cell(hide_code=True)
def _(
    TIME,
    activity_column,
    charts,
    event_log,
    heatmap_activity,
    heatmap_lifecycle,
    heatmap_log_scale,
    heatmap_year,
    kept_state,
    mo,
    pk,
):
    _activity, _year, _lifecycle = heatmap_activity.value, heatmap_year.value, bool(heatmap_lifecycle.value)

    def _draw():
        _per_day = pk.activity_day_counts(event_log, TIME, activity_column(_lifecycle), _activity)
        if int(_year) not in pk.available_years(_per_day):
            return pk.message_figure(f"{_activity} does not happen in {_year} in the cases kept.")
        return pk.calendar_heatmap(_per_day, int(_year), f"Occurrences of {_activity}", log_scale=heatmap_log_scale.value)

    activity_heatmap = charts.draw(
        "activity_heatmap",
        {"activity": _activity, "lifecycle": _lifecycle, "year": _year, "log_scale": bool(heatmap_log_scale.value), "of": kept_state},
        _draw,
    )
    charts.show(mo, "activity_heatmap", activity_heatmap)
    return (activity_heatmap,)


@app.cell(hide_code=True)
def _(activity_heatmap, charts, figure_views):
    charts.now("activity_heatmap", activity_heatmap, figure_views.value)
    return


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

    import case_load_kit as ck
    from process_analysis.activity_labels import activity_groups
    from process_analysis.activity_picker import ActivityPicker
    from process_analysis.case_load_chart import default_activity_colors, default_window, resolve_activity_colors
    from process_analysis.color_picker import ColorPicker

    return ActivityPicker, ColorPicker, activity_groups, ck, default_activity_colors, default_window, escape, resolve_activity_colors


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
def _(ACTIVITY, CASE, TIME, ak, ck, full_log):
    case_loads = ck.CaseLoads(full_log, CASE, ACTIVITY, TIME, ak.LIFECYCLE)
    return (case_loads,)


@app.cell(hide_code=True)
def _(case_loads, charts, mo):
    # What the callbacks of the controls need to know but must not depend on (a control that is made again loses what is being typed):
    # the window and where it belongs, the activities selected, what a fold replaced, and the colours of the folds.
    _saved = charts.settings("case_load_chart")
    case_load_now = {
        "window": {key: _saved.get(key) for key in ("of", "axis", "period", "window")}, "selected": [], "before_fold": {},
        "fold_colours": dict(_saved["colours"]) if isinstance(_saved.get("colours"), dict) else {},
    }

    def _reset(clicks):
        case_load_now.update(window={}, before_fold={}, fold_colours={})
        return clicks + 1

    _ = case_loads
    case_load_reset = mo.ui.button(value=0, on_click=_reset, label="Reset view")
    return case_load_now, case_load_reset


@app.cell(hide_code=True)
def _(ColorPicker, case_load_reset, case_loads, charts, ck, default_activity_colors, mo):
    # The controls as they were left, or as they are at first when "Reset view" was pressed. They are of the whole log: a filter keeps them.
    _saved = {} if case_load_reset.value else charts.settings("case_load_chart")
    case_load_start = ck.choices_of(_saved, case_loads.activities, case_loads.defaults())
    time_axis = mo.ui.dropdown(options=ck.AXES, value=case_load_start["axis"], label="Time axis", full_width=True, allow_select_none=False)
    granularity = mo.ui.dropdown(options=ck.PERIODS, value=case_load_start["period"], label="Period", full_width=True, allow_select_none=False)
    default_colours = default_activity_colors(case_loads.activities)
    _colours = _saved["colours"] if isinstance(_saved.get("colours"), dict) else {}
    colour_inputs = mo.ui.dictionary({
        activity: mo.ui.anywidget(ColorPicker(color=str(_colours.get(activity, colour)), default_color=colour))
        for activity, colour in default_colours.items()
    })
    return case_load_start, colour_inputs, default_colours, granularity, time_axis


@app.cell(hide_code=True)
def _(case_load_start, mo):
    # the selection the activity picker starts with; the folds; the fold that waits for a "yes", and whether the panel stays open
    get_preset, set_preset = mo.state(case_load_start["activities"])
    get_folds, set_folds = mo.state(case_load_start["folds"])
    get_fold_review, set_fold_review = mo.state((None, False), allow_self_loops=True)
    return get_fold_review, get_folds, get_preset, set_fold_review, set_folds, set_preset


@app.cell(hide_code=True)
def _(case_loads, ck, get_folds):
    activity_folds = get_folds()
    activity_options = ck.folded(case_loads.activities, activity_folds)
    return activity_folds, activity_options


@app.cell(hide_code=True)
def _(activity_groups, activity_options, case_load_now, mo, set_preset):
    def _select(names):
        case_load_now["before_fold"].clear()
        set_preset(names)

    activity_quick_selects = {
        prefix: mo.ui.button(
            on_click=lambda _, names=names: _select(list(names)), label=f"Select all {prefix}",
            tooltip=f"Select only these {len(names)} activities and update the chart.",
        )
        for prefix, names in activity_groups({name: name for name in activity_options}).items()
    }
    include_all_activities = mo.ui.button(on_click=lambda _: _select(list(activity_options)), label="Include all activities")
    return activity_quick_selects, include_all_activities


@app.cell(hide_code=True)
def _(ActivityPicker, activity_options, case_load_now, get_preset, mo):
    def _forget(change):  # an activity chosen by hand is no longer what a fold replaced
        for activity in (set(change.old) ^ set(change.new)).union(change.owner.selection_targets):
            case_load_now["before_fold"].pop(activity, None)

    _picker = ActivityPicker(options=[(name, name) for name in activity_options], selected=list(get_preset()))
    _picker.observe(_forget, names="selected")
    activity_picker = mo.ui.anywidget(_picker)
    return (activity_picker,)


@app.cell(hide_code=True)
def _(activity_folds, activity_options, activity_picker, case_load_now, granularity, time_axis):
    # Everything the bars are counted from: the periods and the counts are read from this dict, which is also what the step records.
    case_load_choices = {
        "axis": time_axis.value, "period": granularity.value, "folds": activity_folds,
        "activities": [name for name in dict.fromkeys(activity_picker.value["selected"]) if name in activity_options],
    }
    case_load_now["selected"] = case_load_choices["activities"]
    return (case_load_choices,)


@app.cell(hide_code=True)
def _(activity_folds, case_load_now, case_loads, ck, get_fold_review, mo, set_fold_review, set_folds, set_preset):
    _available = [name for name in case_loads.activities if not any(name in members for members in activity_folds.values())]

    def _problem(values):
        try:
            ck.new_fold(case_loads.activities, activity_folds, (values or {}).get("name", ""), (values or {}).get("members", []))
        except ValueError as error:
            return str(error)
        return None

    def apply_fold(name, members, agreed=()):
        """Fold, or ask first when that would also include activities that are not selected now."""
        _selected = case_load_now["selected"]
        _added = [] if set(_selected).isdisjoint(members) else [activity for activity in members if activity not in _selected]
        if set(_added) - set(agreed):
            set_fold_review(((name, members, _added), True))
            return
        case_load_now["before_fold"][name] = [activity for activity in _selected if activity in members]
        set_preset(list(dict.fromkeys(name if activity in members else activity for activity in _selected)))
        set_fold_review((None, False))
        set_folds({**activity_folds, name: members})

    def _submit(values):
        if values is not None:
            apply_fold(*ck.new_fold(case_loads.activities, activity_folds, values["name"], values["members"]))

    def _unfold(name):
        _members = case_load_now["before_fold"].pop(name, None) or activity_folds[name]
        set_preset([part for activity in case_load_now["selected"] for part in (_members if activity == name else [activity])])
        set_fold_review((None, False))
        set_folds({other: members for other, members in activity_folds.items() if other != name})

    fold_form = None
    if get_fold_review()[0] is None and len(_available) >= 2:
        fold_form = mo.md("{members}\n\n{name}").batch(
            members=mo.ui.multiselect(_available, label="Activities to fold", full_width=True),
            name=mo.ui.text(label="New activity name", placeholder="e.g. Release", full_width=True),
        ).form(bordered=False, submit_button_label="Fold activities", validate=_problem, on_change=_submit)
    unfold_buttons = {name: mo.ui.button(label="Unfold", on_click=lambda _, name=name: _unfold(name)) for name in activity_folds}
    return apply_fold, fold_form, unfold_buttons


@app.cell(hide_code=True)
def _(activity_folds, apply_fold, escape, fold_form, get_fold_review, hint, mo, set_fold_review, unfold_buttons):
    _pending, _keep_open = get_fold_review()
    confirm_fold = cancel_fold = None
    if _pending is not None:
        _name, _members, _added = _pending
        confirm_fold = mo.ui.button(label="Apply fold", on_click=lambda _: apply_fold(*_pending))
        cancel_fold = mo.ui.button(label="Cancel", on_click=lambda _: set_fold_review((None, True)))
        _editor = mo.vstack([
            mo.callout(mo.Html(escape(f"Folding as {_name} will also include events from {', '.join(_added)}.")), kind="warn"),
            mo.hstack([confirm_fold, cancel_fold], justify="start", wrap=True),
        ])
    else:
        _editor = fold_form if fold_form is not None else hint("At least two available activities are needed to create another fold.")
    folding_panel = mo.accordion({"Activity folding": mo.vstack([
        hint("Choose two or more activities to replace with a shared name in this analysis."),
        _editor,
        *(
            mo.vstack([
                mo.Html(f"<strong>{escape(_name)}</strong><br>{escape(', '.join(_members))}").style({"overflow-wrap": "anywhere"}),
                unfold_buttons[_name],
            ], gap=0.25)
            for _name, _members in activity_folds.items()
        ),
    ])}, expanded=bool(activity_folds) or _keep_open)
    return cancel_fold, confirm_fold, folding_panel


@app.cell(hide_code=True)
def _(ColorPicker, activity_folds, case_load_now, default_colours, mo):
    default_fold_colours = {name: default_colours[members[0]] for name, members in activity_folds.items()}
    for _gone in set(case_load_now["fold_colours"]) - set(activity_folds):
        del case_load_now["fold_colours"][_gone]
    fold_colour_inputs = mo.ui.dictionary({
        name: mo.ui.anywidget(ColorPicker(color=str(case_load_now["fold_colours"].get(name, colour)), default_color=colour))
        for name, colour in default_fold_colours.items()
    }, on_change=lambda values: case_load_now["fold_colours"].update({name: value["color"] for name, value in values.items() if "color" in value}))
    return default_fold_colours, fold_colour_inputs


@app.cell(hide_code=True)
def _(activity_options, case_load_reset, mo):
    case_load_reset  # "Reset view"
    # only says which colour is edited: it changes nothing in the chart and is not recorded
    colour_activity = mo.ui.dropdown(
        options=activity_options, value=activity_options[0], searchable=True, label="Activity to recolor", full_width=True, allow_select_none=False,
    )
    return (colour_activity,)


@app.cell(hide_code=True)
def _(colour_inputs, default_colours, default_fold_colours, fold_colour_inputs, resolve_activity_colors):
    activity_colours, _ = resolve_activity_colors({**default_colours, **default_fold_colours}, {
        name: inputs[name].value["color"] for inputs in (colour_inputs, fold_colour_inputs) for name in inputs.elements
    })
    return (activity_colours,)


@app.cell(hide_code=True)
def _(case_loads, event_log, mo):
    with mo.status.spinner(title="Preparing the case load…"):
        case_load = case_loads.of(event_log)
    return (case_load,)


@app.cell(hide_code=True)
def _(case_load, case_load_choices, escape, hint, mo):
    _prepared, _selected = case_load.prepared(case_load_choices), case_load_choices["activities"]
    _summary = hint(
        f"{len(_selected)} of {len(_prepared.activity_labels)} activities · "
        f"{len(_prepared.events):,} of {len(case_load.log.events):,} events retained"
    )
    _waited_for = set(_prepared.intervals["next_activity"])
    _without = [name for name in _selected if name not in _waited_for]
    if not _selected:
        selection_status = mo.callout("No activities selected. Choose activities and click Submit, or include all activities.", kind="info")
    elif _prepared.intervals.empty:
        selection_status = mo.vstack([_summary, mo.callout("No active cases remain for this selection.", kind="info")])
    elif _without:
        selection_status = mo.vstack([_summary, mo.callout(mo.Html(escape(
            f"No active time leads to these activities in the selected case sequences: {', '.join(_without)}. "
            "They do not happen in the cases kept, they are the first event of their cases (a case counts from its first event), "
            "or they happen at the same timestamp as the event before them, which adds no active time."
        )), kind="info")])
    else:
        selection_status = _summary
    return (selection_status,)


@app.cell(hide_code=True)
def _(
    activity_picker,
    activity_quick_selects,
    case_load,
    case_load_choices,
    case_load_reset,
    granularity,
    hint,
    include_all_activities,
    mo,
    section,
    selection_status,
    time_axis,
):
    _relative = case_load_choices["axis"] == "Relative time"
    _hints = [hint("Each case starts at its first event.")] if _relative else []
    if _relative and case_load_choices["period"] == "Monthly":
        _hints.append(hint("Monthly uses fixed 30-day periods."))
    mo.vstack([
        section(mo.Html(
            f'<div class="pa-source"><span>Loan applications</span>'
            f'<span>{case_load.log.events.case_id.nunique():,} cases · {len(case_load.log.events):,} events</span></div>'
        ), "pa-overview"),
        section(mo.vstack([
            mo.hstack([time_axis, granularity, *_hints], justify="start", align="end", wrap=True, gap=1),
            activity_picker,
            hint("Quick selects replace the selection and apply immediately."),
            mo.hstack(list(activity_quick_selects.values()), justify="start", wrap=True),
            mo.hstack([include_all_activities, case_load_reset], justify="start", wrap=True),
            selection_status,
        ], gap=1), "pa-controls"),
    ])
    return


@app.cell(hide_code=True)
def _(case_load, case_load_choices, case_load_now, case_load_reset, default_window, kept_state, mo):
    case_load_reset  # "Reset view"
    # the window stays as long as it is of the same periods of the same cases
    _count, _last = len(case_load.periods(case_load_choices)), case_load_now["window"]
    _window = default_window(_count, case_load_choices["period"], relative=case_load_choices["axis"] == "Relative time")
    if all(_last.get(key) == value for key, value in {
        "of": kept_state, "axis": case_load_choices["axis"], "period": case_load_choices["period"],
    }.items()) and _last["window"] and _last["window"][1] < _count:
        _window = _last["window"]
    window_slider = mo.ui.range_slider(
        start=0, stop=max(1, _count - 1), step=1, value=[int(_window[0]), int(_window[1])], debounce=True, show_value=False, full_width=True,
        disabled=_count < 2, label="Time window",
    )
    return (window_slider,)


@app.cell(hide_code=True)
def _(
    activity_colours,
    case_load,
    case_load_choices,
    case_load_now,
    charts,
    escape,
    hint,
    kept_state,
    mo,
    pr,
    section,
    window_slider,
):
    _settings = {
        **case_load_choices, "window": [int(position) for position in window_slider.value], "colours": activity_colours,
        "labels": case_load.labels(case_load_choices), "of": kept_state,
    }
    case_load_now["window"] = _settings
    case_load_chart = charts.draw("case_load_chart", _settings, lambda: pr.case_load_chart(
        case_load.periods(_settings), case_load.counts(_settings), pr.step_text(_settings),
    ))
    _periods, _relative = case_load.periods(_settings), _settings["axis"] == "Relative time"
    _message, _endpoints = "", hint("")
    if _periods.empty:
        _caption = "No active case intervals for this selection." if _relative else "No complete period in the cases kept: choose a shorter period."
    else:
        _first, _last = _settings["window"]
        _format = "%d %b %Y %H:%M" if _settings["period"] == "Hourly" else "%d %b %Y"

        def _label(when):
            return str(when) if _relative else when.strftime(_format)

        _starts, _ends = _periods["period_start"], _periods["period_end"]
        _caption = (
            f"{_label(_starts.iloc[_first])} – {_label(_ends.iloc[_last])} "
            f"· {_last - _first + 1} periods · {'since case start' if _relative else 'UTC'}"
        )
        _endpoints = mo.hstack([hint(_label(_starts.iloc[0])), hint(_label(_ends.iloc[-1]))])
        _seen = case_load.counts(_settings).iloc[_first:_last + 1].reindex(columns=_settings["activities"], fill_value=0)
        _empty = _seen.columns[~_seen.any()].tolist()
        if _empty:
            _message = (
                f"No active cases at {_settings['period'].lower()} snapshots in this visible window for: {', '.join(_empty)}. "
                "These activities remain selected and in the legend."
            )
    section(mo.vstack([
        mo.Html(f'<div class="pa-plot">{charts.show(mo, "case_load_chart", case_load_chart).text}</div>'),
        mo.vstack([hint(_caption), window_slider, _endpoints, mo.Html(escape(_message))], gap=0.4).style({"padding": "0.75rem 0.25rem 0"}),
    ], gap=0.25), "pa-chart")
    return (case_load_chart,)


@app.cell(hide_code=True)
def _(case_load, folding_panel):
    _ = case_load  # appears with the chart
    folding_panel
    return


@app.cell(hide_code=True)
def _(case_load, colour_activity, colour_inputs, fold_colour_inputs, hint, mo):
    _ = case_load  # appears with the chart
    _name = colour_activity.value
    mo.accordion({
        "Activity colors": mo.vstack([
            colour_activity,
            (colour_inputs if _name in colour_inputs.elements else fold_colour_inputs)[_name],
            hint("Pick a swatch or choose any color. Changes apply automatically."),
        ]),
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

            The initial five activities are ranked by monthly snapshot counts of the whole log.
            The activity list is alphabetical. Quick selects replace the selection
            with a group of activities and update the chart immediately.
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
def _(charts, full_log, mo):
    _ = full_log  # appears with the log
    _saved = charts.settings("delay_histogram")

    def _one_of(options, saved, default, label):
        return mo.ui.dropdown(options=options, value=saved if saved in options else default, label=label, allow_select_none=False)

    delay_lifecycle = mo.ui.checkbox(label="Include activity lifecycle?", value=bool(_saved.get("lifecycle", False)))
    delay_from_which = _one_of(["first", "last"], _saved.get("from_which"), "first", "occurrence")
    delay_to_which = _one_of(["first", "last"], _saved.get("to_which"), "last", "occurrence")
    delay_unit = _one_of({"hours": "h", "days": "D", "weeks": "W"}, _saved.get("unit"), "days", "Unit")
    _bins = _saved.get("bins")
    delay_bins = mo.ui.slider(
        start=10, stop=200, step=10, value=_bins if _bins in range(10, 201, 10) else 50, label="Bars", show_value=True, debounce=True,
    )
    return delay_bins, delay_from_which, delay_lifecycle, delay_to_which, delay_unit


@app.cell(hide_code=True)
def _(activity_column, charts, delay_lifecycle, mo, values_of):
    ANY_EVENT = "Any event of the case"
    _options, _saved = [ANY_EVENT] + values_of(activity_column(delay_lifecycle.value)), charts.settings("delay_histogram")

    def _dropdown(saved, label):
        return mo.ui.dropdown(
            options=_options, value=saved if saved in _options else ANY_EVENT, label=label, searchable=True, allow_select_none=False,
        )

    delay_from, delay_to = _dropdown(_saved.get("from"), "From"), _dropdown(_saved.get("to"), "To")
    return ANY_EVENT, delay_from, delay_to


@app.cell(hide_code=True)
def _(delay_bins, delay_from, delay_from_which, delay_lifecycle, delay_to, delay_to_which, delay_unit, mo):
    mo.vstack([
        delay_lifecycle,
        mo.hstack([delay_from, delay_from_which, delay_to, delay_to_which], justify="start", gap=2),
        mo.hstack([delay_unit, delay_bins], justify="start", gap=2),
    ])
    return


@app.cell(hide_code=True)
def _(
    ANY_EVENT,
    CASE,
    TIME,
    activity_column,
    charts,
    delay_bins,
    delay_from,
    delay_from_which,
    delay_lifecycle,
    delay_to,
    delay_to_which,
    delay_unit,
    event_log,
    kept_state,
    mo,
    pk,
):
    _lifecycle, _unit, _bins = bool(delay_lifecycle.value), delay_unit.selected_key, delay_bins.value
    _start = (None if delay_from.value == ANY_EVENT else delay_from.value, delay_from_which.value)
    _end = (None if delay_to.value == ANY_EVENT else delay_to.value, delay_to_which.value)

    def _draw():
        if _start == _end:
            return pk.message_figure("From and To are the same moment, so there is no delay: choose another one.")
        _delays = pk.case_delays(event_log, CASE, TIME, activity_column(_lifecycle), _start, _end, unit=delay_unit.value)
        if _delays.empty:
            return pk.message_figure("No case kept has both of these activities.")
        if not (_delays["delay"] >= 0).any():
            return pk.message_figure("In every case the end comes before the start: exchange From and To.")
        return pk.delay_histogram(_delays, bins=_bins, unit=delay_unit.value)

    delay_histogram = charts.draw("delay_histogram", {
        "from": delay_from.value, "from_which": delay_from_which.value, "to": delay_to.value, "to_which": delay_to_which.value,
        "unit": _unit, "bins": _bins, "lifecycle": _lifecycle, "of": kept_state,
    }, _draw)
    charts.show(mo, "delay_histogram", delay_histogram)
    return (delay_histogram,)


@app.cell(hide_code=True)
def _(charts, delay_histogram, figure_views):
    charts.now("delay_histogram", delay_histogram, figure_views.value)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### Performance Spectrum

    One line per case, from its first occurrence of the **source** activity (top) to the first occurrence of the **target**
    activity after it (bottom), placed on the calendar (or, with **Time axis**, on the relative log time: the time since the first
    event of the log). Steep lines are fast cases, flat lines slow ones; how they change along the log shows how the performance
    between the two activities changes over time. Use the slider under the chart to zoom into a part of the log.
    """)
    return


@app.cell(hide_code=True)
def _(ACTIVITY, charts, mo, values_of):
    _activities, _saved = values_of(ACTIVITY), charts.settings("performance_spectrum")

    def _dropdown(saved, label):  # no pair is chosen for the student: the chart appears once a source and a target are chosen
        return mo.ui.dropdown(
            options=_activities, value=saved if saved in _activities else None, label=label, searchable=True, allow_select_none=True,
        )

    spectrum_source, spectrum_target = _dropdown(_saved.get("source"), "Source activity"), _dropdown(_saved.get("target"), "Target activity")
    _units = {"Calendar time": "", "Relative log time in hours": "h", "Relative log time in days": "D", "Relative log time in weeks": "W"}
    spectrum_unit = mo.ui.dropdown(
        options=_units, value=_saved["axis"] if _saved.get("axis") in _units else "Calendar time", label="Time axis", allow_select_none=False,
    )
    mo.hstack([spectrum_source, spectrum_target, spectrum_unit], justify="start", gap=2)
    return spectrum_source, spectrum_target, spectrum_unit


@app.cell(hide_code=True)
def _(ACTIVITY, CASE, TIME, charts, event_log, kept_state, mo, pk, spectrum_source, spectrum_target):
    spectrum_total = 0
    if spectrum_source.value and spectrum_target.value:
        _, spectrum_total = pk.spectrum_segments(event_log, CASE, TIME, ACTIVITY, spectrum_source.value, spectrum_target.value, limit=0)
    # as it was left, for the same activities and the same cases
    _saved = charts.settings("performance_spectrum")
    _same = [_saved.get(key) for key in ("source", "target", "of")] == [spectrum_source.value, spectrum_target.value, kept_state]
    _cases = _saved["cases"] if _same and isinstance(_saved.get("cases"), int) else 2000
    spectrum_limit = mo.ui.slider(
        start=0, stop=max(spectrum_total, 1), value=min(_cases, spectrum_total), step=1, label="Cases shown", show_value=True, full_width=True,
        debounce=True,
    )
    spectrum_limit if spectrum_total else None
    return spectrum_limit, spectrum_total


@app.cell(hide_code=True)
def _(
    ACTIVITY,
    CASE,
    TIME,
    charts,
    event_log,
    kept_state,
    mo,
    pk,
    spectrum_limit,
    spectrum_source,
    spectrum_target,
    spectrum_total,
    spectrum_unit,
):
    _source, _target, _unit = spectrum_source.value, spectrum_target.value, spectrum_unit.value or None

    def _draw():
        if _source is None or _target is None:
            _missing = " and ".join(name for name, value in (("a source", _source), ("a target", _target)) if value is None)
            return pk.message_figure(f"Choose {_missing} activity to draw the performance spectrum.")
        if not spectrum_total:
            return pk.message_figure(
                f"No case kept has {_source} twice: choose other activities." if _source == _target
                else f"No case kept has {_target} at or after {_source}: choose other activities."
            )
        _segments, _ = pk.spectrum_segments(event_log, CASE, TIME, ACTIVITY, _source, _target, unit=_unit, limit=spectrum_limit.value)
        return pk.spectrum_figure(_segments, _source, _target, _unit)

    performance_spectrum = charts.draw("performance_spectrum", {
        "source": _source, "target": _target, "axis": spectrum_unit.selected_key, "cases": spectrum_limit.value, "of": kept_state,
    }, _draw)
    mo.vstack([
        *([mo.md(
            f"Showing **{spectrum_limit.value:,}** of the **{spectrum_total:,}** cases that have both activities (spread evenly over the log)."
        )] if spectrum_total else []),
        charts.show(mo, "performance_spectrum", performance_spectrum),
    ])
    return (performance_spectrum,)


@app.cell(hide_code=True)
def _(charts, figure_views, performance_spectrum):
    charts.now("performance_spectrum", performance_spectrum, figure_views.value)
    return


if __name__ == "__main__":
    app.run()
