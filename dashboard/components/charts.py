"""Plotly chart builders for the professional light and dark dashboard themes."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

BG_TRANSPARENT = "rgba(0,0,0,0)"

VIOLET = "#55789F"
MINT = "#2C8C82"
AMBER = "#B67F32"
CORAL = "#C45D68"
INDIGO = "#7A8FA8"

THEMES = {
    "light": {
        "text": "#202938",
        "secondary": "#667085",
        "grid": "rgba(102, 112, 133, 0.16)",
        "hover": "#FFFFFF",
        "hover_border": "#B8C2D2",
    },
    "dark": {
        "text": "#F1F5F9",
        "secondary": "#A8B2C1",
        "grid": "rgba(168, 178, 193, 0.16)",
        "hover": "#202735",
        "hover_border": "#343E4D",
    },
}


def apply_night_theme(fig: go.Figure, title: str = "", height: int = 360, theme: str = "light") -> go.Figure:
    """Apply consistent Plotly styling for the selected dashboard theme."""
    palette = THEMES.get(theme, THEMES["light"])
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color=palette["text"], family="Inter, sans-serif"), x=0.01),
        paper_bgcolor=BG_TRANSPARENT,
        plot_bgcolor=BG_TRANSPARENT,
        font=dict(color=palette["secondary"], family="Inter, sans-serif", size=12),
        height=height,
        margin=dict(l=18, r=18, t=46 if title else 22, b=36),
        hoverlabel=dict(bgcolor=palette["hover"], bordercolor=palette["hover_border"], font=dict(color=palette["text"], family="Inter, sans-serif")),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0, font=dict(color=palette["secondary"]),
                    bgcolor=BG_TRANSPARENT),
        xaxis=dict(showgrid=False, linecolor=palette["grid"], tickfont=dict(color=palette["secondary"]), title_font=dict(color=palette["secondary"])),
        yaxis=dict(showgrid=True, gridcolor=palette["grid"], gridwidth=1, zeroline=True, zerolinecolor=palette["grid"], tickfont=dict(color=palette["secondary"]), title_font=dict(color=palette["secondary"])),
        transition=dict(duration=180, easing="cubic-in-out"),
    )
    return fig


def bar_comparison_chart(
    categories: list[str],
    values: list[float],
    title: str,
    y_title: str = "",
    colors: list[str] | None = None,
    text_fmt: str = "{:.2f}",
    height: int = 330,
    theme: str = "light",
) -> go.Figure:
    palette = colors or [VIOLET, MINT, AMBER, CORAL]
    theme_palette = THEMES.get(theme, THEMES["light"])
    fig = go.Figure(
        data=[
            go.Bar(
                x=categories,
                y=values,
                marker=dict(color=palette[: len(categories)], line=dict(width=0)),
                text=[text_fmt.format(v) for v in values],
                textposition="outside",
                textfont=dict(color=theme_palette["text"], size=12, family="Inter, sans-serif"),
                hovertemplate="%{x}: %{y:,.2f}<extra></extra>",
            )
        ]
    )
    fig.update_yaxes(title_text=y_title)
    fig.update_traces(cliponaxis=False)
    return apply_night_theme(fig, title=title, height=height, theme=theme)


def hourly_trend_chart(hourly_df: pd.DataFrame, theme: str = "light") -> go.Figure:
    """Dual-series hourly order count and avg contribution margin."""
    grid_color = THEMES.get(theme, THEMES["light"])["grid"]
    fig = go.Figure()
    night_mask = hourly_df["hour"] < 4
    bar_colors = [VIOLET if nm else INDIGO for nm in night_mask]
    fig.add_trace(
        go.Bar(
            x=hourly_df["hour"],
            y=hourly_df["delivered_orders"],
            name="Delivered Orders",
            marker=dict(color=bar_colors, opacity=0.88),
            hovertemplate="Hour %{x}:00 IST<br>Orders: %{y:,}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=hourly_df["hour"],
            y=hourly_df["avg_contribution_margin"],
            name="Avg CM / Order (₹)",
            yaxis="y2",
            mode="lines+markers",
            line=dict(color=MINT, width=2.5),
            marker=dict(size=6, color=[CORAL if v < 0 else MINT for v in hourly_df["avg_contribution_margin"]]),
            hovertemplate="Hour %{x}:00 IST<br>Avg CM: ₹%{y:,.2f}<extra></extra>",
        )
    )
    apply_night_theme(fig, title="Hourly Order Volume & Contribution Margin (IST)", height=370, theme=theme)
    fig.update_layout(
        xaxis=dict(title="Hour of Day (IST)", dtick=1, showgrid=False),
        yaxis=dict(title="Delivered Orders", showgrid=True, gridcolor=grid_color),
        yaxis2=dict(title="Avg CM / Order (₹)", overlaying="y", side="right", showgrid=False, zeroline=True, zerolinecolor=CORAL),
    )
    return fig


def unit_economics_waterfall(
    net_rev_po: float,
    rider_po: float,
    pack_po: float,
    fixed_po: float,
    cm_full_po: float,
    theme: str = "light",
) -> go.Figure:
    """Waterfall chart from Net Revenue/order to Fully Loaded Contribution/order."""
    theme_palette = THEMES.get(theme, THEMES["light"])
    fig = go.Figure(
        go.Waterfall(
            orientation="v",
            measure=["relative", "relative", "relative", "subtotal", "relative", "total"],
            x=[
                "Net Revenue",
                "Rider Cost",
                "Packaging",
                "Variable CM",
                "Fixed Store Cost",
                "Fully Loaded CM",
            ],
            y=[net_rev_po, -rider_po, -pack_po, 0, -fixed_po, cm_full_po],
            text=[
                f"₹{net_rev_po:,.2f}",
                f"−₹{rider_po:,.2f}",
                f"−₹{pack_po:,.2f}",
                f"₹{net_rev_po - rider_po - pack_po:,.2f}",
                f"−₹{fixed_po:,.2f}",
                f"₹{cm_full_po:,.2f}",
            ],
            textposition="outside",
            textfont=dict(color=theme_palette["text"], family="Inter, sans-serif", size=11),
            connector=dict(line=dict(color="rgba(184,178,216,0.35)", width=1, dash="dot")),
            increasing=dict(marker=dict(color=MINT)),
            decreasing=dict(marker=dict(color=CORAL)),
            totals=dict(marker=dict(color=VIOLET if cm_full_po >= 0 else CORAL)),
            hovertemplate="%{x}: ₹%{y:,.2f}/order<extra></extra>",
        )
    )
    fig.update_yaxes(title_text="₹ per Night Order")
    fig.update_traces(cliponaxis=False)
    return apply_night_theme(fig, title="Per-Order Night Unit Economics Waterfall (₹)", height=380, theme=theme)


def weekly_margin_chart(weekly_df: pd.DataFrame, theme: str = "light") -> go.Figure:
    """Weekly contribution margin per order trend by day vs night."""
    fig = go.Figure()
    for dn, color in [("day", MINT), ("night", CORAL)]:
        sub = weekly_df[weekly_df["day_night"] == dn].sort_values("week_number")
        if sub.empty:
            continue
        fig.add_trace(
            go.Scatter(
                x=sub["week_number"],
                y=sub["avg_cm"],
                name=f"{dn.title()} CM / Order (₹)",
                mode="lines+markers",
                line=dict(color=color, width=2.6),
                marker=dict(size=7),
                hovertemplate="Week %{x}<br>CM/Order: ₹%{y:,.2f}<extra></extra>",
            )
        )
    fig.add_hline(y=0, line_dash="dash", line_color=AMBER, opacity=0.7)
    apply_night_theme(fig, title="Weekly Contribution Margin per Order (₹)", height=350, theme=theme)
    fig.update_xaxes(title_text="Week Number (Week 9 = Launch)", dtick=1)
    fig.update_yaxes(title_text="₹ per Order")
    return fig
