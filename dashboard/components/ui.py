"""Reusable presentation components for the Night Owl command center."""

from __future__ import annotations

import html


def escape(value: object) -> str:
    return html.escape(str(value))


def brand_header(theme: str) -> str:
    icon = """
    <svg viewBox="0 0 44 44" aria-hidden="true">
      <path d="M22 5.5c-8.2 0-14.8 6.1-14.8 13.7 0 6.2 4.4 11.5 10.5 13.2l4.3-5.2 4.3 5.2c6.1-1.7 10.5-7 10.5-13.2C36.8 11.6 30.2 5.5 22 5.5Z"/>
      <path class="owl-eye" d="M14.4 18.2c0-3.1 2.4-5.5 5.4-5.5 2.9 0 5.4 2.4 5.4 5.5 0 3-2.5 5.4-5.4 5.4-3 0-5.4-2.4-5.4-5.4Zm9.8 0c0-3.1 2.4-5.5 5.4-5.5 2.9 0 5.4 2.4 5.4 5.5 0 3-2.5 5.4-5.4 5.4-3 0-5.4-2.4-5.4-5.4Z"/>
      <circle class="owl-pupil" cx="19.8" cy="18.2" r="1.7"/>
      <circle class="owl-pupil" cx="29.6" cy="18.2" r="1.7"/>
    </svg>
    """
    return (
        '<div class="command-brand">'
        f'<div class="owl-mark owl-mark-{theme}">{icon}</div>'
        '<div class="command-brand-copy">'
        '<div class="command-brand-kicker">Zippto intelligence</div>'
        '<div class="command-brand-title">Night Owl Analytics</div>'
        '<div class="command-brand-subtitle">Late-night delivery profitability intelligence</div>'
        "</div></div>"
    )


def kpi_card(label: str, value: str, context: str, tone: str = "neutral") -> str:
    return (
        f'<article class="command-kpi accent-{tone}">'
        f'<div class="command-kpi-label">{escape(label)}</div>'
        f'<div class="command-kpi-value">{escape(value)}</div>'
        f'<div class="command-kpi-context tone-{tone}">{escape(context)}</div>'
        "</article>"
    )


def insight_panel(
    title: str,
    body: str,
    tone: str = "mint",
    eyebrow: str = "Decision insight",
) -> str:
    return (
        f'<section class="insight-panel insight-{tone}">'
        f'<div class="insight-eyebrow">{escape(eyebrow)}</div>'
        f'<h3>{escape(title)}</h3>'
        f'<p>{body}</p>'
        "</section>"
    )


def section_heading(title: str, subtitle: str = "") -> str:
    subtitle_html = (
        f'<p class="command-section-subtitle">{escape(subtitle)}</p>' if subtitle else ""
    )
    return (
        '<header class="command-section-heading">'
        f"<h2>{escape(title)}</h2>{subtitle_html}"
        "</header>"
    )


def status_strip(items: list[tuple[str, str, str]]) -> str:
    cells = []
    for label, value, tone in items:
        cells.append(
            '<div class="status-strip-item">'
            f'<span class="status-dot tone-bg-{tone}"></span>'
            f'<span class="status-label">{escape(label)}</span>'
            f'<strong>{escape(value)}</strong>'
            "</div>"
        )
    return f'<div class="status-strip">{"".join(cells)}</div>'
