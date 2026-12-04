"""`05_assignment-performance.py`: the performance assignment, opened in marimo's own kernel (as `marimo run` opens it, without the
browser) on a small made-up log, so that a test can use it as a student does: filter a table, choose a tab, click in a legend, close
it and open it again. Never the loan data and never the course server."""
import asyncio
import html
import re
import shutil
import subprocess
import sys
import warnings
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOKS = ROOT / "notebooks"
NAME = "05_assignment-performance.py"
for _folder in ("lib", ".", "vendor"):
    sys.path.insert(0, str(NOTEBOOKS / _folder))
sys.path.insert(0, str(ROOT / "tests"))
import initial_analysis_kit as ak  # noqa: E402
import performance_record as pr  # noqa: E402
from test_performance_notebook import small_log  # noqa: E402

pytest.importorskip("marimo")
warnings.filterwarnings("ignore")


class Page:
    """The notebook, opened. `page[name]` is a variable of it; `choose`, `click`, `use_table` and `use_chart` do what the page does."""

    def __init__(self, notebook: Path):
        from marimo._ast.load import load_app
        from marimo._config.config import DEFAULT_CONFIG
        from marimo._messaging.types import KernelStreams, NoopStream
        from marimo._runtime.commands import AppMetadata, ExecuteCellCommand
        from marimo._runtime.context.kernel_context import initialize_kernel_context
        from marimo._runtime.patches import create_main_module
        from marimo._runtime.runner.hooks import create_default_hooks
        from marimo._runtime.runtime import Kernel
        from marimo._session.model import SessionMode

        self.outputs, self.ran, self._queue = {}, [], []
        hooks = create_default_hooks()

        def seen(cell, context, result):
            self.ran.append(cell.cell_id)
            self.outputs[cell.cell_id] = getattr(result.output, "text", "") or ""

        hooks.add_post_execution(seen)
        streams = KernelStreams(stream=NoopStream(), stdout=None, stderr=None, stdin=None)
        cells = list(load_app(str(notebook))._cell_manager.valid_cells())
        self.kernel = Kernel(
            cell_configs={}, app_metadata=AppMetadata({}, {}, argv=None, filename=str(notebook), app_config=None), streams=streams,
            module=create_main_module(str(notebook), None), user_config=DEFAULT_CONFIG, enqueue_control_request=self._queue.append, hooks=hooks,
        )
        self.context = initialize_kernel_context(kernel=self.kernel, streams=streams, virtual_file_storage=None, mode=SessionMode.RUN)
        self._do(self.kernel.run([ExecuteCellCommand(cell_id=cell_id, code=cell._cell.code) for cell_id, cell in cells]))

    def _do(self, work):
        self.ran.clear()
        done = asyncio.run(work)
        while self._queue:
            self._queue.clear()
            asyncio.run(self.kernel.run_stale_cells())
        failed = {cell: repr(error) for cell, error in self.kernel.errors.items()}
        failed |= {
            cell: repr(impl.exception) for cell, impl in self.kernel.graph.cells.items()
            if getattr(impl, "exception", None) is not None and "Stop" not in type(impl.exception).__name__
        }
        assert not failed, failed
        return done

    def close(self):
        from marimo._runtime.context.types import teardown_context

        self["adapter"].settle()
        self["panel"].stop_auto_refresh()  # the next page does not wait for the polls of this one
        teardown_context()

    def __getitem__(self, name):
        return self.kernel.globals[name]

    def __contains__(self, name):
        return name in self.kernel.globals

    def choose(self, name, value):
        """The control `name` (a variable of the notebook, or the element itself) is set to `value`, as its page sends it."""
        from marimo._runtime.commands import UpdateUIElementCommand

        element = self[name] if isinstance(name, str) else name
        if type(element).__name__ == "dropdown":
            value = [value]
        elif type(element).__name__ == "tabs":
            value = str(element._tab_keys.index(value))
        self._do(self.kernel.set_ui_element_value(UpdateUIElementCommand(object_ids=[element._id], values=[value]), notify_frontend=False))

    def click(self, name):
        self.choose(name, 1)

    def shown(self, text) -> str:
        """The output of the one cell that shows `text`."""
        found = [output for output in self.outputs.values() if text in output]
        assert len(found) == 1, f"{text!r} is in {len(found)} outputs"
        return found[0]

    def table(self, name):
        """The table shown as `name`."""
        output = self.shown(f'class="pw-annotatable" data-pw-artifact-id="{self.artifact(name)}" data-pw-artifact-name="{name}"')
        ids = re.findall(r"object-id=(?:'|\")([^'\"]+)(?:'|\")", output[output.index(f'data-pw-artifact-name="{name}"'):])
        return self.context.ui_element_registry.get_object(ids[0])

    def artifact(self, name) -> str:
        """What an annotation about the element `name` is attached to on the page: its `artifact_id`."""
        ids = [found for output in self.outputs.values() for found in re.findall(
            rf'class="pw-annotatable" data-pw-artifact-id="([^"]+)" data-pw-artifact-name="{name}"', output)]
        assert len(ids) == 1, f"{name} is shown {len(ids)} times"
        return ids[0]

    def now(self, artifact) -> list:
        """(state, view) of every `now_as` on the page for this artifact."""
        tags = [tag for output in self.outputs.values() for tag in re.findall(rf'<span hidden data-pw-now-for="{artifact}"[^>]*>', output)]
        views = [re.search(r'data-pw-view-recorded="([^"]*)"', tag) for tag in tags]
        return [(re.search(r'data-pw-artifact-id="([^"]+)"', tag)[1], view and html.unescape(view[1])) for tag, view in zip(tags, views)]

    def use_table(self, name, filters=(), query="", sort=()):
        """The student sets the filters, the search and the sort of a table (all of them: what is left out is cleared)."""
        from marimo._runtime.commands import InvokeFunctionCommand

        arguments = {"page_size": 5, "page_number": 0, "query": query, "sort": list(sort)}
        arguments["filters"] = {"type": "group", "operator": "and", "negate": False, "children": list(filters)}
        status, _, found = self._do(self.kernel.function_call_request(InvokeFunctionCommand(
            function_call_id="call", namespace=self.table(name)._id, function_name="search", args=arguments)))
        assert found and status.code == "ok", status

    def use_chart(self, state, view):
        """The page reports the legend and zoom of the chart drawn as `state`."""
        views = {**(self["figure_views"].value.get("views") or {}), state: view}
        self.choose("figure_views", {"views": views})

    def steps(self) -> list:
        self["adapter"].settle()
        return [step["func_name"] for step in ak._stored_steps(self["rt"])]


