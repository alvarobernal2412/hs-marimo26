"""The analysis behind `06_lecture-conformance.py` and `07_assignment-conformance.py`: last year's conformance checking notebook
(`marimo_pm2.py`), as plain functions on the notebooks' column names (`initial_analysis_kit.CASE_ID`, `ACTIVITY`, `TIMESTAMP`).

- A binary **Declare** constraint (`check_declare`) is checked with pm4py on what decides it: the events of each case with one of its
  two activities. Cases with the same such events share one check, so a log of a million events takes a second, not twenty.
- A **Declare model** is discovered with pm4py (`discover_declare`) and given as a table, one row per constraint.
- A **BPMN model** is discovered with the inductive miner (`discover_bpmn`), from the variants of the log, or read from a `.bpmn`
  file (`read_bpmn`); `bpmn_figure` draws it with Plotly (the packages have no Graphviz). `align` checks the log against it with
  alignments, one per variant, the most frequent first, each with a time limit.

None of them changes its input.
"""
from __future__ import annotations

import hashlib
import os
import tempfile
from collections import Counter

import pandas as pd
import plotly.graph_objects as go

# pm4py's own column names: some of its functions ignore the keys they are given and read these (pm4py 2.7)
PM_CASE, PM_ACTIVITY, PM_TIME = "case:concept:name", "concept:name", "time:timestamp"

# The binary Declare templates of last year's notebook (what each requires: `declare_meaning`)
DECLARE_TEMPLATES = ("response", "precedence", "responded_existence", "coexistence", "noncoexistence")
# The templates a discovery can look for
DISCOVERY_TEMPLATES = [
    "existence", "absence", "exactly_one", "init", "responded_existence", "coexistence", "noncoexistence", "response",
    "precedence", "succession", "altresponse", "altprecedence", "altsuccession", "chainresponse", "chainprecedence",
    "chainsuccession", "nonsuccession", "nonchainsuccession",
]
_EMPTY = "∅"  # stands for a case without A and B, which pm4py cannot check: it has no events then


def _quiet_pm4py():
    """pm4py, without its banner and its progress bars (they go to the terminal of the app)."""
    os.environ.setdefault("PM4PY_DISABLE_BANNER", "1")
    import pm4py

    try:
        from pm4py.util import constants

        constants.SHOW_PROGRESS_BAR = False
        constants.SHOW_INTERNAL_WARNINGS = False
    except Exception:
        pass
    return pm4py


def load_log(path) -> pd.DataFrame:
    """A course log with the notebooks' column names for the case, the activity and the time (`initial_analysis_kit.load_log`, and
    for a log that names them otherwise, such as the purchasing example's `Case ID`, `Activity` and `Complete Timestamp`, the columns
    `guess_mandatory` finds). Times without a time zone are taken as UTC."""
    import initial_analysis_kit as ak

    log = ak.load_log(path)
    if not {ak.CASE_ID, ak.ACTIVITY, ak.TIMESTAMP} <= set(log.columns):
        times = [c for c in log.columns if ak._is_timestamp(log[c])]
        guess = ak.guess_mandatory(list(log.columns), times)
        log = log.rename(columns={guess["case_id"]: ak.CASE_ID, guess["activity"]: ak.ACTIVITY, guess["completion_time"]: ak.TIMESTAMP})
    for column in log.columns:
        if pd.api.types.is_datetime64_dtype(log[column]) and not isinstance(log[column].dtype, pd.DatetimeTZDtype):
            log[column] = log[column].dt.tz_localize("UTC")
    log[ak.CASE_ID] = log[ak.CASE_ID].astype("string")
    return log


def case_traces(log: pd.DataFrame, case: str, activity: str, time: str) -> pd.Series:
    """The activities of each case in the order they happened (events at the same time stay in the order of the log): a tuple per case,
    indexed by the case id as text."""
    events = log[[case, activity, time]].copy()
    events["_order"] = range(len(events))
    events = events.sort_values([case, time, "_order"], kind="stable")
    ids, names = events[case].astype(str).tolist(), events[activity].astype(str).tolist()
    grouped: dict = {}
    for case_id, name in zip(ids, names):
        grouped.setdefault(case_id, []).append(name)
    return pd.Series([tuple(trace) for trace in grouped.values()], index=pd.Index(list(grouped), name=case), dtype=object)


