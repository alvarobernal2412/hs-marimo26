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
            "No case is kept. " + ("Clear or change the filter of the case log, or widen the time frame." if _words else "Widen the time frame.")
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
    _chosen = [activity for activity in _saved.get("activities", _activities[:1]) if activity in _activities]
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
def _(adapter, incidence, mo, pr):
    _columns = list(incidence.columns)
    _saved = pr.settings_of(adapter, "rework_chart").get("activity")  # the step of the chart has the choice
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


if __name__ == "__main__":
    app.run()
