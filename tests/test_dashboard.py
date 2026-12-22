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
    assert 'icon=":material/dark_mode:"' in app
    assert 'icon=":material/light_mode:"' in app
    assert 'help="Switch to dark mode"' in app
    assert 'help="Switch to light mode"' in app
    assert "st.segmented_control" not in app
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
