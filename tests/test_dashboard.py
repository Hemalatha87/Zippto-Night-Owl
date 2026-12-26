"""Focused checks for dashboard theme and CSS injection implementation."""

from pathlib import Path


def test_css_is_injected_with_streamlit_html_not_visible_markdown() -> None:
    app = Path("dashboard/app.py").read_text(encoding="utf-8")
    css = Path("dashboard/assets/styles.css").read_text(encoding="utf-8")

    assert 'st.html(f"<style>{css}' in app
    assert 'st.markdown(f"<style>{css}' not in app
    assert "<style>" not in css
    assert "```" not in css


def test_theme_icon_toggle_and_filter_keys_are_defined() -> None:
    app = Path("dashboard/app.py").read_text(encoding="utf-8")

    assert 'st.session_state.setdefault("theme_mode", "light")' in app
    assert ":material/light_mode:" in app
    assert ":material/dark_mode:" in app
    assert "Switch to dark mode" in app
    assert "Switch to light mode" in app
    assert 'st.rerun()' in app
    for key in (
        "filter_cities",
        "filter_post_launch",
        "filter_weeks",
        "filter_dates",
        "filter_order_window",
        "filter_experiment",
    ):
        assert f'key="{key}"' in app


def test_kpi_entrance_is_consumed_and_filter_summary_layout_is_defined() -> None:
    app = Path("dashboard/app.py").read_text(encoding="utf-8")
    css = Path("dashboard/assets/styles.css").read_text(encoding="utf-8")

    assert 'st.session_state["_kpi_entrance"] = False' in app
    assert "kpi-grid-enter" in app
    assert ".stExpander summary > span" in css
    assert "align-items: center" in css
    assert 'icon=":material/tune:"' not in app


def test_weekly_novelty_chart_key_is_defined() -> None:
    app = Path("dashboard/app.py").read_text(encoding="utf-8")

    assert 'key="experiment_weekly_novelty_v2"' in app
    assert "Weekly novelty · night orders per assigned user" in app


def test_executive_overview_has_exact_six_mandatory_kpis() -> None:
    app = Path("dashboard/app.py").read_text(encoding="utf-8")

    for label in (
        "Total delivered orders",
        "GMV",
        "Average Order Value",
        "Contribution Margin / Order",
        "Customer Repeat Rate",
        "On-time Delivery",
    ):
        assert f'"{label}"' in app