def variants(traces: pd.Series) -> pd.DataFrame:
    """One row per variant (sequence of activities), the most frequent first: `variant` (tuple), `cases` (how many), `share` of the
    cases, and `case_ids` (list)."""
    if traces.empty:
        return pd.DataFrame(columns=["variant", "cases", "share", "case_ids"])
    groups: dict = {}
    for case_id, trace in traces.items():
        groups.setdefault(trace, []).append(case_id)
    table = pd.DataFrame({"variant": list(groups), "case_ids": list(groups.values())})
    table["cases"] = table["case_ids"].map(len)
    table["share"] = table["cases"] / len(traces)
    table = table.sort_values("cases", ascending=False, kind="stable").reset_index(drop=True)
    return table[["variant", "cases", "share", "case_ids"]]


def _pm_log(traces) -> pd.DataFrame:
    """A pm4py event log (its column names) of `traces` (a list of tuples): case `t0`, `t1`, ... in that order."""
    rows = [(f"t{i}", act, step) for i, trace in enumerate(traces) for step, act in enumerate(trace)]
    log = pd.DataFrame(rows, columns=[PM_CASE, PM_ACTIVITY, "_step"])
    log[PM_TIME] = pd.Timestamp("2000-01-01", tz="UTC") + pd.to_timedelta(log["_step"], unit="s")
    return log.drop(columns="_step")


# --- Declare ---------------------------------------------------------------------------------------------------------------------


def check_declare(log: pd.DataFrame, case: str, activity: str, time: str, template: str, first, second) -> pd.DataFrame:
    """Every case checked against the constraint `template(first, second)` as pm4py checks it (`conformance_declare`): one row per
    case, `fitness` (1 = no violation), `violations` and `activations` (how often the constraint was violated and activated in the
    case). The case id is text."""
    if template not in DECLARE_TEMPLATES:
        raise ValueError(f"unknown Declare template {template!r}")
    pm4py = _quiet_pm4py()
    pair = {str(first), str(second)}
    traces = case_traces(log, case, activity, time)
    projected = traces.map(lambda trace: tuple(a for a in trace if a in pair) or (_EMPTY,))
    unique = list(dict.fromkeys(projected))
    result = pm4py.conformance_declare(
        _pm_log(unique), {template: {(str(first), str(second)): {"support": 1.0, "confidence": 1.0}}},
        return_diagnostics_dataframe=True,
    ).set_index("case_id")
    by_trace = {
        trace: (float(result.at[f"t{i}", "dev_fitness"]), int(result.at[f"t{i}", "no_dev_total"]),
                int(result.at[f"t{i}", "no_constr_total"]))
        for i, trace in enumerate(unique)
    }
    values = [by_trace[trace] for trace in projected]
    return pd.DataFrame({
        case: list(projected.index),
        "fitness": [round(v[0], 3) for v in values],
        "violations": [v[1] for v in values],
        "activations": [v[2] for v in values],
    })


def declare_meaning(template: str, first, second) -> str:
    """What the constraint requires of a case, in words, with the two activities in bold."""
    a, b = f"**{first}**", f"**{second}**"

    def article(name) -> str:
        return "an" if str(name)[:1].lower() in "aeiou" else "a"

    return {
        "response": f"every {a} is followed, later in the case, by {article(second)} {b}",
        "precedence": f"every {b} is preceded, earlier in the case, by {article(first)} {a}",
        "responded_existence": f"if the case has {article(first)} {a}, it has {article(second)} {b} too (before or after)",
        "coexistence": f"the case has both {a} and {b}, or neither",
        "noncoexistence": f"the case never has both {a} and {b}",
    }[template]