@pytest.fixture(scope="module")
def notebook(tmp_path_factory):
    """A copy of the notebooks folder with the small log as the loan log."""
    copy = tmp_path_factory.mktemp("assignment") / "notebooks"
    ignored = shutil.ignore_patterns("*.parquet", "*.sha256", "*.xes", "__pycache__", "__marimo__", "histories", "provenance")
    shutil.copytree(NOTEBOOKS, copy, ignore=ignored)
    small_log().to_parquet(copy / ak.DHANA)
    return copy / NAME


@pytest.fixture
def opened(notebook, tmp_path, monkeypatch):
    """Opens the notebook on the student's folder; opening it again closes it first."""
    monkeypatch.setenv("PMPROV_SYNC_URL", "")
    monkeypatch.setenv("PMPROV_DIR", str(tmp_path / "work"))
    pages = []

    def open_it() -> Page:
        if pages:
            pages.pop().close()
        pages.append(Page(notebook))
        return pages[-1]

    yield open_it
    if pages:
        pages.pop().close()


def is_one_of(column, *values):
    return ak.case_filter(list(values), column)


LONGEST_FIRST = [{"by": "duration", "descending": True}]
FIRST_STEPS = ["load_event_log", "case_table", "keep_cases", "events_tab", "global_attributes", "rework_tab", "rework_lifecycle", "rework_occurrences",
               "arrival_chart", "activity_heatmap", "case_load_chart", "delay_histogram", "performance_spectrum"]


def source():
    return (NOTEBOOKS / NAME).read_text(encoding="utf8")


# --- the notebook as it is opened ------------------------------------------------------------------------------------------------


