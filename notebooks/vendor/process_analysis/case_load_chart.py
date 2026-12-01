"""Plotly presentation and session color defaults for calculated case load."""

from colorsys import hls_to_rgb
from html import escape
import re
from typing import Mapping, Sequence

import pandas as pd
import plotly.graph_objects as go


OTHER_COLOR = "#a8adb5"
WINDOW_PERIODS = {"Hourly": 24, "Daily": 31, "Weekly": 16, "Monthly": 12}


def default_window(
    period_count: int, granularity: str, *, relative: bool = False,
) -> tuple[int, int]:
    """Inclusive period indices for the initial viewport (also safe for no rows)."""
    window_size = WINDOW_PERIODS[granularity]
    if relative:
        return 0, max(0, min(period_count, window_size) - 1)
    return max(0, period_count - window_size), max(0, period_count - 1)


def default_activity_colors(activities: Sequence[str]) -> dict[str, str]:
    """Allocate a distinct color to each activity in the complete log registry.

    Golden-angle hue spacing and muted saturation separate entries without
    cycling a fixed palette. Build once, independently of selected segments.
    """
    colors = {}
    for i, activity in enumerate(sorted(set(activities))):
        rgb = hls_to_rgb((0.61 + i * 0.38196601125) % 1, (0.48, 0.57, 0.42)[i % 3], 0.28)
        colors[activity] = "#" + "".join(f"{round(channel * 255):02x}" for channel in rgb)
    return colors


def resolve_activity_colors(
    defaults: Mapping[str, str], overrides: Mapping[str, str],
) -> tuple[dict[str, str], list[str]]:
    """Apply valid hex edits; incomplete/invalid edits retain automatic colors."""
    colors = dict(defaults)
    invalid = []
    for activity in defaults:
        value = overrides.get(activity, defaults[activity]).strip()
        if re.fullmatch(r"#[0-9a-fA-F]{6}", value):
            colors[activity] = value.lower()
        else:
            invalid.append(activity)
    return colors, invalid