def declare_summary(checked: pd.DataFrame) -> dict:
    """The fitness of the log (the mean of the cases'), and how many cases violate the constraint, of how many."""
    return {
        "fitness": float(checked["fitness"].mean()) if len(checked) else 1.0,
        "violating": int((checked["fitness"] < 1.0).sum()),
        "cases": int(len(checked)),
    }


def discover_declare(
    log: pd.DataFrame, case: str, activity: str, time: str, templates=None, activities=None, min_support: float = 0.8,
    min_confidence: float = 0.8,
) -> pd.DataFrame:
    """The Declare constraints pm4py finds in the log (`discover_declare`): one row per constraint, `template`, `activity` (A) and
    `target` (B, empty for a template of one activity), `support` (share of the cases where the constraint applies) and `confidence`
    (share of those where it holds). Only the templates and the activities given (None: all); only constraints with at least
    `min_support` and `min_confidence`. The most supported first."""
    pm4py = _quiet_pm4py()
    columns = ["template", "activity", "target", "support", "confidence"]
    events = log[[case, activity, time]].rename(columns={case: PM_CASE, activity: PM_ACTIVITY, time: PM_TIME})
    events = events.astype({PM_CASE: str, PM_ACTIVITY: str})
    if events.empty or (activities is not None and not activities) or (templates is not None and not templates):
        return pd.DataFrame(columns=columns)
    model = pm4py.discover_declare(
        events, allowed_templates=set(templates) if templates is not None else None,
        considered_activities={str(a) for a in activities} if activities is not None else None,
        min_support_ratio=min_support, min_confidence_ratio=min_confidence,
    )
    cases = events[PM_CASE].nunique()
    rows = []
    for template, constraints in model.items():
        for parameters, metrics in constraints.items():
            first, second = (parameters if isinstance(parameters, tuple) else (parameters, ""))[:2]
            support, confidence = float(metrics.get("support", 0)), float(metrics.get("confidence", 0))
            rows.append({
                "template": template, "activity": first, "target": second,
                "support": round(support / cases, 3) if cases else 0.0, "confidence": round(confidence / support, 3) if support else 0.0,
            })
    table = pd.DataFrame(rows, columns=columns)
    return table.sort_values(["support", "confidence", "template", "activity", "target"],
                             ascending=[False, False, True, True, True], kind="stable").reset_index(drop=True)


# --- BPMN ------------------------------------------------------------------------------------------------------------------------


def restrict(traces: pd.Series, activities) -> pd.Series:
    """Every case with only the events of `activities` (last year: "the event log is filtered keeping the activities selected")."""
    keep = {str(a) for a in activities}
    return traces.map(lambda trace: tuple(a for a in trace if a in keep))


def discover_bpmn(traces: pd.Series, noise: float = 0.2):
    """A BPMN model of the cases (`case_traces`, often `restrict`ed) by the inductive miner (infrequent, with `noise`), discovered
    from their variants as pm4py would from the log, only faster."""
    pm4py = _quiet_pm4py()
    from pm4py.algo.discovery.inductive import algorithm as inductive
    from pm4py.algo.discovery.inductive.dtypes.im_ds import IMDataStructureUVCL
    from pm4py.algo.discovery.inductive.variants.imf import IMFUVCL

    parameters = {"noise_threshold": float(noise)}
    tree = IMFUVCL(parameters).apply(IMDataStructureUVCL(Counter(traces.tolist())), parameters)
    tree = inductive.pt_util.fold(tree)
    inductive.tree_sort(tree)
    return pm4py.convert_to_bpmn(tree)


def read_bpmn(content: bytes):
    """The BPMN model in the text of a `.bpmn` file (pm4py reads only files: it is written to a temporary one)."""
    pm4py = _quiet_pm4py()
    handle, path = tempfile.mkstemp(suffix=".bpmn")
    try:
        with os.fdopen(handle, "wb") as out:
            out.write(content)
        return pm4py.read_bpmn(path)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def model_digest(content: bytes) -> str:
    """A short name for the content of a model file, so that two files with the same name can be told apart."""
    return hashlib.sha256(content).hexdigest()[:10]