def test_the_notebook_passes_marimo_check():
    done = subprocess.run([sys.executable, "-m", "marimo", "check", "--strict", str(NOTEBOOKS / NAME)], capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr


def test_only_the_loan_log_and_no_thesis():
    text = source()
    assert "log_picker" not in text and "ak.DHANA" in text
    for other in ("DomesticDeclarations", "Sepsis", "declaration", "BPI Challenge"):
        assert other not in text, other
    assert "thesis" not in text.lower() and 'css_file="05_assignment-performance.css"' in text
    assert "05_assignment-performance.py" in (NOTEBOOKS / "05_assignment-performance.css").read_text(encoding="utf8")


def test_every_choice_is_recorded_under_a_name_settings_of_can_read():
    for call in re.findall(r"pr\.choice, (\w+)=", source()):
        assert call not in ("view", "settings", "window_and_filter")
    assert "figure=" not in source()  # a picture drawn by kaleido for every chart would make the page slow


def test_the_case_log_says_how_each_application_ended(opened):
    page = opened()
    outcomes = page["case_log"].set_index(ak.CASE_ID)["application_outcome"]
    assert outcomes.dropna().to_dict() == {
        "Application_1": "A_Pending", "Application_2": "A_Pending", "Application_3": "A_Denied", "Application_4": "A_Pending",
        "Application_6": "A_Cancelled",
    }
    assert pd.isna(outcomes["Application_5"])
    assert "application_outcome" in page.table("case_table").data.columns


def test_a_new_history_has_a_step_for_each_thing_that_is_shown_and_opening_it_again_adds_none(opened):
    page = opened()
    first = page.steps()
    assert sorted(first) == sorted(FIRST_STEPS)
    for name in ("case_table", "global_attributes", "rework_occurrences"):
        assert page["adapter"].get_tree().nodes[page.artifact(name)].operation.name == name
        assert page.now(page.artifact(name)) == []
    artifact = page.artifact("case_table")
    page = opened()
    assert page.steps() == first and page.artifact("case_table") == artifact


def test_a_cell_that_runs_again_adds_no_step(opened):
    page = opened()
    first, artifacts = page.steps(), [page.artifact(name) for name in ("case_table", "global_attributes", "rework_occurrences")]
    page.choose("case_window_slider", [0, page["time_frame"]["stop"]])  # the same value: every cell that reads it runs
    assert len(page.ran) > 5
    assert page.steps() == first
    assert [page.artifact(name) for name in ("case_table", "global_attributes", "rework_occurrences")] == artifacts


def test_the_events_kept_are_never_stored(opened, tmp_path, monkeypatch):
    """Only the first rows of a table are stored; the kept events, which are the whole log again, neither as output nor as argument."""
    monkeypatch.setattr(pr, "ROWS_STORED", 3)
    page = opened()
    page.use_table("case_table", is_one_of("application_outcome", "A_Pending", "A_Denied"))
    page.choose("events_tab", "Raw Events")
    assert 10 < len(page["event_log"]) < len(small_log())
    page["adapter"].settle()
    stored = [pd.read_parquet(file) for file in (tmp_path / "work" / "artifacts").rglob("*.parquet")]
    assert sorted(len(frame) for frame in stored if ak.ACTIVITY in frame.columns) == [3, 3, 3, len(small_log())]


# --- the filter of the log -------------------------------------------------------------------------------------------------------


def test_a_filter_of_the_case_log_keeps_its_cases_at_once_and_is_one_step(opened):
    page = opened()
    artifact = page.artifact("case_table")
    page.ran.clear()
    page.use_table("case_table", is_one_of("application_outcome", "A_Denied"))
    assert list(page["kept_case_log"][ak.CASE_ID]) == ["Application_3"] and set(page["event_log"][ak.CASE_ID]) == {"Application_3"}
    # the table itself is not drawn again: the student is using it
    assert page.artifact("case_table") == artifact
    steps = page.steps()
    assert steps.count("case_table") == 2 and steps.count("keep_cases") == 2
    (now, _), = page.now(artifact)  # one: an annotation about the table is about what it shows now
    assert now == page["state_of"]("case_table") != artifact
    assert page["adapter"].get_tree().nodes[now].params["view"].count("A_Denied") == 1
    assert pr.settings_of(page["adapter"], "keep_cases")["filters"] == is_one_of("application_outcome", "A_Denied")


def test_sorting_the_case_log_is_recorded_but_draws_nothing_else_again(opened):
    page = opened()
    occurrences = page.artifact("rework_occurrences")
    page.use_table("case_table", sort=LONGEST_FIRST)
    assert len(page.ran) == 1
    steps = page.steps()
    assert steps.count("case_table") == 2 and steps.count("keep_cases") == 1
    assert page.artifact("rework_occurrences") == occurrences


def test_a_filter_set_and_taken_back_and_set_again_is_three_steps(opened):
    page = opened()
    denied = is_one_of("application_outcome", "A_Denied")
    for filters in (denied, [], denied):
        page.use_table("case_table", filters)
    assert page.steps().count("keep_cases") == 4  # the whole log, denied, the whole log, denied
    assert len(page.now(page.artifact("case_table"))) == 1


def test_the_time_frame_narrows_the_cases_and_comes_back(opened):
    page = opened()
    page.choose("case_window_slider", [10, 19])
    expected = ak._events_in_time_frame(small_log(), [10, 19], page["window_origin"])[ak.CASE_ID].unique()
    assert list(page["kept_case_log"][ak.CASE_ID]) == list(expected) == ["Application_4", "Application_5"]
    assert set(page["event_log"][ak.CASE_ID]) == set(expected) == set(page.table("case_table").data[ak.CASE_ID])
    steps = page.steps()
    page = opened()
    assert list(page["case_window_slider"].value) == [10, 19] and list(page["kept_case_log"][ak.CASE_ID]) == list(expected)
    assert page.steps() == steps


def test_the_filter_stays_in_force_when_the_notebook_is_opened_again_until_it_is_cleared(opened):
    page = opened()
    page.use_table("case_table", is_one_of("application_outcome", "A_Pending", "A_Denied"), sort=LONGEST_FIRST)
    steps, latest = page.steps(), page["state_of"]("case_table")
    page = opened()
    assert page.steps() == steps
    assert len(page["kept_case_log"]) == 4
    output = page.shown('data-pw-artifact-name="case_table"')
    assert "Filter in force:" in output and "application_outcome is one of A_Pending, A_Denied; sorted by duration, longest first" in output
    # the table shows what the step it stands for shows
    assert page.artifact("case_table") == latest and list(page.table("case_table").data[ak.CASE_ID])[0] == "Application_1"
    assert len(page.table("case_table").data) == 4

    # what the student adds narrows it further, and is saved with it
    page.use_table("case_table", is_one_of("application_outcome", "A_Denied"))
    assert list(page["kept_case_log"][ak.CASE_ID]) == ["Application_3"]
    page = opened()
    assert list(page["kept_case_log"][ak.CASE_ID]) == ["Application_3"]

    page.click("clear_case_table")
    assert len(page["kept_case_log"]) == 6 == len(page.table("case_table").data)
    assert "Filter in force:" not in page.shown('data-pw-artifact-name="case_table"')
    page = opened()
    assert len(page["kept_case_log"]) == 6


def test_a_new_time_frame_keeps_the_filter(opened):
    page = opened()
    page.use_table("case_table", is_one_of("application_outcome", "A_Pending"))
    page.choose("case_window_slider", [10, 60])
    assert list(page["kept_case_log"][ak.CASE_ID]) == ["Application_4"]
    assert "Filter in force:" in page.shown('data-pw-artifact-name="case_table"')


def test_a_filter_that_keeps_no_case_says_so_and_can_be_cleared(opened):
    page = opened()
    page.use_table("case_table", query="no such case")
    assert "No case is kept." in page.shown("No case is kept.") and "event_log" not in page
    page = opened()
    page.shown("No case is kept.")
    page.click("clear_case_table")
    assert len(page["event_log"]) == len(small_log())


def test_a_time_frame_without_a_case_says_so(opened):
    page = opened()
    page.choose("case_window_slider", [0, 1])
    assert "Widen the time frame." in page.shown("No case is kept.")
    page = opened()
    page.shown("No case is kept.")
    page.choose("case_window_slider", [0, page["time_frame"]["stop"]])
    assert len(page["event_log"]) == len(small_log())


# --- the tables ------------------------------------------------------------------------------------------------------------------


EVENT_TABLES = {
    "Global Attributes": "global_attributes", "Local Attributes": "local_attributes", "Case Inspection": "case_inspection",
    "Raw Events": "raw_events",
}


def test_every_tab_shows_its_table_as_a_step_of_its_own_and_comes_back(opened):
    page = opened()
    for tab, name in list(EVENT_TABLES.items())[::-1]:
        page.choose("events_tab", tab)
        assert page["adapter"].get_tree().nodes[page.artifact(name)].operation.name == name
        for other in set(EVENT_TABLES.values()) - {name}:
            assert not any(f'data-pw-artifact-name="{other}"' in output for output in page.outputs.values())
    steps = page.steps()
    page.choose("events_tab", "Case Inspection")  # looked at before, nothing changed since: only the tab is new
    assert page.steps() == [*steps, "events_tab"]
    page = opened()
    assert page["events_tab"].value == "Case Inspection" and page.steps() == [*steps, "events_tab"]


def test_a_tab_that_is_no_longer_there_opens_the_first_one(opened):
    page = opened()
    page["record"](["events_shown"], pr.choice, tab="Case Log", name="events_tab")  # a tab of an earlier version
    page = opened()
    assert page["events_tab"].value == "Global Attributes" and page.artifact("global_attributes")


TABLES = [  # strip, tab, the name of its table, its "Clear" button
    ("events_tab", "Global Attributes", "global_attributes", "clear_global"), ("events_tab", "Local Attributes", "local_attributes", "clear_local"),
    ("events_tab", "Case Inspection", "case_inspection", "clear_inspection"),
    ("events_tab", "Raw Events", "raw_events", "clear_raw"), ("rework_tab", "Occurrences per case", "rework_occurrences", "clear_occurrences"),
    ("rework_tab", "Most in one case", "rework_most", "clear_most"),
]


def test_what_is_done_in_a_table_is_recorded_told_and_cleared(opened):
    page, rows, latest = opened(), {}, {}
    for strip, tab, name, _ in TABLES:
        page.choose(strip, tab)
        artifact, rows[name] = page.artifact(name), len(page.table(name).data)
        before = page.steps()
        page.use_table(name, query="1", sort=[{"by": page.table(name).data.columns[0], "descending": True}])
        assert page.artifact(name) == artifact and len(page.now(artifact)) == 1, name
        assert page.steps() == [*before, name]
        latest[name] = page["state_of"](name)
    steps = page.steps()

    page = opened()
    assert page.steps() == steps
    for strip, tab, name, clear in TABLES[::-1]:
        page.choose(strip, tab)
        assert page.artifact(name) == latest[name], name  # nothing is recorded again, also not in a tab that was not open at first
        output = page.shown(f'data-pw-artifact-name="{name}"')
        assert "As you left it:" in output and "search &quot;1&quot;" in output
        before = page.steps()
        page.click(clear)
        assert "As you left it:" not in page.shown(f'data-pw-artifact-name="{name}"') and len(page.table(name).data) == rows[name]
        assert page.steps() == [*before, name]


def test_a_table_keeps_its_view_when_its_tab_is_opened_again(opened):
    page = opened()
    page.choose("events_tab", "Raw Events")
    page.use_table("raw_events", is_one_of(ak.ACTIVITY, "A_Submitted"))
    steps = page.steps()
    page.choose("events_tab", "Case Inspection")
    page.choose("events_tab", "Raw Events")
    assert set(page.table("raw_events").data[ak.ACTIVITY]) == {"A_Submitted"}
    assert page.steps() == [*steps, "events_tab", "case_inspection", "events_tab"]


def test_the_choices_of_the_event_tables_come_back(opened):
    page = opened()
    page.choose("events_tab", "Local Attributes")
    page.choose("activity_multiselect", ["A_Submitted", "A_Concept"])
    page.choose("hide_case_features_checkbox", True)
    page.choose("events_tab", "Case Inspection")
    page.choose("inspected_case", "Application_3")
    assert set(page.table("case_inspection").data[ak.CASE_ID]) == {"Application_3"}
    steps = page.steps()
    page = opened()
    assert page["inspected_case"].value == "Application_3"
    assert sorted(page["activity_multiselect"].value) == ["A_Concept", "A_Submitted"] and page["hide_case_features_checkbox"].value is True
    assert page.steps() == steps
    # a case the filter does not keep is replaced by one that is kept, without an error
    page.use_table("case_table", is_one_of("application_outcome", "A_Cancelled"))
    assert page["inspected_case"].value == "Application_6"


def test_no_activity_chosen_is_recorded_too(opened):
    page = opened()
    page.choose("events_tab", "Local Attributes")
    page.choose("activity_multiselect", [])
    page.shown("No activities selected.")
    page = opened()
    assert page["activity_multiselect"].value == []
    page.shown("No activities selected.")


# --- rework ----------------------------------------------------------------------------------------------------------------------


def test_the_rework_choices_come_back(opened):
    page = opened()
    page.choose("rework_lifecycle", True)
    assert "W_Complete application_start" in page["incidence"].columns or "W_Complete application_complete" in page["incidence"].columns
    page.choose("rework_tab", "Distribution")
    page.choose("rework_activity", "A_Submitted_complete")
    assert page["rework_chart"].layout.title.text == "How often A_Submitted_complete happens in a case"
    steps = page.steps()
    page = opened()
    assert page["rework_lifecycle"].value is True and page["rework_tab"].value == "Distribution"
    assert page["rework_activity"].value == "A_Submitted_complete" and page.steps() == steps
    page.choose("rework_lifecycle", False)  # that activity is no longer an option
    assert page["rework_activity"].value in page["incidence"].columns


def test_the_zoom_of_a_chart_is_one_step_and_does_not_draw_it_again(opened):
    zoom, other = '{"ranges": {"xaxis": [0, 1]}}', '{"ranges": {"xaxis": [0, 3]}}'
    page = opened()
    page.choose("rework_tab", "Distribution")
    drawn = page.artifact("rework_chart")
    assert page.steps().count("rework_chart") == 1 and page.now(drawn) == []
    page.use_chart(drawn, "{}")  # a chart that was never changed records nothing
    assert "rework_chart_view" not in page.steps() and page.now(drawn) == []

    page.use_chart(drawn, zoom)
    assert len(page.ran) == 5 and page.steps()[-1] == "rework_chart_view"  # the cell of each chart that records its view, none that draws
    (state, view), = page.now(drawn)
    assert view == zoom and page["adapter"].get_tree().nodes[state].params["view"] == zoom
    steps = page.steps()
    page.use_chart(drawn, zoom)  # the same again
    assert page.steps() == steps and page.now(drawn) == [(state, view)]

    page = opened()  # drawn as it was left
    assert page.steps() == steps and page.artifact("rework_chart") == drawn and page.now(drawn) == [(state, view)]
    page.shown('data-pw-view-applied="{&quot;ranges&quot;')

    for reported in (other, zoom, "{}"):  # A, B, A, and as it was drawn: each is a step
        page.use_chart(drawn, reported)
        assert len(page.now(drawn)) == 1
    assert page.steps() == steps + ["rework_chart_view"] * 3 and page.now(drawn)[0][1] == "{}"


def test_another_chart_starts_without_the_view_of_the_one_before(opened):
    zoom = '{"ranges": {"xaxis": [0, 1]}}'
    page = opened()
    page.choose("rework_tab", "Distribution")
    page.use_chart(page.artifact("rework_chart"), zoom)
    page.choose("rework_activity", "A_Submitted")
    second = page.artifact("rework_chart")
    assert page.now(second) == [] and page.steps().count("rework_chart_view") == 1
    page = opened()
    assert page.artifact("rework_chart") == second and page.now(second) == []
    page.use_chart(second, zoom)  # the same view, of another chart: a step of its own, also after opening the notebook again
    assert page.steps().count("rework_chart_view") == 2
    assert page.now(second)[0][0] == page["adapter"].latest_state_id()


def test_a_filter_draws_the_chart_again_and_a_tab_does_not(opened):
    zoom = '{"ranges": {"xaxis": [0, 1]}}'
    page = opened()
    page.choose("rework_tab", "Distribution")
    drawn = page.artifact("rework_chart")
    page.use_chart(drawn, zoom)
    page.choose("rework_tab", "Most in one case")
    page.choose("rework_tab", "Distribution")
    assert page.artifact("rework_chart") == drawn and len(page.now(drawn)) == 1
    page.use_table("case_table", is_one_of("application_outcome", "A_Pending"))
    assert page.artifact("rework_chart") != drawn and page.now(page.artifact("rework_chart")) == []


def test_a_table_drawn_with_a_view_has_no_column_of_row_numbers(opened):
    """marimo shows an index with gaps or another order as a column "Index0"."""
    page = opened()
    page.use_table("case_table", is_one_of("application_outcome", "A_Pending", "A_Denied"), sort=LONGEST_FIRST)
    page.choose("events_tab", "Raw Events")  # the events kept have gaps too
    page = opened()
    for name, rows in {"case_table": 4, "raw_events": len(page["event_log"])}.items():
        assert page.table(name).data.index.equals(pd.RangeIndex(rows)), name
    # what is done next in it is still about the right rows
    page.use_table("case_table", is_one_of("application_outcome", "A_Denied"))
    assert list(page["kept_case_log"][ak.CASE_ID]) == ["Application_3"]


def test_the_rows_a_table_has_found_are_not_searched_again(opened, monkeypatch):
    """The search of all events takes ten seconds: the step takes the rows marimo's table has found, and they are the same rows."""
    page = opened()
    page.choose("events_tab", "Raw Events")
    for again in range(2):  # the second time the table is drawn with a view
        select, searched = pr._select, []
        with monkeypatch.context() as patch:
            patch.setattr(pr, "_select", lambda frame, view, sort=True: searched.append(view) or select(frame, view, sort))
            page.use_table("raw_events", query=["Application", "A_Con"][again], sort=[[{"by": ak.ACTIVITY, "descending": True}], []][again])
        assert searched == []
        (frame, view, rows) = page["tables"]._kept["raw_events"]
        pd.testing.assert_frame_equal(rows, select(frame, view))
        assert again == 0 or len(rows) == 4
        page.choose("events_tab", "Case Inspection")
        page.choose("events_tab", "Raw Events")


def test_a_hidden_table_keeps_no_rows_of_an_older_filter(opened):
    page = opened()
    page.choose("events_tab", "Raw Events")
    page.choose("events_tab", "Case Inspection")
    assert "raw_events" in page["tables"]._drawn
    page.use_table("case_table", is_one_of("application_outcome", "A_Pending"))
    assert set(page["tables"]._drawn) == {"case_table", "case_inspection", "rework_occurrences"} >= set(page["tables"]._kept)


def test_chosen_activities_that_are_no_longer_offered_give_the_default(opened):
    page = opened()
    page.choose("events_tab", "Local Attributes")
    page["tables"].draw("local_attributes", pd.DataFrame({"a": [1]}), of=page["kept_state"], activities=["gone"], hide_case_attributes=False)
    page = opened()
    assert page["activity_multiselect"].value == page["attribute_classes"]["activity_list"][:1]


# --- the charts ------------------------------------------------------------------------------------------------------------------


CHARTS = ["arrival_chart", "activity_heatmap", "case_load_chart", "delay_histogram", "performance_spectrum"]


def names(figure):
    return [trace.name for trace in figure.data]


def says(figure):
    """What a chart that has nothing to draw says."""
    assert not figure.data
    return figure.layout.annotations[0].text


def settings(page, step):
    return pr.settings_of(page["adapter"], step)


def test_the_charts_come_in_the_order_of_the_lecture():
    places = [source().index(heading) for heading in (
        "### Case Arrival and Closure", "### Activity Heatmap", "### Case Load", "### Delay Histogram", "### Performance Spectrum")]
    assert places == sorted(places) and "(case load visualization by Marcel Hollenstein)" in source()


def test_each_chart_is_a_step_that_can_be_annotated(opened):
    page = opened()
    for name in CHARTS:
        assert page["adapter"].get_tree().nodes[page.artifact(name)].operation.name == name
        assert page.now(page.artifact(name)) == []


def test_colour_by_activity_shows_the_application_activities_first(opened):
    page = opened()
    assert page["arrival_group"].value == "A_ application"
    page.choose("arrival_colour", "Activity")
    assert names(page["arrival_chart"]) and all(name.startswith("A_") for name in names(page["arrival_chart"]))
    page.choose("arrival_group", "All")
    assert set(names(page["arrival_chart"])) == set(small_log()[ak.ACTIVITY])
    page.choose("arrival_group", "W_ workflow")
    page.choose("arrival_colour", "Activity with lifecycle")
    page.choose("arrival_period", "Day")
    assert set(names(page["arrival_chart"])) == {"W_Handle leads_complete", "W_Complete application_start", "W_Complete application_complete"}
    steps = page.steps()
    page = opened()
    assert page.steps() == steps
    assert [page[name].value for name in ("arrival_group", "arrival_colour", "arrival_period")] == ["W_ workflow", "Activity with lifecycle", "D"]


def test_the_group_does_not_touch_the_position_in_the_case(opened):
    page = opened()
    assert sum(sum(trace.y) for trace in page["arrival_chart"].data) == len(small_log())
    page.choose("arrival_column", ak.ACTIVITY)
    assert all(value.startswith("A_") for value in page["arrival_value"].options)
    log = small_log()
    assert sum(sum(trace.y) for trace in page["arrival_chart"].data) == log[ak.ACTIVITY].str.startswith("A_").sum()
    page.choose("arrival_value", "A_Submitted")
    assert sum(sum(trace.y) for trace in page["arrival_chart"].data) == (log[ak.ACTIVITY] == "A_Submitted").sum()
    page = opened()
    assert page["arrival_column"].value == ak.ACTIVITY and page["arrival_value"].value == "A_Submitted"
    page.choose("arrival_group", "O_ offer")  # no longer an option
    assert page["arrival_value"].value is None and page["arrival_value"].options == {"O_Create Offer": "O_Create Offer"}


def test_the_activity_shown_alone_is_recorded_and_comes_back(opened):
    """The user's example: colour by activity, double-click one activity in the legend."""
    alone = '{"only": ["A_Pending"]}'
    page = opened()
    page.choose("arrival_colour", "Activity")
    drawn, steps = page.artifact("arrival_chart"), page.steps()
    page.use_chart(drawn, alone)
    assert page.steps() == [*steps, "arrival_chart_view"] and page.artifact("arrival_chart") == drawn
    (state, view), = page.now(drawn)  # what a note about the chart refers to now
    assert view == alone and page["adapter"].get_tree().nodes[state].operation.name == "arrival_chart_view"

    page = opened()
    assert page.steps() == [*steps, "arrival_chart_view"]
    assert page["arrival_colour"].value == "Activity" and page.now(drawn) == [(state, alone)]
    chart = page.shown(f'data-pw-view="{drawn}"')
    assert 'data-pw-view-applied="{&quot;only&quot;: [&quot;A_Pending&quot;]}"' in chart and "legendonly" in chart

    page.use_table("case_table", is_one_of("application_outcome", "A_Pending"))  # another chart: without that view
    assert page.now(page.artifact("arrival_chart")) == [] and "legendonly" not in page.shown(f'data-pw-view="{page.artifact("arrival_chart")}"')


def test_a_view_is_recorded_for_every_chart_with_a_legend_or_zoom(opened):
    page = opened()
    page.choose("spectrum_source", "A_Create Application")
    page.choose("spectrum_target", "A_Pending")
    zoom = '{"ranges": {"xaxis": [0, 1]}}'
    for name in set(CHARTS) - {"case_load_chart"}:
        drawn, steps = page.artifact(name), page.steps()
        page.use_chart(drawn, zoom)
        assert page.steps() == [*steps, f"{name}_view"] and len(page.now(drawn)) == 1, name


def test_nothing_to_draw_is_said_and_recorded(opened):
    page = opened()
    page.choose("spectrum_source", "A_Create Application")
    page.choose("spectrum_target", "A_Denied")
    page.choose("delay_to", "A_Denied")
    page.choose("arrival_colour", "Activity")
    page.choose("arrival_group", "O_ offer")
    page.choose("heatmap_activity", "A_Denied")
    page.use_table("case_table", is_one_of("application_outcome", "A_Cancelled"))
    assert says(page["arrival_chart"]) == "No O_ offer activity happens in the cases kept."
    assert says(page["activity_heatmap"]).startswith("A_Denied does not happen in ")
    assert says(page["performance_spectrum"]) == "No case kept has A_Denied at or after A_Create Application: choose other activities."
    assert says(page["delay_histogram"]) == "No case kept has both of these activities."
    assert settings(page, "arrival_chart")["group"] == "O_ offer"
    page = opened()
    assert page["arrival_group"].value == "O_ offer" and page["heatmap_activity"].value == "A_Denied"
    page.click("clear_case_table")  # the choices are still there
    assert names(page["arrival_chart"]) == ["O_Create Offer"]


def test_the_choices_of_the_heatmap_come_back(opened):
    page = opened()
    assert page["heatmap_year"].value == "2016"
    page.choose("heatmap_lifecycle", True)
    page.choose("heatmap_activity", "A_Submitted_complete")
    page.choose("heatmap_year", "2017")
    page.choose("heatmap_log_scale", True)
    assert page["activity_heatmap"].layout.title.text == "Occurrences of A_Submitted_complete — 2017"
    steps = page.steps()
    page = opened()
    assert page.steps() == steps
    assert [page[name].value for name in ("heatmap_lifecycle", "heatmap_activity", "heatmap_year", "heatmap_log_scale")] == [
        True, "A_Submitted_complete", "2017", True]
    page.choose("heatmap_lifecycle", False)  # that activity is no longer an option
    assert page["heatmap_activity"].value in set(small_log()[ak.ACTIVITY])


def test_the_choices_of_the_delay_come_back(opened):
    page = opened()
    for name, value in {
        "delay_lifecycle": True, "delay_from": "A_Create Application_complete", "delay_to": "A_Pending_complete", "delay_to_which": "first",
        "delay_from_which": "last", "delay_unit": "hours", "delay_bins": 20,
    }.items():
        page.choose(name, value)
    assert page["delay_histogram"].layout.title.text == "Delay of 3 cases" and len(page["delay_histogram"].data[0].x) == 20
    steps = page.steps()
    page = opened()
    assert page.steps() == steps and settings(page, "delay_histogram") == {
        "lifecycle": True, "from": "A_Create Application_complete", "from_which": "last", "to": "A_Pending_complete", "to_which": "first",
        "unit": "hours", "bins": 20, "of": page["kept_state"]}
    assert page["delay_unit"].value == "h" and page["delay_bins"].value == 20 and page["delay_from_which"].value == "last"


def test_a_delay_that_cannot_be_drawn_is_said(opened):
    page = opened()
    page.choose("delay_to_which", "first")
    assert "the same moment" in says(page["delay_histogram"])
    page.choose("delay_from_which", "last")
    assert len(page["delay_histogram"].data) or "before the start" in says(page["delay_histogram"])
    page.choose("delay_from", "A_Denied")
    page.choose("delay_to", "A_Pending")
    assert says(page["delay_histogram"]) == "No case kept has both of these activities."
    page.choose("delay_to", "A_Create Application")
    assert "before the start" in says(page["delay_histogram"])


def test_the_spectrum_starts_without_activities_and_its_choices_come_back(opened):
    page = opened()
    assert says(page["performance_spectrum"]) == "Choose a source and a target activity to draw the performance spectrum."
    page.choose("spectrum_source", "A_Create Application")
    assert says(page["performance_spectrum"]).startswith("Choose a target")
    page.choose("spectrum_target", "A_Pending")
    page.choose("spectrum_unit", "Relative log time in days")
    assert page["spectrum_total"] == 3
    page.choose("spectrum_limit", 2)
    assert len(page["performance_spectrum"].data[0].x) == 6
    shown = next(html.unescape(output) for output in page.outputs.values() if 'data-pw-artifact-name="performance_spectrum"' in output)
    assert "lines+markers" in html.unescape(shown)  # marimo gives a chart of lines without points the buttons to select them
    assert page["performance_spectrum"].data[0].mode == "lines"  # only the chart on the page
    steps = page.steps()
    page = opened()
    assert page.steps() == steps
    assert [page[name].value for name in ("spectrum_source", "spectrum_target", "spectrum_unit", "spectrum_limit")] == [
        "A_Create Application", "A_Pending", "D", 2]
    page.choose("spectrum_source", "A_Pending")  # from an activity to itself, and it never happens twice
    assert says(page["performance_spectrum"]) == "No case kept has A_Pending twice: choose other activities."


# --- the case load ---------------------------------------------------------------------------------------------------------------


def submit(page, activities):
    page.choose("activity_picker", {"selected": list(activities)})


def fold(page, name, members):
    page.choose("fold_form", {"members": list(members), "name": name})


def shown_by(figure):
    """Activity -> its colour, for the bars of the case load."""
    return {trace.name: trace.marker.color for trace in figure.data if trace.type == "bar"}


def test_every_choice_of_the_case_load_is_one_step_and_comes_back(opened):
    page = opened()
    assert len(page["case_load_choices"]["activities"]) == 5 == len(shown_by(page["case_load_chart"]))
    chosen = ["A_Submitted", "A_Concept", "A_Pending"]
    for change in (
        lambda: submit(page, chosen),
        lambda: page.choose("granularity", "Daily"),
        lambda: page.choose("window_slider", [2, 9]),
        lambda: fold(page, "Early", ["A_Submitted", "A_Concept"]),
        lambda: page.choose(page["colour_inputs"]["A_Pending"], {"color": "#112233"}),
        lambda: page.choose(page["fold_colour_inputs"]["Early"], {"color": "#445566"}),
    ):
        steps = page.steps()
        change()
        assert page.steps() == [*steps, "case_load_chart"]
    assert list(page["window_slider"].value) == [2, 9]  # a fold or a colour does not move the window
    drawn, steps, before = shown_by(page["case_load_chart"]), page.steps(), settings(page, "case_load_chart")
    assert drawn == {"Early": "#445566", "A_Pending": "#112233"} and before["folds"] == {"Early": ["A_Submitted", "A_Concept"]}

    page = opened()
    assert page.steps() == steps and settings(page, "case_load_chart") == before
    assert shown_by(page["case_load_chart"]) == drawn and list(page["window_slider"].value) == [2, 9]
    assert page["granularity"].value == "Daily" and page["activity_picker"].value["selected"] == ["Early", "A_Pending"]

    page.choose("time_axis", "Relative time")
    page = opened()
    assert page["time_axis"].value == "Relative time" and "days" in page["case_load_chart"].layout.xaxis.title.text

    page.click(page["unfold_buttons"]["Early"])
    assert page["activity_picker"].value["selected"] == chosen and settings(page, "case_load_chart")["folds"] == {}
    page = opened()
    assert page["activity_folds"] == {} and page["activity_picker"].value["selected"] == chosen


def test_the_quick_selects_and_the_reset_are_recorded(opened):
    page = opened()
    first = settings(page, "case_load_chart")
    page.click(page["activity_quick_selects"]["W"])
    assert settings(page, "case_load_chart")["activities"] == ["W_Complete application", "W_Handle leads"]
    submit(page, ["A_Pending"])
    page.click(page["activity_quick_selects"]["W"])  # the same button again, after another selection
    assert page["activity_picker"].value["selected"] == ["W_Complete application", "W_Handle leads"]
    page.click("include_all_activities")
    page.choose("granularity", "Daily")
    page.choose("window_slider", [1, 3])
    page.choose(page["colour_inputs"]["A_Pending"], {"color": "#112233"})
    page = opened()
    assert set(page["activity_picker"].value["selected"]) == set(small_log()[ak.ACTIVITY])
    assert shown_by(page["case_load_chart"])["A_Pending"] == "#112233" != first["colours"]["A_Pending"]
    page.click("case_load_reset")
    assert settings(page, "case_load_chart") == first
    page = opened()
    assert settings(page, "case_load_chart") == first


def test_the_reset_gives_the_first_window_back(opened):
    page = opened()
    page.choose("granularity", "Daily")
    page.choose("granularity", "Monthly")
    page.choose("time_axis", "Relative time")
    page.choose("granularity", "Daily")
    page.choose("window_slider", [1, 3])
    page.click("case_load_reset")
    page.choose("time_axis", "Relative time")
    page.choose("granularity", "Daily")
    assert list(page["window_slider"].value)[0] == 0


def test_a_fold_that_would_add_activities_asks_first(opened):
    page = opened()
    submit(page, ["A_Submitted"])
    steps = page.steps()
    fold(page, "Early", ["A_Submitted", "A_Concept"])
    assert page.steps() == steps and "will also include events from A_Concept" in page.shown("Folding as Early")
    page.click("cancel_fold")
    assert page.steps() == steps
    fold(page, "Early", ["A_Submitted", "A_Concept"])
    page.click("confirm_fold")
    assert page.steps() == [*steps, "case_load_chart"] and page["activity_picker"].value["selected"] == ["Early"]
    page.click(page["unfold_buttons"]["Early"])  # what was selected before the fold
    assert page["activity_picker"].value["selected"] == ["A_Submitted"]


def test_a_filter_keeps_the_choices_of_the_case_load(opened):
    page = opened()
    submit(page, ["A_Denied", "A_Concept", "A_Submitted"])
    fold(page, "Early", ["A_Submitted", "A_Concept"])
    page.choose(page["colour_inputs"]["A_Denied"], {"color": "#112233"})
    picker, form = page["activity_picker"], page["fold_form"]
    page.use_table("case_table", is_one_of("application_outcome", "A_Cancelled"))
    assert page["activity_picker"] is picker and page["fold_form"] is form  # not made again
    assert list(shown_by(page["case_load_chart"])) == ["A_Denied", "Early"] and shown_by(page["case_load_chart"])["A_Denied"] == "#112233"
    assert settings(page, "case_load_chart")["of"] == page["kept_state"]
    page = opened()
    assert list(shown_by(page["case_load_chart"])) == ["A_Denied", "Early"]


def test_the_case_load_without_activities_or_periods_is_said(opened):
    page = opened()
    submit(page, [])
    page.shown("No activities selected. Choose activities")
    page = opened()
    assert page["activity_picker"].value["selected"] == []
    page.click("include_all_activities")
    page.use_table("case_table", query="Application_5")  # one case with one event
    page.shown("No active cases remain for this selection.")
    page.shown("No complete period in the cases kept")


def test_opening_again_with_a_filter_records_nothing(opened):
    page = opened()
    page.use_table("case_table", is_one_of("application_outcome", "A_Pending"))
    steps, drawn = page.steps(), {name: page.artifact(name) for name in CHARTS}
    page = opened()
    assert page.steps() == steps and {name: page.artifact(name) for name in CHARTS} == drawn


def test_no_chart_is_made_for_a_picture_or_drawn_again_by_its_view():
    for cell in source().split("@app.cell(hide_code=True)"):
        assert not ("charts.draw(" in cell and "figure_views" in cell.split("):", 1)[0])
