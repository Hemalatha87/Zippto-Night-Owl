"""Zippto Night Owl — Interactive Streamlit Analytics Dashboard.

Theme: Premium Night-Tech Analytics (reports/design_system.md)
Data:  Strictly read-only from verified Phase 2 & Phase 3 outputs in data/processed/.

Run locally:
    .venv\\Scripts\\streamlit.exe run dashboard\\app.py
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.charts import (
    AMBER,
    CORAL,
    INDIGO,
    MINT,
    VIOLET,
    apply_night_theme,
    bar_comparison_chart,
    hourly_trend_chart,
    unit_economics_waterfall,
    weekly_margin_chart,
)
from components.data_loader import (
    NIGHT_STORE_COST_INR,
    compute_fixed_cost_for_filter,
    filter_orders,
    kpi_card_html,
    load_json_artifacts,
    load_orders_enriched,
    load_store_night_spine,
)

CSS_PATH = Path("dashboard/assets/styles.css")


def _fmt_inr(val: float, compact: bool = False) -> str:
    sign = "−" if val < 0 else ""
    av = abs(val)
    if compact:
        if av >= 1e7:
            return f"{sign}₹{av / 1e7:.2f} Cr"
        if av >= 1e5:
            return f"{sign}₹{av / 1e5:.2f} L"
    return f"{sign}₹{av:,.2f}"


@st.cache_data(show_spinner=False)
def cached_load_artifacts() -> dict:
    return load_json_artifacts()


@st.cache_data(show_spinner=False)
def cached_load_orders() -> pd.DataFrame:
    return load_orders_enriched()


@st.cache_data(show_spinner=False)
def cached_load_spine() -> pd.DataFrame:
    return load_store_night_spine()


def main() -> None:
    st.set_page_config(
        page_title="Zippto Night Owl — Profitability & Experiment Analytics",
        page_icon=":material/analytics:",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    st.session_state.setdefault("theme_mode", "light")

    def toggle_theme() -> None:
        st.session_state.theme_mode = (
            "dark" if st.session_state.theme_mode == "light" else "light"
        )
        st.rerun()

    artifacts = cached_load_artifacts()
    orders_all = cached_load_orders()
    spine_df = cached_load_spine()

    dq = artifacts["dq"]
    bq = artifacts["bq"]["queries"]
    ue = artifacts["ue"]
    exp = artifacts["exp"]

    theme = st.session_state.theme_mode

    if CSS_PATH.exists():
        css = CSS_PATH.read_text(encoding="utf-8")
        if theme == "light":
            theme_css = """
            :root {
              --bg-canvas:#F5F6FA; --bg-surface:#FFFFFF; --bg-elevated:#FFFFFF;
              --border-subtle:#E5E7EB; --border-active:#CBD1DA;
              --accent-primary:#2C8C82; --accent-positive:#2C8C82; --accent-warning:#B67F32;
              --accent-negative:#C45D68; --text-primary:#202938; --text-secondary:#667085;
              --text-muted:#7A8494; --sidebar-bg:#FFFFFF; --table-header:#F7F8FA;
              --shadow:rgba(32,41,56,.09);
            }
            """
        else:
            theme_css = """
            :root {
              --bg-canvas:#151923; --bg-surface:#202735; --bg-elevated:#202735;
              --border-subtle:#343E4D; --border-active:#596779;
              --accent-primary:#63B5AA; --accent-positive:#63B5AA; --accent-warning:#D7A95A;
              --accent-negative:#D47A85; --text-primary:#F1F5F9; --text-secondary:#A8B2C1;
              --text-muted:#96A1AF; --sidebar-bg:#1B202B; --table-header:#252D3B;
              --shadow:rgba(0,0,0,.28);
            }
            """
        st.html(f"<style>{css}\n{theme_css}</style>")

    header_left, header_right = st.columns([8, 1], vertical_alignment="center")
    with header_left:
        st.markdown(
            """
            <div class="app-brand">
                <div class="app-brand-mark">ZO</div>
                <div>
                    <div class="app-brand-title">Zippto Night Owl</div>
                    <div class="app-brand-subtitle">Late-night delivery profitability analytics</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with header_right:
        if theme == "light":
            st.button(
                "",
                icon=":material/dark_mode:",
                help="Switch to dark mode",
                key="theme_toggle",
                on_click=toggle_theme,
                width="stretch",
            )
        else:
            st.button(
                "",
                icon=":material/light_mode:",
                help="Switch to light mode",
                key="theme_toggle",
                on_click=toggle_theme,
                width="stretch",
            )

    # Sidebar — Global Filters
    with st.sidebar:
        st.markdown("### Filters")
        st.caption("Descriptive views update with filters. Experiment ITT stays fixed.")

        all_cities = sorted(orders_all["city"].unique().tolist())
        sel_cities = st.multiselect("City", options=all_cities, default=all_cities, key="filter_cities")
        if not sel_cities:
            sel_cities = all_cities

        post_launch_only = st.toggle(
            "Post-launch only (Weeks 9–16)",
            value=True,
            key="filter_post_launch",
        )
        min_wk = 9 if post_launch_only else 1
        sel_weeks = st.slider(
            "Week Range (Week 9 = 28 Sep Launch)",
            min_value=min_wk,
            max_value=16,
            value=(min_wk, 16),
            key="filter_weeks",
        )
        date_min = date(2026, 9, 28) if post_launch_only else date(2026, 8, 3)
        date_max = date(2026, 11, 22)
        sel_dates = st.date_input(
            "Date Range",
            value=(date_min, date_max),
            min_value=date(2026, 8, 3),
            max_value=date(2026, 11, 22),
            key="filter_dates",
        )
        if isinstance(sel_dates, tuple) and len(sel_dates) == 2:
            sel_date_range = (sel_dates[0], sel_dates[1])
        else:
            sel_date_range = (date_min, date_max)

        sel_dn = st.multiselect(
            "Order Window (IST)",
            options=["night", "day"],
            default=["night", "day"],
            key="filter_order_window",
        )
        if not sel_dn:
            sel_dn = ["night", "day"]

        sel_exp = st.multiselect(
            "Experiment Group (Descriptive Filter)",
            options=["free_delivery", "control"],
            default=["free_delivery", "control"],
            key="filter_experiment",
        )
        if not sel_exp:
            sel_exp = ["free_delivery", "control"]

        st.divider()
        st.caption("**Data Source:** `data/processed/zippto_night_owl.duckdb`")
        st.caption("**Night Window:** `00:00–04:00 IST`")
        st.caption("**Launch:** `2026-09-28 00:00 IST`")

    # Filtered dataset (respecting sidebar)
    df = filter_orders(
        orders_all,
        sel_cities,
        sel_weeks,
        sel_dn,
        sel_exp,
        post_launch_only=post_launch_only,
        date_range=sel_date_range,
    )
    fixed_cost_filtered, active_store_nights = compute_fixed_cost_for_filter(spine_df, sel_cities, sel_weeks, sel_dn)
    is_full_exp_group = set(sel_exp) == {"free_delivery", "control"}

    # Hero banner
    st.markdown(
        """
        <div class="hero-banner">
            <span class="hero-kicker">OpenAI Round 2 · Data Analytics Assessment</span>
            <div class="hero-title">Zippto Night Owl — Are Late-Night Orders Making or Losing Money?</div>
            <p class="hero-subtitle">
                End-to-end profitability, city unit economics, and 42,000-customer free-delivery experiment evaluation
                built on verified DuckDB &amp; Python outputs (16 weeks: 3 Aug – 22 Nov 2026 IST).
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tabs = st.tabs(
        [
            "Executive Overview",
            "Night vs Day",
            "City Performance",
            "Unit Economics",
            "Free Delivery Experiment",
            "Data Quality & Methodology",
        ]
    )

    if df.empty:
        st.warning("No orders match the current filter selection. Please broaden your sidebar filters.")
        return

    # -------------------------------------------------------------------------
    # TAB 1 — EXECUTIVE OVERVIEW
    # -------------------------------------------------------------------------
    with tabs[0]:
        total_orders = len(df)
        night_df = df[df["is_night"]]
        day_df = df[~df["is_night"]]
        night_orders = len(night_df)
        night_share = (100.0 * night_orders / total_orders) if total_orders else 0.0
        night_net_rev = float(night_df["net_revenue"].sum())
        night_var_cm = float(night_df["variable_contribution"].sum())
        night_fixed_alloc = fixed_cost_filtered if is_full_exp_group else float(night_df["allocated_night_store_cost"].sum())
        night_full_cm = night_var_cm - night_fixed_alloc
        night_cm_po = (night_full_cm / night_orders) if night_orders else 0.0

        cards = [
            kpi_card_html("Delivered Orders (Filtered)", f"{total_orders:,}", f"{len(sel_cities)} cities · W{sel_weeks[0]}–W{sel_weeks[1]}", "violet"),
            kpi_card_html("Night Orders", f"{night_orders:,}", f"{night_share:.2f}% share", "amber"),
            kpi_card_html("Night Net Revenue", _fmt_inr(night_net_rev, compact=True), f"₹{(night_net_rev / night_orders if night_orders else 0):,.2f}/order", "violet"),
            kpi_card_html("Night Contribution (Loaded)", _fmt_inr(night_full_cm, compact=True), f"Before fixed: {_fmt_inr(night_var_cm, compact=True)}", "coral" if night_full_cm < 0 else "mint"),
            kpi_card_html("Night CM / Order", _fmt_inr(night_cm_po), "Loss after fixed" if night_cm_po < 0 else "Profitable", "coral" if night_cm_po < 0 else "mint"),
        ]
        st.markdown(f'<div class="kpi-grid">{"".join(cards)}</div>', unsafe_allow_html=True)

        st.markdown(
            """
            <div class="verdict-box">
                <strong>Executive Verdict (Verified Full Post-Launch Baseline):</strong>
                Zippto Night Owl is currently <strong>losing money — −₹6.32 lakh (−₹631,513.43, or −₹21.52/order)</strong> over Weeks 9–16.
                Variable order economics are <strong>healthy (+₹48.71/order before fixed costs)</strong>; the loss stems from under-absorbed
                <strong>₹20.61 lakh fixed night-store costs</strong> (especially Hyderabad −₹52.14/order &amp; Gurugram −₹50.65/order) and a
                <strong>value-destructive blanket free-delivery experiment</strong> (−₹12.48/user variable contribution impact).
            </div>
            """,
            unsafe_allow_html=True,
        )

        col1, col2 = st.columns(2)
        with col1:
            n_cm = night_full_cm
            d_cm = float(day_df["variable_contribution"].sum())
            st.plotly_chart(
                bar_comparison_chart(
                    ["Night (Fully Loaded)", "Night (Variable)", "Day"],
                    [n_cm, night_var_cm, d_cm],
                    "Total Contribution Margin Comparison (₹)",
                    y_title="₹",
                    colors=[CORAL if n_cm < 0 else MINT, AMBER, MINT],
                    text_fmt="₹{:,.0f}",
                    theme=theme,
                ),
                use_container_width=True,
                key="executive_contribution_comparison",
            )
        with col2:
            st.plotly_chart(
                bar_comparison_chart(
                    ["Night (00–04 IST)", "Day (All Other)"],
                    [night_orders, len(day_df)],
                    "Delivered Order Volume Split",
                    y_title="Orders",
                    colors=[VIOLET, INDIGO],
                    text_fmt="{:,.0f}",
                    theme=theme,
                ),
                use_container_width=True,
                key="executive_order_volume_split",
            )

    # -------------------------------------------------------------------------
    # TAB 2 — NIGHT VS DAY
    # -------------------------------------------------------------------------
    with tabs[1]:
        st.markdown("#### Night (`00:00–04:00 IST`) vs Day Operational & Financial Comparison")
        comp_rows = []
        for dn in ["night", "day"]:
            sub = df[df["day_night"] == dn]
            if sub.empty:
                continue
            cnt = len(sub)
            gmv = float(sub["gmv"].sum())
            ref = float(sub["refund_amount"].sum())
            net_rev = float(sub["net_revenue"].sum())
            var_cm = float(sub["variable_contribution"].sum())
            fix_c = (fixed_cost_filtered if is_full_exp_group else float(sub["allocated_night_store_cost"].sum())) if dn == "night" else 0.0
            comp_rows.append(
                {
                    "Window": dn.title(),
                    "Orders": cnt,
                    "AOV (GMV ₹)": round(gmv / cnt, 2),
                    "On-Time %": round(100.0 * float(sub["is_on_time"].mean()), 2),
                    "Refund Rate (GMV %)": round(100.0 * ref / gmv, 2) if gmv else 0.0,
                    "Net Revenue / Order (₹)": round(net_rev / cnt, 2),
                    "Variable CM / Order (₹)": round(var_cm / cnt, 2),
                    "Loaded CM / Order (₹)": round((var_cm - fix_c) / cnt, 2),
                }
            )
        comp_df = pd.DataFrame(comp_rows)
        st.dataframe(comp_df, use_container_width=True, hide_index=True)

        c1, c2, c3 = st.columns(3)
        if not comp_df.empty:
            with c1:
                st.plotly_chart(
                    bar_comparison_chart(comp_df["Window"].tolist(), comp_df["AOV (GMV ₹)"].tolist(), "Average Order Value (₹)", colors=[VIOLET, INDIGO], text_fmt="₹{:.2f}", height=300, theme=theme),
                    use_container_width=True,
                    key="night_day_aov_chart",
                )
            with c2:
                st.plotly_chart(
                    bar_comparison_chart(comp_df["Window"].tolist(), comp_df["On-Time %"].tolist(), "On-Time Delivery %", colors=[MINT, AMBER], text_fmt="{:.2f}%", height=300, theme=theme),
                    use_container_width=True,
                    key="night_day_on_time_chart",
                )
            with c3:
                st.plotly_chart(
                    bar_comparison_chart(comp_df["Window"].tolist(), comp_df["Refund Rate (GMV %)"].tolist(), "Refund Rate (GMV %)", colors=[CORAL, INDIGO], text_fmt="{:.2f}%", height=300, theme=theme),
                    use_container_width=True,
                    key="night_day_refund_chart",
                )

        hourly_df = (
            df.groupby("hour", as_index=False)
            .agg(delivered_orders=("order_id", "count"), avg_contribution_margin=("contribution_margin", "mean"))
            .sort_values("hour")
        )
        st.plotly_chart(hourly_trend_chart(hourly_df, theme=theme), use_container_width=True, key="night_day_hourly_trend")

    # -------------------------------------------------------------------------
    # TAB 3 — CITY PERFORMANCE
    # -------------------------------------------------------------------------
    with tabs[2]:
        st.markdown("#### City-Wise Night Performance & Profitability Ranking")
        night_city_base = df[df["is_night"]].copy()
        if night_city_base.empty:
            st.info("Select `'night'` in the Order Window filter and include Weeks 9–16 to view city night performance.")
        else:
            city_agg = (
                night_city_base.groupby("city", as_index=False)
                .agg(
                    night_orders=("order_id", "count"),
                    net_gmv=("net_gmv", "sum"),
                    net_revenue=("net_revenue", "sum"),
                    variable_cm=("variable_contribution", "sum"),
                    alloc_fixed=("allocated_night_store_cost", "sum"),
                )
            )
            # Recompute exact fixed cost per city when both experiment groups are active
            fixed_list = []
            sn_list = []
            for c_name in city_agg["city"]:
                fc_val, sn_val = compute_fixed_cost_for_filter(spine_df, [c_name], sel_weeks, ["night"])
                fixed_list.append(fc_val if is_full_exp_group else float(city_agg.loc[city_agg["city"] == c_name, "alloc_fixed"].iloc[0]))
                sn_list.append(sn_val)
            city_agg["store_nights"] = sn_list
            city_agg["fixed_night_cost"] = fixed_list
            city_agg["loaded_cm"] = city_agg["variable_cm"] - city_agg["fixed_night_cost"]
            city_agg["cm_per_night_order"] = city_agg["loaded_cm"] / city_agg["night_orders"]
            city_agg["orders_per_store_night"] = city_agg.apply(
                lambda r: (r["night_orders"] / r["store_nights"]) if r["store_nights"] > 0 else 0.0, axis=1
            )
            city_agg = city_agg.sort_values("cm_per_night_order", ascending=True).reset_index(drop=True)
            city_agg["rank_worst_first"] = city_agg.index + 1

            st.markdown(
                """
                <div class="insight-box">
                    <strong>Key City Insight (Full Post-Launch Baseline):</strong>
                    <strong>Hyderabad (−₹52.14/order)</strong> and <strong>Gurugram (−₹50.65/order)</strong> are the two weakest-performing cities,
                    generating <strong>83.8% of total Night Owl losses</strong> (−₹5.29L of −₹6.32L) with ~23 orders/store-night.
                    <strong>Bengaluru (−₹1.77/order, 45.0 orders/store-night)</strong> and <strong>Mumbai (−₹9.41/order, 40.1 orders/store-night)</strong>
                    are close to the ~47 orders/store-night break-even threshold.
                </div>
                """,
                unsafe_allow_html=True,
            )

            col1, col2 = st.columns(2)
            with col1:
                st.plotly_chart(
                    bar_comparison_chart(
                        city_agg["city"].tolist(),
                        city_agg["cm_per_night_order"].round(2).tolist(),
                        "Contribution Margin per Night Order by City (₹)",
                        y_title="₹ / Night Order",
                        colors=[CORAL if v < -20 else (AMBER if v < 0 else MINT) for v in city_agg["cm_per_night_order"]],
                        text_fmt="₹{:.2f}",
                        theme=theme,
                    ),
                    use_container_width=True,
                    key="city_contribution_chart",
                )
            with col2:
                st.plotly_chart(
                    bar_comparison_chart(
                        city_agg["city"].tolist(),
                        city_agg["night_orders"].tolist(),
                        "Night Order Volume by City",
                        y_title="Night Orders",
                        colors=[CORAL, AMBER, INDIGO, VIOLET],
                        text_fmt="{:,.0f}",
                        theme=theme,
                    ),
                    use_container_width=True,
                    key="city_night_orders_chart",
                )

            show_cols = city_agg[
                ["rank_worst_first", "city", "night_orders", "store_nights", "orders_per_store_night", "net_gmv", "variable_cm", "fixed_night_cost", "loaded_cm", "cm_per_night_order"]
            ].copy()
            for col in ["orders_per_store_night", "net_gmv", "variable_cm", "fixed_night_cost", "loaded_cm", "cm_per_night_order"]:
                show_cols[col] = show_cols[col].round(2)
            st.dataframe(show_cols, use_container_width=True, hide_index=True)

    # -------------------------------------------------------------------------
    # TAB 4 — UNIT ECONOMICS
    # -------------------------------------------------------------------------
    with tabs[3]:
        st.markdown("#### Unit Economics, Fixed Cost Absorption & Break-Even Analysis")
        ndf = df[df["is_night"]]
        if not ndf.empty:
            n_cnt = len(ndf)
            nr_po = float(ndf["net_revenue"].sum()) / n_cnt
            rc_po = float(ndf["rider_cost"].sum()) / n_cnt
            pk_po = float(ndf["packaging_cost"].sum()) / n_cnt
            var_po = nr_po - rc_po - pk_po
            fc_tot = fixed_cost_filtered if is_full_exp_group else float(ndf["allocated_night_store_cost"].sum())
            fc_po = fc_tot / n_cnt
            cm_po = var_po - fc_po
            be_orders_per_sn = (NIGHT_STORE_COST_INR / var_po) if var_po > 0 else float("inf")

            ue_cards = [
                kpi_card_html("Net Revenue / Night Order", f"₹{nr_po:,.2f}", "22%×(GMV−disc)+fee", "violet"),
                kpi_card_html("Variable Cost / Night Order", f"₹{rc_po + pk_po:,.2f}", f"Rider ₹{rc_po:.0f} + Pack ₹{pk_po:.0f}", "amber"),
                kpi_card_html("Variable CM / Night Order", f"₹{var_po:,.2f}", "Before fixed store cost", "mint" if var_po > 0 else "coral"),
                kpi_card_html("Fixed Store Cost / Order", f"₹{fc_po:,.2f}", f"{active_store_nights} store-nights", "coral"),
                kpi_card_html("Break-Even / Store-Night", f"{be_orders_per_sn:.1f} ord", "₹2,300 ÷ Variable CM", "amber"),
            ]
            st.markdown(f'<div class="kpi-grid">{"".join(ue_cards)}</div>', unsafe_allow_html=True)

            st.plotly_chart(unit_economics_waterfall(nr_po, rc_po, pk_po, fc_po, cm_po, theme=theme), use_container_width=True, key="unit_economics_waterfall")
        else:
            st.info("No night orders in current filter selection to render the night waterfall.")

        st.markdown(
            """
            <div class="insight-box">
                <strong>Variable vs Fully Loaded Contribution:</strong>
                <em>Variable contribution</em> (<code>net_revenue − rider_cost − packaging_cost</code>) measures whether an incremental night order pays for its own fulfillment.
                <em>Fully loaded contribution</em> additionally deducts the shared <strong>₹2,300/night-enabled store/night</strong> fixed cost pool across the 896 post-launch store-nights.
                Use <strong>variable contribution</strong> for short-run pricing/promo decisions and <strong>fully loaded contribution</strong> for store open/close decisions.
            </div>
            """,
            unsafe_allow_html=True,
        )

        weekly_df = (
            df.groupby(["week_number", "day_night"], as_index=False)
            .agg(delivered_orders=("order_id", "count"), avg_cm=("contribution_margin", "mean"))
        )
        col1, col2 = st.columns(2)
        with col1:
            st.plotly_chart(weekly_margin_chart(weekly_df, theme=theme), use_container_width=True, key="weekly_margin_trend")
        with col2:
            h_df = (
                df.groupby("hour", as_index=False)
                .agg(delivered_orders=("order_id", "count"), avg_contribution_margin=("contribution_margin", "mean"))
            )
            st.plotly_chart(hourly_trend_chart(h_df, theme=theme), use_container_width=True, key="unit_economics_hourly_trend")

    # -------------------------------------------------------------------------
    # TAB 5 — FREE DELIVERY EXPERIMENT (FULL 42,000 ITT POPULATION)
    # -------------------------------------------------------------------------
    with tabs[4]:
        st.markdown("#### Free-Delivery Experiment — Full 42,000-User Intent-to-Treat (ITT) Results")
        st.markdown(
            """
            <div class="insight-box">
                <strong>ITT Integrity Notice:</strong> Sidebar filters do <strong>not</strong> alter the randomized experiment table below.
                Every metric includes all <strong>42,000 assigned customers</strong> (<code>free_delivery = 21,098</code>,
                <code>control = 20,902</code>), including zero-order users, over Weeks 9–16 (<code>2026-09-28</code> to <code>2026-11-22 IST</code>).
                SRM check: <strong>PASS</strong> (<code>χ² = 0.9147, p = 0.339</code>) · City balance: <strong>PASS</strong> (<code>p = 0.492</code>).
            </div>
            """,
            unsafe_allow_html=True,
        )

        m_map = {m["metric"]: m for m in exp["metrics"]}
        exp_cards = [
            kpi_card_html("Orders / User", f"{m_map['night_orders_per_user']['free_delivery_mean']:.4f}", f"+14.86% vs {m_map['night_orders_per_user']['control_mean']:.4f} (sig)", "mint"),
            kpi_card_html("Conversion Rate", f"{m_map['night_conversion_rate_pct']['free_delivery_mean']:.2f}%", "+0.35 pp (NOT sig, p=0.377)", "amber"),
            kpi_card_html("Net Revenue / User", f"₹{m_map['night_net_revenue_per_user_inr']['free_delivery_mean']:.2f}", "−7.51% vs ₹82.56 (sig)", "coral"),
            kpi_card_html("Variable CM / User*", f"₹{m_map['night_contribution_before_fixed_per_user_inr']['free_delivery_mean']:.2f}", "−₹12.48 (−30.96%, sig)", "coral"),
            kpi_card_html("Fully Loaded CM / User", f"−₹{abs(m_map['night_contribution_after_fixed_per_user_inr']['free_delivery_mean']):.2f}", "−₹19.17 (4.55× deeper loss)", "coral"),
        ]
        st.markdown(f'<div class="kpi-grid">{"".join(exp_cards)}</div>', unsafe_allow_html=True)

        # Full ITT metrics table
        exp_rows = []
        for m in exp["metrics"]:
            pv = "N/A (all 0)" if m["p_value"] is None else (f"{m['p_value']:.2e}" if m["p_value"] < 0.001 else f"{m['p_value']:.4f}")
            exp_rows.append(
                {
                    "Metric": m["metric"],
                    "free_delivery": m["free_delivery_mean"],
                    "control": m["control_mean"],
                    "Abs Lift": m["abs_lift"],
                    "Change vs Control": m["rel_lift_label"],
                    "95% CI": f"[{m['ci_95_low']}, {m['ci_95_high']}]",
                    "p-value": pv,
                    "Significant (α=0.05)": "Yes" if m["significant_at_0_05"] else "No",
                }
            )
        st.dataframe(pd.DataFrame(exp_rows), use_container_width=True, hide_index=True)

        col1, col2 = st.columns(2)
        with col1:
            fig_cm = go.Figure(
                data=[
                    go.Bar(
                        name="free_delivery",
                        x=["Net Revenue / User", "Variable CM / User", "Fully Loaded CM / User"],
                        y=[
                            m_map["night_net_revenue_per_user_inr"]["free_delivery_mean"],
                            m_map["night_contribution_before_fixed_per_user_inr"]["free_delivery_mean"],
                            m_map["night_contribution_after_fixed_per_user_inr"]["free_delivery_mean"],
                        ],
                        marker_color=VIOLET,
                    ),
                    go.Bar(
                        name="control",
                        x=["Net Revenue / User", "Variable CM / User", "Fully Loaded CM / User"],
                        y=[
                            m_map["night_net_revenue_per_user_inr"]["control_mean"],
                            m_map["night_contribution_before_fixed_per_user_inr"]["control_mean"],
                            m_map["night_contribution_after_fixed_per_user_inr"]["control_mean"],
                        ],
                        marker_color=MINT,
                    ),
                ]
            )
            fig_cm.update_layout(barmode="group")
            st.plotly_chart(apply_night_theme(fig_cm, "Treatment vs Control — Per-User Economics (₹)", height=340, theme=theme), use_container_width=True, key="experiment_per_user_economics")
        with col2:
            st.markdown(
                """
                <div class="verdict-box">
                    <strong>Why More Orders Did Not Mean More Profit:</strong><br/>
                    • <strong>Volume grew +14.86%</strong> via repeat frequency (conversion was flat at +0.35 pp, <code>p=0.377</code>).<br/>
                    • Waiving the <strong>₹25 delivery fee</strong> cut net revenue/user by <strong>−7.51% (−₹6.20)</strong> while every incremental order still incurred <strong>₹58 rider + ₹7 packaging cost</strong>.<br/>
                    • Primary incremental impact (<em>before fixed store costs</em>): <strong>−₹12.48/user (−30.96%, p=5.50e-48)</strong>.<br/>
                    • Shared fixed cost allocation pushed an extra <strong>+₹6.69/user</strong> onto <code>free_delivery</code> simply because it ordered more, widening the fully loaded gap to <strong>−₹19.17/user (4.55× deeper loss)</strong>.
                </div>
                """,
                unsafe_allow_html=True,
            )

    # -------------------------------------------------------------------------
    # TAB 6 — DATA QUALITY & METHODOLOGY
    # -------------------------------------------------------------------------
    with tabs[5]:
        st.markdown("#### Data Cleaning Reconciliation, Validation & Definitions")
        fc = dq["final_counts"]
        dedup = dq["deduplication"]
        dq_cards = [
            kpi_card_html("Raw Order Rows", f"{dq['raw_orders_rows']:,}", "orders.csv (immutable)", "violet"),
            kpi_card_html("Duplicates Removed (Q10)", f"{dedup['total_duplicate_rows_removed']:,}", f"{dedup['exact_duplicate_rows_removed']:,} exact + {dedup['canonical_duplicate_rows_removed']:,} canon", "amber"),
            kpi_card_html("Test Orders Excluded", f"{dq['test_orders']['test_orders_removed']:,}", "C_TEST_QA only", "amber"),
            kpi_card_html("Raw UTC Rows (Q11)", f"{dq['raw_source_system_counts']['legacy_pos_utc']:,}", "Converted to IST (+05:30)", "violet"),
            kpi_card_html("Delivered Orders (Q1)", f"{fc['cleaned_orders_delivered']:,}", "Exact reconciliation: PASS", "mint"),
        ]
        st.markdown(f'<div class="kpi-grid">{"".join(dq_cards)}</div>', unsafe_allow_html=True)

        rec_rows = [
            {"Step": "Raw orders.csv input", "Rows": dq["raw_orders_rows"], "Notes": "238,025 app (IST) + 102,224 legacy_pos (UTC)"},
            {"Step": "Exact duplicates removed", "Rows": -dedup["exact_duplicate_rows_removed"], "Notes": "Identical across all 15 raw columns"},
            {"Step": "Canonical duplicates removed", "Rows": -dedup["canonical_duplicate_rows_removed"], "Notes": "Same order after city & IST timestamp standardization (0 unresolved conflicts)"},
            {"Step": "Test orders excluded", "Rows": -dq["test_orders"]["test_orders_removed"], "Notes": "All belonged to customer_id = C_TEST_QA (0 real orphan customers)"},
            {"Step": "Cleaned delivered orders", "Rows": fc["cleaned_orders_delivered"], "Notes": "100% inside 16-week IST window (3 Aug – 22 Nov 2026)"},
            {"Step": "Cleaned refunds (separate)", "Rows": fc["cleaned_refunds"], "Notes": "66 full + 9,939 partial refunds linked 1:1 via base_order_id (36 Week-17 late refunds)"},
            {"Step": "Cleaned cancelled (separate)", "Rows": fc["cleaned_cancelled_orders"], "Notes": "Preserved separately for auditability"},
        ]
        st.dataframe(pd.DataFrame(rec_rows), use_container_width=True, hide_index=True)

        col1, col2 = st.columns(2)
        with col1:
            st.markdown(
                """
                **Metric Definitions & Formulas**
                - **Night Window:** `00:00–04:00 IST` (all other hours = Day)
                - **Since Launch:** `>= 2026-09-28 00:00 IST` (Weeks 9–16)
                - **Net GMV:** `SUM(gmv) − SUM(refund_amount)`
                - **Net Revenue:** `0.22 × (gmv − discount) + delivery_fee`
                - **Variable CM:** `net_revenue − rider_cost_by_hour − 7.0`
                - **Fully Loaded CM:** `variable_cm − allocated_night_store_cost` (`₹2,300/store/night` across 16 stores × 56 nights)
                """
            )
        with col2:
            st.markdown(
                """
                **Methodology & Limitations**
                - Raw files in `data/raw/` verified untouched via SHA-256 checksums.
                - **102,359** raw city values normalized to 4 canonical cities (`0` dimension mismatches).
                - All **17/17** data validation checks and automated unit tests pass.
                - Experiment reflects an 8-week window across 4 cities; long-term LTV, competitive response, and daytime cannibalization are outside the dataset scope.
                - Cost sheets model average hourly rider and fixed store costs rather than real-time marginal dispatch payouts.
                """
            )


if __name__ == "__main__":
    main()