def model_activities(bpmn) -> list[str]:
    """The names of the tasks of the model, sorted."""
    from pm4py.objects.bpmn.obj import BPMN

    return sorted({str(node.get_name()) for node in bpmn.get_nodes() if isinstance(node, BPMN.Task) and node.get_name()})


def _kind(node) -> str:
    from pm4py.objects.bpmn.obj import BPMN

    if isinstance(node, BPMN.StartEvent):
        return "start"
    if isinstance(node, BPMN.EndEvent):
        return "end"
    if isinstance(node, BPMN.ParallelGateway):
        return "and"
    if isinstance(node, BPMN.InclusiveGateway):
        return "or"
    if isinstance(node, BPMN.Gateway):
        return "xor"
    if isinstance(node, BPMN.Event):
        return "event"
    return "task"


def _layout(nodes: list, edges: list[tuple]) -> dict:
    """(layer, row) of every node: left to right in the order of the flow (the edges that close a loop go back), the rows of a layer
    ordered by where their predecessors are."""
    successors = {node: [] for node in nodes}
    predecessors = {node: [] for node in nodes}
    for source, target in edges:
        successors[source].append(target)
        predecessors[target].append(source)
    starts = [n for n in nodes if not predecessors[n]]
    back, seen, on_path = set(), set(), set()
    for start in starts + nodes:  # a depth-first walk finds the edges that close a loop
        if start in seen:
            continue
        stack = [(start, iter(successors[start]))]
        seen.add(start)
        on_path.add(start)
        while stack:
            node, children = stack[-1]
            child = next(children, None)
            if child is None:
                stack.pop()
                on_path.discard(node)
            elif child in on_path:
                back.add((node, child))
            elif child not in seen:
                seen.add(child)
                on_path.add(child)
                stack.append((child, iter(successors[child])))
    forward = [(s, t) for s, t in edges if (s, t) not in back]
    layer = {node: 0 for node in nodes}
    incoming = Counter(t for _, t in forward)
    out = {node: [] for node in nodes}
    for s, t in forward:
        out[s].append(t)
    ready = [n for n in nodes if incoming[n] == 0]
    while ready:
        node = ready.pop(0)
        for target in out[node]:
            layer[target] = max(layer[target], layer[node] + 1)
            incoming[target] -= 1
            if incoming[target] == 0:
                ready.append(target)
    layers: dict[int, list] = {}
    for node in nodes:
        layers.setdefault(layer[node], []).append(node)
    row: dict = {}
    for index in sorted(layers):
        members = layers[index]

        def centre(node):
            placed = [row[p] for p in predecessors[node] if p in row and (p, node) not in back]
            return sum(placed) / len(placed) if placed else 0.0

        members.sort(key=centre)
        for position, node in enumerate(members):
            row[node] = position - (len(members) - 1) / 2
    return {node: (layer[node], row[node]) for node in nodes}


def _wrap(text: str, width: int = 16) -> str:
    lines, line = [], ""
    for word in str(text).split():
        if line and len(line) + 1 + len(word) > width:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    lines.append(line)
    return "<br>".join(lines)


