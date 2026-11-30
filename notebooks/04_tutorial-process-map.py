# /// script
# requires-python = ">=3.13"
# dependencies = [
#     "marimo>=0.25.2",
#     "pmprov[duckdb,parquet,graph]>=0.10.0",
#     "marimo-pmprov[pdf]>=0.18.0",
#     "pandas>=3.1.0",
#     "pyarrow>=15",
#     "anywidget",
#     "linear-continuous-process-mapper>=0.2.0",
#     "plotly>=7.1.0",
# ]
#
# [tool.marimo.opengraph]
# title = "04 Tutorial - Process Map"
# ///

import marimo

__generated_with = "0.25.2"
app = marimo.App(width="full", app_title="04 Tutorial - Process Map")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Map explorer

    A guided tutorial. Every control works as in the assignment notebook; the highlighted control leads to the next stop of a recorded analysis, and its annotations appear when your map matches it.

    Your progress is kept while the app runs: when you reload the page, you come back to the stop you were at. If marimo shows a message that something failed, or the page stops responding, reload the page.
    """)
    return


@app.cell(hide_code=True)
def _():
    import marimo as mo
    import pandas as pd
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
    from provenance_widget.display import show_chart, show_table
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

    # the helper modules (the `lib/` folder of the repository), found next to the notebook or downloaded
    _lib = [project_file(f"lib/{name}.py", refresh=True) for name in (
        "temporal_characteristics_util", "data_quality_util", "display_util", "xes_reader", "initial_analysis_kit", "guide_kit")]
    if str(_lib[0].parent) not in _sys.path:
        _sys.path.insert(0, str(_lib[0].parent))
    import display_util as du
    import guide_kit
    import initial_analysis_kit as ak

    # pmprov warns that its cell rewriting is not active; the steps are recorded explicitly with record() below
    _warnings.filterwarnings("ignore", message=r"init_marimo\(\) was called but patch_marimo_ast_compile")
    return (
        HERE,
        PmprovAdapter,
        ProvenancePanel,
        ak,
        du,
        guide_kit,
        init_marimo,
        kit,
        mo,
        pd,
        project_file,
        show_chart,
        show_table,
    )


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
def _(PmprovAdapter, guide_kit, kit, mo):
    # The recorded analysis ships with the notebooks (histories/process-map-tutorial.zip, made by build/build_tutorial_history.py).
    # It is unpacked into a temporary folder and read from there; nothing is written back. Its steps with a goal annotation are the stops.
    try:
        _folder, _ = kit.fetch_recorded(kit.PROCESS_MAP_TUTORIAL_ZIP, None, None)
        tutorial_rt = kit.open_recorded(_folder, kit.PROCESS_MAP_TUTORIAL_HISTORY)
        _problem = None if tutorial_rt is not None else "it has no analysis of that name"
    except Exception as _error:
        tutorial_rt, _problem = None, str(_error)
    mo.stop(
        tutorial_rt is None,
        mo.callout(mo.md(f"The recorded tutorial could not be opened ({_problem}). Reload the page."), kind="danger"),
    )
    tutorial_adapter = PmprovAdapter(tutorial_rt)
    stops = guide_kit.stops_of(tutorial_adapter)
    return stops, tutorial_adapter


@app.cell(hide_code=True)
def _(PmprovAdapter, ak, guide_kit, init_marimo, mo, stops):
    # The student's own steps, in a folder of the temporary directory that is emptied once per start of the app: a reload of the page
    # continues them, a new start begins again. Nothing is sent anywhere.
    folder = guide_kit.tutorial_folder()
    (folder / "provenance" / "artifacts").mkdir(parents=True, exist_ok=True)
    rt = init_marimo(
        history_name="Process map tutorial (yours)",
        branch_name="main",
        db_path=str(folder / "provenance" / "provenance.db"),
        artifact_dir=str(folder / "provenance" / "artifacts"),
        fresh=False,  # a reload of the page continues the steps of this start of the app
    )
    adapter = PmprovAdapter(rt)
    record, state_of = ak.analyst_recorder(rt, adapter)

    # Where the student is on the road (`guide_kit.Progress`), saved in progress.json, so a reload comes back to the same stop.
    progress_file = folder / "progress.json"
    _saved = progress_file.read_text(encoding="utf8") if progress_file.is_file() else ""
    # A plain dict, not a state: the cells that build the controls read it once and must not run again when it changes. `event`
    # counts the log choices and map draws; `shown` is the last event whose stop was announced to the panel.
    guide_now = {
        "progress": guide_kit.Progress.from_json(_saved) if _saved else guide_kit.Progress(),
        "reached": None, "message": "", "event": 0, "shown": 0,
    }
    # Raised after every log choice and map draw: the cell that sets the panel runs again.
    get_guide_event, set_guide_event = mo.state(0)
    # The controls as they are now (set by the cell under the map settings), so the road moves before Refresh is pressed.
    get_now, set_now = mo.state(None)

    def guide_event(handle, *args):
        """A log choice (`guide_kit.on_log`) or a map draw (`guide_kit.on_map`): the new progress, the stop reached and the message."""
        progress, reached, message = handle(guide_now["progress"], stops, *args)
        guide_now.update(progress=progress, reached=reached, message=message, event=guide_now["event"] + 1)
        set_guide_event(guide_now["event"])

    return adapter, get_guide_event, get_now, guide_event, guide_now, progress_file, record, set_now, state_of


@app.cell(hide_code=True)
def _(ProvenancePanel, stops, tutorial_adapter):
    # The side panel shows the recorded annotations stop by stop; the student writes none. The notebook says where the student is.
    panel = ProvenancePanel(source=tutorial_adapter, mode="guide", auto_refresh=False, tabs=["curated"])
    panel.guide_stops(
        "Tutorial · Process maps",
        [{"id": s.id, "title": s.title, "goal": s.goal, "annotations": list(s.annotations)} for s in stops],
    )
    return (panel,)


@app.cell(hide_code=True)
def _(mo, panel):
    # mo.sidebar(...) has to be the last bare expression of its cell to render
    mo.sidebar(panel.sidebar())
    return


@app.cell(hide_code=True)
def _(guide_event, guide_kit, guide_now, kit, mo, set_now):
    # The event logs of this notebook (places in the repository). A first start has no log chosen: choosing the DFG example is the
    # first stop. A reload comes back to the log that was chosen. Choosing a log builds the table, the time frame and the map
    # settings again for it, and draws its first map.
    LOGS = {"DFG example": "data/dfg-example.xes", "Sepsis cases": "data/SepsisCases2020EventLog.xes"}

    def _chosen(path):
        if path is None:
            set_now(None)
        else:
            guide_event(guide_kit.on_log, path)

    log_picker = mo.ui.dropdown(
        options=LOGS,
        value={path: label for label, path in LOGS.items()}.get(guide_now["progress"].log),
        label="Choose an event log",
        allow_select_none=True,
        on_change=_chosen,
    )
    kit.guide_mark(mo, "log", log_picker)
    return LOGS, log_picker


@app.cell(hide_code=True)
def _(ak, kit, log_picker, mo, project_file, record):
    # The chosen log, a recorded step of its own, then loaded. The step records the name of the file, not a folder of somebody's
    # computer. Colons in column names become underscores, as in the other notebooks.
    log_name = log_picker.value
    mo.stop(log_name is None, mo.md("*Choose an event log to start.*"))
    record(["log_name"], kit.choose_log, log_name)

    def load_log(name):
        return ak.load_log(project_file(name))

    event_log = record(["event_log"], load_log, log_name)
    mo.md(f"**{len(event_log):,}** events of **{event_log[ak.CASE_ID].nunique():,}** cases loaded.")
    return event_log, log_name


@app.cell(hide_code=True)
def _(ak, du, event_log, mo, show_table, state_of):
    # The table is where the filter of the map is set: its column filters are the filter of the map, and Refresh visualization takes
    # them (`ak.table_filters`). A filter in the browser runs no cell, so the table is watched (`ak.watch_filters`): until it is
    # filtered in this session, Refresh keeps the filter the map was last drawn with.
    event_table = ak.watch_filters(du.table(event_log, page_size=5))
    mo.vstack([
        mo.md("## Event log"),
        show_table(event_table, artifact_id=state_of("event_log"), artifact_name="event_log"),
        mo.md("Filter the table with the menu of a column; the map uses the filter when you press Refresh visualization."),
    ])
    return (event_table,)


@app.cell(hide_code=True)
def _(ak, event_log, guide_now, kit, log_name, mo):
    # The controls are built from the whole log, not from what the filter keeps: a change of the filter does not make them again
    # (and lose what was set). The map and the counts are drawn from the filtered log; an activity that the filter left out is named
    # under the map.
    # "Group events by": the attributes whose values can make up a path; the case id is the normal one
    explorer_notions = {("Case ID" if c == ak.CASE_ID else c): c for c in ak.path_attribute_options(event_log)}

    # The explorer starts on the 5 most frequent activities, a map small enough to read at once. A log with 5 activities or fewer
    # (the DFG example log) starts on all of them, which the controls call None.
    def first_activities(column):
        top = sorted(event_log[column].value_counts().index[:5])
        return None if len(top) == event_log[column].nunique() else top

    # drawn: what the map shows (changed by Refresh). A reload comes back to the map last drawn of this log; a log chosen now starts
    # from its first map, without a filter.
    _saved = guide_now["progress"]
    _resumed = _saved.drawn if _saved.log == log_name and _saved.drawn else {}
    _options = ak.activity_column_options(event_log)
    if _resumed.get("activity_column", ak.ACTIVITY) not in _options:
        _resumed = {}
    initial_settings = kit.normalise_settings(
        {
            "activities": first_activities(ak.ACTIVITY),
            "case_notion": ak.CASE_ID,
            "activity_column": ak.ACTIVITY,
            "time_frame": None,  # None is the whole log
            "filter": [],  # the column filters of the table, taken by Refresh
            **_resumed,
        }
    )
    # "Activity column": the column whose values are the nodes of the map
    activity_column_dropdown = mo.ui.dropdown(
        options=_options, value=initial_settings["activity_column"], label="Activity column", allow_select_none=False,
    )
    # "Time frame": only the cases that lie completely inside it are drawn. The slider is a control of its own, so choosing another
    # activity column does not move it.
    map_time_frame = ak.time_frame(event_log, ak.CASE_ID, ak.TIMESTAMP)
    _stop = map_time_frame["stop"]
    _window = ak.time_frame_window(initial_settings["time_frame"], _stop)
    time_frame_slider = mo.ui.range_slider(
        start=0, stop=_stop, step=1, value=_window or [0, _stop], full_width=True, debounce=True,
        label=f"Time frame in {'days' if map_time_frame['unit'] == 'D' else 'hours'} after {map_time_frame['start']}",
    )
    get_drawn, set_drawn = mo.state(initial_settings)
    # The last filter that was recorded, so the same filter is not recorded again at every Refresh (`ak.record_filter`)
    filter_memo = {}
    # Set by Refresh and Clear filter, read by the cell that draws the map: a map the student asked for is compared with the stop.
    # The first map of a log, and the map drawn again after a reload, are not.
    draw_requests = {}

    def _clear_filter(_):
        draw_requests["asked"] = True
        set_drawn(lambda d: {**d, "filter": []})

    # "Clear filter": draws the map from the whole log. Shown while a kept filter is one that the table does not show.
    clear_filter_button = mo.ui.button(label="Clear filter", on_click=_clear_filter)
    # The controls that do not depend on the activity column (see `kit.KEPT_CONTROLS`), as the student last set them. A plain dict,
    # not a state: it is filled by the cell below and read by the cell that builds the controls, which must not run again when it
    # changes (it also keeps the selected activities and the fold rows, for as long as the activity column is the same one).
    kept_controls = {}
    # "Add fold" raises a counter; the cell that builds the controls reads it and makes the controls again with one more fold row.
    get_fold_adds, set_fold_adds = mo.state(0)
    add_fold_button = mo.ui.button(label="Add fold", on_click=lambda _: set_fold_adds(lambda n: n + 1))
    return activity_column_dropdown, add_fold_button, clear_filter_button, draw_requests, explorer_notions, filter_memo, first_activities, get_drawn, get_fold_adds, initial_settings, kept_controls, map_time_frame, set_drawn, time_frame_slider


@app.cell(hide_code=True)
def _(activity_column_dropdown, event_log, explorer_notions, first_activities, get_fold_adds, initial_settings, kept_controls, kit, mo):
    # Choosing another activity column builds the activity picker (and the folds) again for that column; the map is not drawn again
    # until Refresh is pressed. The other controls keep what the student set (`kept_controls`, empty the first time this runs).
    activity_column = activity_column_dropdown.value
    explorer_names = sorted(event_log[activity_column].dropna().unique())
    if activity_column == initial_settings["activity_column"]:
        draft_settings = initial_settings
    else:
        draft_settings = kit.normalise_settings(
            {
                "activities": first_activities(activity_column),
                "case_notion": initial_settings["case_notion"],
                "activity_column": activity_column,
                "time_frame": initial_settings["time_frame"],
            }
        )
    # The folds are optional: a row for each fold of the settings, and one more for every click on "Add fold". What was typed in the
    # rows and the selected activities stay while the column stays.
    map_controls = kit.build_map_controls(mo, explorer_names, draft_settings, explorer_notions, kept_controls, activity_column, get_fold_adds())
    return activity_column, explorer_names, map_controls


@app.cell(hide_code=True)
def _(activity_column, kept_controls, kit, map_controls):
    # Runs whenever a control changes: remembers the controls that survive a change of the activity column, and the activities and
    # folds that survive adding a fold row. Shows nothing.
    kept_controls.update(kit.kept_controls_of(map_controls.value))
    kept_controls.update(kit.kept_column_controls_of(map_controls.value, activity_column))
    return


@app.cell(hide_code=True)
def _(activity_column, ak, draw_requests, event_table, explorer_names, get_drawn, kit, map_controls, map_time_frame, mo, set_drawn, time_frame_slider):
    # The filter is the table's, once the student has filtered the table in this session; until then the map keeps its filter (one
    # drawn before a reload: the table cannot show it again).
    def _refresh(_):
        draw_requests["asked"] = True
        set_drawn({
            **kit.settings_from(map_controls.value, explorer_names), "activity_column": activity_column,
            "time_frame": ak.time_frame_window(time_frame_slider.value, map_time_frame["stop"]),
            "filter": ak.table_filters(event_table) if ak.table_was_filtered(event_table) else get_drawn().get("filter", []),
        })

    refresh_button = mo.ui.button(label="Refresh visualization", kind="success", on_click=_refresh)
    return (refresh_button,)


@app.cell(hide_code=True)
def _(adapter, ak, event_log, filter_memo, get_drawn, map_time_frame, record):
    # The log the map is drawn from: what the filter of the drawn settings keeps. A filter is a recorded step (`filter_log`). No
    # filter is no step, until the history has a filter.
    drawn_filter = get_drawn().get("filter") or []
    map_log, _ = ak.record_filter(record, adapter, event_log, drawn_filter, filter_memo)
    # Where the time frame counts from: the start of the whole log, whose slider it is, also when the log is filtered. None is the
    # log's own start.
    map_origin = ak.window_origin(map_time_frame) if map_log is not event_log else None
    return drawn_filter, map_log, map_origin


@app.cell(hide_code=True)
def _(ak, map_log, map_origin, map_time_frame, mo, time_frame_slider):
    # The time frame is a section of its own, before the settings of the map: it limits the log that every map is drawn from.
    # The count follows the slider at once (and counts what the filter keeps); the map changes only when Refresh is pressed.
    _cases, _events = ak.cases_in_time_frame(map_log, ak.time_frame_window(time_frame_slider.value, map_time_frame["stop"]), map_origin)
    mo.vstack([
        mo.md("## Time frame"),
        mo.md("Only the cases that lie completely in the time frame are drawn. A shorter time frame makes a smaller map."),
        time_frame_slider,
        mo.md(f"**{_cases:,}** cases and **{_events:,}** events lie completely in this time frame."),
    ])
    return


@app.cell(hide_code=True)
def _(activity_column, activity_column_dropdown, add_fold_button, ak, explorer_names, explorer_notions, get_drawn, kit, map_controls, map_time_frame, mo, refresh_button, time_frame_slider):
    _window = ak.time_frame_window(time_frame_slider.value, map_time_frame["stop"])
    # (the table's filter triggers nothing, so the status cannot see it: the line under the table says so)
    _current = {
        **kit.settings_from(map_controls.value, explorer_names), "activity_column": activity_column, "time_frame": _window,
        "filter": get_drawn().get("filter", []),
    }
    mo.vstack([
        mo.md("## Map settings"),
        kit.controls_layout(
            mo, map_controls, mo.md(""), refresh_button,
            kit.refresh_status(mo, _current, get_drawn()), show_case_notion=len(explorer_notions) > 1,
            activity_column=activity_column_dropdown, add_fold=add_fold_button,
            mark=lambda name, element: kit.guide_mark(mo, name, element),  # the controls the road can point at
        ),
    ])
    return


@app.cell(hide_code=True)
def _(activity_column, ak, event_log, explorer_names, get_drawn, kit, log_name, map_controls, map_time_frame, set_now, time_frame_slider):
    # Shows nothing: tells the guide the controls as they are now (the filter is the drawn one: a filter in the table runs no cell).
    set_now({
        "log": log_name, "frame": event_log, "names": explorer_names,
        "now": {
            **kit.settings_from(map_controls.value, explorer_names), "activity_column": activity_column,
            "time_frame": ak.time_frame_window(time_frame_slider.value, map_time_frame["stop"]),
            "filter": get_drawn().get("filter", []),
        },
    })
    return


@app.cell(hide_code=True)
def _(ak, draw_requests, event_log, get_drawn, guide_event, guide_kit, kit, map_log, map_origin, mo, record):
    _settings = get_drawn()
    _asked = draw_requests.pop("asked", False)  # a map the student asked for (Refresh or Clear filter)
    _problems = kit.fold_problems(_settings)
    mo.stop(bool(_problems), mo.callout(mo.md("  \n".join(_problems)), kind="danger"))
    mo.stop(_settings["activities"] == [], mo.callout(mo.md("Select at least one activity."), kind="warn"))
    path_column = _settings["case_notion"]  # "Group events by": the attribute whose values make up a path
    drawn_activity_column = _settings.get("activity_column", ak.ACTIVITY)
    drawn_time_frame = _settings.get("time_frame")  # None is the whole log
    # the map is drawn from what the filter keeps: it must still have the columns that make up the paths and the nodes
    _problem = ak.filter_problem(event_log, map_log, needed=[path_column, drawn_activity_column])
    mo.stop(_problem is not None, mo.callout(mo.md(_problem or ""), kind="warn"))
    mo.stop(
        ak.cases_in_time_frame(map_log, drawn_time_frame, map_origin)[0] == 0,
        mo.callout(mo.md("No case lies completely within the time frame. Widen it and press Refresh visualization."), kind="warn"),
    )
    try:
        # every map you ask for is a recorded step: first the log with that attribute as the case, then the map of it
        lcm_log = record(
            ["lcm_log"], ak.to_lcm_log, map_log, *ak.lcm_log_arguments(path_column, drawn_activity_column, drawn_time_frame, map_origin)
        )
        map_figure, map_meta = record(
            ["map_figure", "map_meta"], kit.draw_map,
            lcm_log, _settings["activities"], _settings["map_type"], _settings["allow_loops"],
            _settings["show_empty"], _settings["folds"], "application", 900,  # the log's own case column is now the chosen attribute
            room=(100, 140, 110),  # the rings of the loops reach above, below and left of the nodes: with less room they are cut off
            layout="traces",  # the most frequent trace is a straight band from the start, as in the recorded tutorial
        )
    except ValueError as _error:
        _available = ", ".join(f"`{a}`" for a in sorted(lcm_log["concept:name"].unique()))
        _occur = f" The activities that occur when events are grouped by `{path_column}` are: {_available}." if _available else ""
        mo.stop(True, mo.callout(mo.md(f"{_error}{_occur}"), kind="danger"))
    if _asked:
        # the map the student asked for is compared with the next stop of the road
        guide_event(guide_kit.on_map, event_log, _settings, sorted(event_log[drawn_activity_column].dropna().unique()))
    return drawn_activity_column, drawn_time_frame, map_figure, map_meta, path_column


@app.cell(hide_code=True)
def _(ak, clear_filter_button, drawn_activity_column, drawn_filter, drawn_time_frame, event_log, event_table, kit, map_figure, map_log, map_meta, map_time_frame, mo, path_column, pd, show_chart, state_of):
    _filter = mo.md("")
    if drawn_filter:
        _filter = mo.md(
            f"**Filter:** {ak.filter_words(drawn_filter)} · {map_log[ak.CASE_ID].nunique():,} of "
            f"{event_log[ak.CASE_ID].nunique():,} cases are kept ({len(map_log):,} events)."
        )
        if not ak.table_was_filtered(event_table):  # a kept filter: the table does not show it
            _filter = mo.vstack([
                mo.hstack([_filter, clear_filter_button], justify="start", align="center"),
                mo.md("The table does not show this filter after a reload. Filter the table again to change it, or clear it."),
            ])
    mo.vstack([
        mo.md(kit.describe_settings(map_meta["settings"])),
        mo.md(f"**Group events by:** `{path_column}`" if path_column != ak.CASE_ID else ""),
        mo.md(f"**Activity column:** `{drawn_activity_column}`" if drawn_activity_column != ak.ACTIVITY else ""),
        mo.md(
            "**Time frame:** " + " to ".join(
                (map_time_frame["start"] + pd.Timedelta(w, map_time_frame["unit"])).strftime("%Y-%m-%d %H:%M") for w in drawn_time_frame
            ) if drawn_time_frame else ""
        ),
        _filter,
        mo.md(kit.describe_map(map_meta)),
        mo.callout(
            mo.md(f"No event of these has a value for the attribute that makes up a path, so not drawn: {', '.join(f'`{a}`' for a in map_meta['left_out'])}."),
            kind="neutral",
        ) if map_meta["left_out"] else mo.md(""),
        show_chart(mo.as_html(map_figure), artifact_id=state_of("map_figure"), artifact_name="process_map"),
    ])
    return


@app.cell(hide_code=True)
def _(get_guide_event, get_now, guide_kit, guide_now, panel, progress_file, stops):
    # Runs after every log choice and map draw, and whenever a control changes: saves the progress and tells the panel which stop
    # is next, what leads to it, and (once per stop) that a stop was reached.
    get_guide_event()
    _progress = guide_now["progress"]
    progress_file.write_text(_progress.to_json(), encoding="utf8")
    _now = get_now() or {}
    _next = guide_kit.next_step(
        _progress, stops, _now.get("now") or {}, _now.get("log"), _now.get("frame"), _now.get("names") or [],
    )
    _message = guide_now["message"]
    if not _message and _progress.current >= len(stops):
        _message = "You have reached every stop of the tutorial. Their annotations are under Annotations found."
    panel.guide_at(_progress.current, _next, _message)
    panel.guide_counts(_progress.steps, _progress.detours)
    if guide_now["reached"] is not None and guide_now["shown"] != guide_now["event"]:
        guide_now["shown"] = guide_now["event"]
        panel.guide_reached(guide_now["reached"])
    return


if __name__ == "__main__":
    app.run()