def case_load_figure(
    periods: pd.DataFrame,
    grouped: pd.DataFrame,
    granularity: str,
    activity_order: list[str],
    activity_colors: Mapping[str, str] | None = None,
    window: tuple[int, int] | None = None,
    activity_labels: Mapping[str, str] | None = None,
) -> go.Figure:
    """Draw all included data with a viewport controlled by a separate slider."""
    if not periods.index.equals(grouped.index):
        raise ValueError("Case counts must be aligned with the period snapshots.")
    figure = go.Figure()
    totals = grouped.sum(axis=1)
    denominator = totals.where(totals.ne(0), 1)
    activities = [activity for activity in grouped.columns if activity is not None]
    colors = activity_colors or {}
    if any(activity not in colors for activity in activities):
        colors = {**default_activity_colors([*activity_order, *activities]), **colors}
    relative = isinstance(periods.index, pd.TimedeltaIndex)
    if relative:
        unit = "hours" if granularity == "Hourly" else "days"
        scale = pd.Timedelta(1, unit=unit)
        starts = periods["period_start"] / scale
        ends = periods["period_end"] / scale
        widths = ends - starts
        centers = starts + widths / 2
        snapshot_labels = periods.index.map(str)
        xaxis = {"title": f"Time since first retained event ({unit})", "type": "linear"}
    else:
        starts = periods["period_start"]
        ends = periods.index.to_series()
        duration = ends - starts
        centers = starts + duration / 2
        widths = duration.dt.total_seconds() * 1000
        snapshot_labels = periods.index.strftime("%Y-%m-%d %H:%M UTC")
        xaxis = {
            "title": f"{granularity} period (UTC)", "type": "date",
            "tickformat": ("%H:%M<br>%d %b %Y" if granularity == "Hourly" else
                           "%b %Y" if granularity == "Monthly" else "%d %b\n%Y"),
            "ticklabelmode": "period" if granularity == "Monthly" else "instant",
            "tickformatstops": [] if granularity == "Monthly" else [
                {"dtickrange": [None, 86400000],
                 "value": "%H:%M<br>%d %b %Y" if granularity == "Hourly" else "%d %b<br>%Y"},
                {"dtickrange": [86400000, 7 * 86400000], "value": "%d %b<br>%Y"},
                {"dtickrange": [7 * 86400000, "M1"], "value": "%d %b<br>%Y"},
                {"dtickrange": ["M1", None], "value": "%b %Y"},
            ],
        }
    total_custom = list(zip(periods["period"], snapshot_labels, totals))
    for activity in grouped.columns:
        residual = activity is None
        name = "Other" if residual else (activity_labels or {}).get(activity, str(activity))
        if name == "Other" and not residual and None in grouped.columns:
            name = "Other (activity)"
        custom = [
            (*metadata, float(share))
            for metadata, share in zip(
                total_custom, grouped[activity].div(denominator) * 100,
            )
        ]
        figure.add_bar(
            x=centers, y=grouped[activity], width=widths, name=name,
            uid="residual" if residual else f"activity:{activity}",
            marker_color=OTHER_COLOR if residual else colors[activity],
            marker_line_width=0,
            customdata=custom,
            hovertemplate=(
                "<b>%{customdata[0]}</b><br>" + escape(name)
                + "<br>Active cases: <b>%{y:,}</b> (%{customdata[3]:.1f}% of total)"
                "<br>Total active cases: %{customdata[2]:,}"
                "<br>Snapshot: %{customdata[1]}"
                + ("" if residual or name == str(activity) else "<br>Log activity: " + escape(str(activity)))
                + "<extra></extra>"
            ),
        )
    figure.add_scatter(
        x=centers, y=totals, mode="text" if len(periods) <= 20 else "markers",
        text=[f"{n:,}" for n in totals], name="Total active cases",
        textposition="top center", textfont={"size": 11, "color": "#334155"},
        marker={"size": 3, "color": "#334155"},
        uid="total", cliponaxis=False, showlegend=False, customdata=total_custom,
        hovertemplate=("<b>%{customdata[0]}</b><br>Total active cases: <b>%{y:,}</b>"
                       "<br>Snapshot: %{customdata[1]}<extra></extra>"),
    )
    figure.update_layout(
        template="plotly_white", barmode="stack", bargap=0, bargroupgap=0, height=580,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin={"l": 55, "r": 16, "t": 24, "b": 125},
        font={"family": "Inter, system-ui, sans-serif", "color": "#64748b", "size": 12},
        xaxis={
            **xaxis,
            "nticks": 8, "showgrid": False, "automargin": True, "fixedrange": True,
            "rangeslider": {"visible": False},
            "rangeselector": {"visible": False},
        },
        yaxis={"title": "Active cases", "rangemode": "tozero", "tickformat": ",d",
               "gridcolor": "rgba(148,163,184,0.18)", "zerolinecolor": "rgba(148,163,184,0.3)",
               "fixedrange": True, "automargin": True},
        legend={"title": {"text": "Next recorded activity", "side": "top"},
                "orientation": "h", "y": -0.24, "maxheight": 100,
                "yanchor": "top", "entrywidth": 220, "entrywidthmode": "pixels",
                "font": {"size": 11}},
        hovermode="closest", hoverlabel={"namelength": -1, "align": "left"},
        dragmode=False,
        # Hiding legend entries would hide load and invalidate the visible total.
        legend_itemclick=False, legend_itemdoubleclick=False,
    )
    if not periods.empty:
        full_start, full_end = starts.iloc[0], ends.iloc[-1]
        first, last = window if window is not None else default_window(
            len(periods), granularity, relative=relative,
        )
        if not 0 <= first <= last < len(periods):
            raise ValueError("Visible window must contain valid, ordered period indices.")
        figure.update_xaxes(
            range=[starts.iloc[first], ends.iloc[last]],
            minallowed=full_start, maxallowed=full_end,
        )
        # Plotly's autorange includes offscreen traces. Sparse tails would then
        # be flattened against peaks from earlier periods (e.g. Domestic).
        visible_peak = totals.iloc[first:last + 1].max()
        figure.update_yaxes(
            range=[0, max(1, float(visible_peak) * 1.15)], autorange=False,
            dtick=1 if visible_peak < 5 else None,
        )
        if visible_peak == 0:
            figure.add_annotation(
                text="No active cases in the visible time window.",
                x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False,
            )
        figure.update_layout(uirevision=f"{granularity}:{xaxis['type']}:{full_start}:{full_end}")
    else:
        figure.add_annotation(
            text=("No active case intervals for this selection." if relative else
                  "No completed periods in this date range."),
            x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False,
        )
    return figure