def bpmn_figure(bpmn, title: str = "") -> go.Figure:
    """The BPMN model drawn with Plotly: tasks as boxes, gateways as diamonds (× exclusive, + parallel, ○ inclusive), the start event
    as a green circle, the end event as a thick red one, the flow as arrows (red where it goes back: a loop)."""
    # in a fixed order (a model keeps its nodes in a set): the same model is always drawn the same way
    nodes = sorted(bpmn.get_nodes(), key=lambda node: (_kind(node), str(node.get_name() or ""), str(node.get_id())))
    names = {node: str(node.get_name() or "") for node in nodes}
    edges = sorted(
        ((flow.get_source(), flow.get_target()) for flow in bpmn.get_flows()),
        key=lambda edge: (str(edge[0].get_name() or ""), str(edge[1].get_name() or ""), str(edge[0].get_id()), str(edge[1].get_id())),
    )
    edges = [(s, t) for s, t in edges if s in names and t in names]
    place = _layout(nodes, edges)
    dx, dy = 1.6, 1.0
    xy = {node: (layer * dx, -row * dy) for node, (layer, row) in place.items()}
    half = {}
    for node in nodes:
        kind = _kind(node)
        half[node] = (0.6, 0.32) if kind == "task" else (0.2, 0.2) if kind in ("xor", "and", "or") else (0.14, 0.14)
    shapes, annotations = [], []

    def border(node, towards):
        (x, y), (tx, ty), (hx, hy) = xy[node], towards, half[node]
        vx, vy = tx - x, ty - y
        if vx == 0 and vy == 0:
            return x, y
        scale = min(hx / abs(vx) if vx else float("inf"), hy / abs(vy) if vy else float("inf"))
        return x + vx * scale, y + vy * scale

    loop_colour, colour = "#c0392b", "#555"
    for source, target in edges:
        if xy[target][0] > xy[source][0] or source is target:
            start, end = border(source, xy[target]), border(target, xy[source])
            annotations.append(dict(
                x=end[0], y=end[1], ax=start[0], ay=start[1], xref="x", yref="y", axref="x", ayref="y", text="", showarrow=True,
                arrowhead=2, arrowsize=1.1, arrowwidth=1.2, arrowcolor=colour,
            ))
            continue
        # a flow that goes back (a loop): a curve above the nodes between, from the top of one to the top of the other
        (sx, sy), (tx, ty) = xy[source], xy[target]
        start, end = (sx, sy + half[source][1]), (tx, ty + half[target][1])
        top = max(sy, ty) + 0.62
        control = ((sx + tx) / 2, top)
        shapes.append(dict(type="path", path=f"M {start[0]} {start[1]} Q {control[0]} {control[1]} {end[0]} {end[1]}",
                           line=dict(color=loop_colour, width=1.2), layer="below"))
        # the head of the arrow: a short piece along the end of the curve
        annotations.append(dict(
            x=end[0], y=end[1], ax=end[0] + (control[0] - end[0]) * 0.08, ay=end[1] + (control[1] - end[1]) * 0.08, xref="x", yref="y",
            axref="x", ayref="y", text="", showarrow=True, arrowhead=2, arrowsize=1.1, arrowwidth=1.2, arrowcolor=loop_colour,
        ))
    for node in nodes:
        (x, y), (hx, hy), kind = xy[node], half[node], _kind(node)
        if kind == "task":
            shapes.append(dict(type="rect", x0=x - hx, x1=x + hx, y0=y - hy, y1=y + hy, line=dict(color="#2c3e50", width=1.5),
                               fillcolor="#eaf2fb", layer="above"))
            annotations.append(dict(x=x, y=y, text=_wrap(names[node]), showarrow=False, font=dict(size=10, color="#1b2631")))
        elif kind in ("xor", "and", "or"):
            path = f"M {x - hx} {y} L {x} {y + hy} L {x + hx} {y} L {x} {y - hy} Z"
            shapes.append(dict(type="path", path=path, line=dict(color="#7d6608", width=1.5), fillcolor="#fcf3cf", layer="above"))
            annotations.append(dict(x=x, y=y, text={"xor": "×", "and": "+", "or": "○"}[kind], showarrow=False, font=dict(size=14)))
        else:
            colour = "#922b21" if kind == "end" else "#1e8449"
            shapes.append(dict(type="circle", x0=x - hx, x1=x + hx, y0=y - hy, y1=y + hy,
                               line=dict(color=colour, width=3 if kind == "end" else 1.5), fillcolor="white", layer="above"))
    xs = [p[0] for p in xy.values()] or [0]
    ys = [p[1] for p in xy.values()] or [0]
    figure = go.Figure(go.Scatter(  # a point on every node: the chart has data, and a node's name shows on hover
        x=[xy[n][0] for n in nodes], y=[xy[n][1] for n in nodes], mode="markers", marker=dict(size=1, opacity=0),
        hovertext=[names[n] or _kind(n) for n in nodes], hoverinfo="text",
    ))
    # a fixed scale, so the names stay readable: a long model is wider than the page and scrolls (`scrollable`)
    x_range, y_range = [min(xs) - 0.8, max(xs) + 0.8], [min(ys) - 0.7, max(ys) + 1.0]
    scale = 100.0
    top = 40 if title else 10
    figure.update_layout(
        shapes=shapes, annotations=annotations, title=title or None, showlegend=False, plot_bgcolor="white", autosize=False,
        xaxis=dict(visible=False, range=x_range, fixedrange=True), yaxis=dict(visible=False, range=y_range, fixedrange=True),
        width=int(scale * (x_range[1] - x_range[0])) + 20, height=int(scale * (y_range[1] - y_range[0])) + top + 10,
        margin=dict(l=10, r=10, t=top, b=10),
    )
    return figure


