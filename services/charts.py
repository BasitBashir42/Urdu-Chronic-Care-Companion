from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import List, Optional

import pandas as pd
import plotly.graph_objects as go

from models.schemas import ReadingRecord, ReadingType


def _filter_days(readings: List[ReadingRecord], days: int) -> List[ReadingRecord]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    return [r for r in readings if r.measured_at >= cutoff]


def build_bp_chart(readings: List[ReadingRecord], days: int = 14) -> Optional[go.Figure]:
    bp = _filter_days([r for r in readings if r.reading_type == ReadingType.BP], days)
    if not bp:
        return None
    df = pd.DataFrame(
        [{"Date": r.measured_at, "Systolic": r.systolic, "Diastolic": r.diastolic} for r in bp]
    ).sort_values("Date")

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df["Date"], y=df["Systolic"], mode="lines+markers", name="Systolic (mmHg)", line=dict(color="#DC2626", width=2), connectgaps=False))
    fig.add_trace(go.Scatter(x=df["Date"], y=df["Diastolic"], mode="lines+markers", name="Diastolic (mmHg)", line=dict(color="#2563EB", width=2), connectgaps=False))
    fig.update_layout(title=f"Blood Pressure Trend — Last {days} Days (mmHg)", xaxis_title="Date & Time", yaxis_title="mmHg", hovermode="x unified", margin=dict(l=20, r=20, t=45, b=20))
    return fig


def build_glucose_chart(readings: List[ReadingRecord], days: int = 14) -> Optional[go.Figure]:
    glu = _filter_days([r for r in readings if r.reading_type == ReadingType.GLUCOSE], days)
    if not glu:
        return None
    df = pd.DataFrame(
        [
            {
                "Date": r.measured_at,
                "Value": r.glucose_value,
                "Unit": r.unit,
                "Context": r.glucose_context.value.replace("_", " ").title() if r.glucose_context else "Unknown",
                "By": r.entered_by_role.value.title(),
            }
            for r in glu
        ]
    ).sort_values("Date")

    fig = go.Figure()
    for ctx, grp in df.groupby("Context"):
        fig.add_trace(
            go.Scatter(
                x=grp["Date"],
                y=grp["Value"],
                mode="markers+lines",
                name=ctx,
                customdata=grp[["Unit", "By"]],
                hovertemplate="%{x|%Y-%m-%d %H:%M}<br>Value: %{y} %{customdata[0]}<br>By: %{customdata[1]}",
                connectgaps=False,
            )
        )
    fig.update_layout(title=f"Blood Glucose History — Last {days} Days", xaxis_title="Date & Time", yaxis_title="Glucose Value", margin=dict(l=20, r=20, t=45, b=20))
    return fig