# --- alignments ------------------------------------------------------------------------------------------------------------------


def scrollable(mo, figure):
    """The figure (or what shows it) for the page, in a box that scrolls sideways when the figure is wider than the page."""
    shown = figure if isinstance(figure, mo.Html) else mo.as_html(figure)
    return shown.style({"overflow-x": "auto", "max-width": "100%"})


def _moves(alignment) -> tuple[list, list]:
    """The activities that only the log has (log moves) and only the model has (model moves, without its silent steps)."""
    log_only = [log for log, model in alignment if model == ">>" and log != ">>"]
    model_only = [model for log, model in alignment if log == ">>" and model not in (">>", None)]
    return log_only, model_only


def align(traces: pd.Series, bpmn, max_variants: int = 200, seconds_per_variant: float = 5.0, seconds: float = 120.0) -> dict:
    """The cases (`case_traces`, usually `restrict`ed) aligned with the BPMN model, one alignment per variant, the `max_variants`
    most frequent first; a variant that takes longer than `seconds_per_variant`, or comes after `seconds` in all, is not aligned.

    Gives `variants`: one row per variant tried, `rank`, `trace`, `cases`, `share`, `fitness` (None: not aligned), `cost` (its moves
    of the log and of the model),
    `log_moves`, `model_moves` and `alignment` (the pairs (log, model)); and over the aligned cases: `fitness` (pm4py's log fitness),
    `fitting` (the share of the cases that fit the model), `aligned_cases`, `cases`, `aligned_variants`, `total_variants`."""
    pm4py = _quiet_pm4py()
    from pm4py.algo.conformance.alignments.petri_net import algorithm as alignments
    from pm4py.objects.log.obj import Event, EventLog, Trace

    table = variants(traces)
    chosen = table.head(max(int(max_variants), 0))
    net, initial, final = pm4py.convert_to_petri_net(bpmn)
    log = EventLog([Trace([Event({PM_ACTIVITY: a}) for a in variant]) for variant in chosen["variant"]])
    # Dijkstra over the product of trace and model finds an alignment with the fewest moves of the log and of the model, as pm4py's
    # default A* does, but many times faster on models with many silent steps (the course log: 1 s instead of 15 s for 200 variants).
    # Its cost and best worst cost are not pm4py's usual ones, so the fitness is worked out below from the moves, as pm4py does.
    fast = alignments.Variants.VERSION_DIJKSTRA_LESS_MEMORY
    parameters = {
        alignments.Parameters.PARAM_MAX_ALIGN_TIME_TRACE: float(seconds_per_variant),
        alignments.Parameters.PARAM_MAX_ALIGN_TIME: float(seconds),
        alignments.Parameters.ENABLE_BEST_WORST_COST: False,
        "show_progress_bar": False,
    }
    results = alignments.apply(log, net, initial, final, variant=fast, parameters=parameters) if len(log) else []
    # the fewest visible steps the model needs from start to end: what an empty trace costs (pm4py's "best worst cost")
    empty = alignments.apply(Trace(), net, initial, final, variant=fast, parameters={alignments.Parameters.ENABLE_BEST_WORST_COST: False})
    shortest = len(_moves(empty["alignment"])[1]) if empty else 0
    rows = []
    for rank, (variant, cases, share, result) in enumerate(zip(chosen["variant"], chosen["cases"], chosen["share"], results), 1):
        moves = result.get("alignment") if result else None
        log_only, model_only = _moves(moves) if moves is not None else ([], [])
        deviations, worst = len(log_only) + len(model_only), len(variant) + shortest
        # pm4py: 1 - (moves of the log and of the model) / (the trace's length + the model's shortest run), 0 when both are empty
        fit = (1.0 - deviations / worst if worst else 0.0) if moves is not None else None
        rows.append({
            "rank": rank, "trace": " → ".join(variant) if variant else "(no event)", "cases": int(cases), "share": round(float(share), 4),
            "fitness": round(fit, 3) if fit is not None else None, "cost": deviations if moves is not None else None,
            "bwc": worst if moves is not None else None,
            "log_moves": ", ".join(log_only), "model_moves": ", ".join(model_only),
            "alignment": list(moves) if moves is not None else None,
        })
    columns = ["rank", "trace", "cases", "share", "fitness", "cost", "bwc", "log_moves", "model_moves", "alignment"]
    rows_table = pd.DataFrame(rows, columns=columns)
    done = rows_table[rows_table["fitness"].notna()]
    fitness = fitting = None
    if len(done):
        # pm4py's log fitness: 1 - (the moves of all cases) / (what they would be with only moves of the log and of the model)
        worst = float((done["bwc"] * done["cases"]).sum())
        fitness = 1.0 - float((done["cost"] * done["cases"]).sum()) / worst if worst else 1.0
        fitting = float(done.loc[done["cost"] == 0, "cases"].sum() / done["cases"].sum())
    return {
        "variants": rows_table.drop(columns="bwc"),
        "fitness": fitness,
        "fitting": fitting,
        "aligned_cases": int(done["cases"].sum()),
        "cases": int(len(traces)),
        "aligned_variants": int(len(done)),
        "total_variants": int(len(table)),
    }


def alignment_words(result: dict) -> str:
    """The line over the table of aligned variants: the fitness, the share of the cases that fit, and how much of the log was aligned."""
    if result["fitness"] is None:
        return "_No variant could be aligned in time: keep fewer activities._"
    skipped = result["total_variants"] - result["aligned_variants"]
    return (
        f"**Fitness:** {result['fitness']:.3f} · **Cases that fit:** {result['fitting']:.1%} · aligned "
        f"**{result['aligned_cases']:,}** of {result['cases']:,} cases ({result['aligned_variants']:,} of "
        f"{result['total_variants']:,} variants" + (f"; {skipped:,} rarer or slower ones are not aligned" if skipped else "") + ")."
    )


def variant_options(result: dict) -> dict:
    """The aligned variants for a dropdown, those that fit worst first: a label to the variant's rank."""
    rows = result["variants"]
    rows = rows[rows["fitness"].notna()].sort_values(["fitness", "rank"])
    return {f"#{r.rank} · fitness {r.fitness:.2f} · {r.cases:,} cases": int(r.rank) for r in rows.itertuples()}


def alignment_table(alignment) -> pd.DataFrame:
    """The steps of one alignment, one row each: what the log did, what the model did, and the kind of move."""
    rows = []
    for log, model in alignment or []:
        if log == ">>":
            kind = "silent step of the model" if model is None else "model only"
        elif model == ">>":
            kind = "log only"
        else:
            kind = "log and model"
        rows.append({"step": len(rows) + 1, "log": "" if log == ">>" else log,
                     "model": "" if model in (">>", None) else model, "move": kind})
    return pd.DataFrame(rows, columns=["step", "log", "model", "move"])
