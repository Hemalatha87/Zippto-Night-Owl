"""Night Owl Analytics — Zippto profitability command center."""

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
    calculate_executive_kpis,
    compute_fixed_cost_for_filter,
    filter_orders,
    load_json_artifacts,
    load_orders_enriched,
    load_store_night_spine,
)
from components.ui import (
    brand_header,
    insight_panel,
    kpi_card,
    section_heading,
    status_strip,
)

CSS_PATH = Path("dashboard/assets/styles.css")

SECTIONS = [
    ("Executive Overview", ":material/dashboard:", "Executive Overview"),
    ("Night vs Day", ":material/compare_arrows:", "Night vs Day Performance"),
    ("City Performance", ":material/location_city:", "City Performance"),
    ("Unit Economics", ":material/monitoring:", "Unit Economics"),
    ("Experiment", ":material/science:", "Free Delivery Experiment"),
    ("Methodology", ":material/fact_check:", "Data Quality & Methodology"),
]


def _fmt_inr(value: float, compact: bool = False) -> str:
    sign = "−" if value < 0 else ""
    amount = abs(value)
    if compact:
        if amount >= 1e7:
            return f"{sign}₹{amount / 1e7:.2f} Cr"
        if amount >= 1e5:
            return f"{sign}₹{amount / 1e5:.2f} L"
    return f"{sign}₹{amount:,.2f}"


@st.cache_data(show_spinner=False)
def cached_load_artifacts() -> dict:
    return load_json_artifacts()


@st.cache_data(show_spinner=False)
def cached_load_orders() -> pd.DataFrame:
    return load_orders_enriched()


@st.cache_data(show_spinner=False)
def cached_load_spine() -> pd.DataFrame:
    return load_store_night_spine()


def render_theme_css(theme: str) -> None:
    css = CSS_PATH.read_text(encoding="utf-8") if CSS_PATH.exists() else ""
    if theme == "light":
        tokens = """
        :root {
          --canvas:#F3F5F7; --surface:#FFFFFF; --surface-strong:#FBFCFD;
          --surface-muted:#EEF2F3; --ink:#1E2935; --ink-strong:#151F29;
          --muted:#6C7785; --border:#DDE3E6; --border-strong:#C9D2D6;
          --mint:#2E9C8F; --mint-strong:#20766D; --mint-soft:#E7F4F1;
          --amber:#B88335; --amber-soft:#F6EEDC; --coral:#C65D68;
          --coral-soft:#F9E8EA; --slate:#718091; --violet:#7C6FB1;
          --violet-soft:#F0EDF8; --shadow:rgba(31,45,55,.10);
          --header-bg:#FFFFFF;
        }
        """
    else:
        tokens = """
        :root {
          --canvas:#10141C; --surface:#1A202A; --surface-strong:#202733;
          --surface-muted:#252D39; --ink:#F2F5F7; --ink-strong:#FFFFFF;
          --muted:#A9B3BF; --border:#313B48; --border-strong:#414E5C;
          --mint:#67C3B5; --mint-strong:#89D1C6; --mint-soft:#203A38;
          --amber:#D1A45D; --amber-soft:#3B3426; --coral:#DD7D86;
          --coral-soft:#402B30; --slate:#98A5B3; --violet:#AAA0CF;
          --violet-soft:#302D43; --shadow:rgba(0,0,0,.34);
          --header-bg:#171C25;
        }
        """
    st.html(f"<style>{css}\n{tokens}</style>")


def toggle_theme() -> None:
    st.session_state.theme_mode = "dark" if st.session_state.theme_mode == "light" else "light"
    st.rerun()


def render_header(theme: str) -> None:
    left, right = st.columns([11, 1], vertical_alignment="center")
    with left:
        st.markdown(brand_header(theme), unsafe_allow_html=True)
    with right:
        icon = ":material/light_mode:" if theme == "dark" else ":material/dark_mode:"
        tooltip = "Switch to light mode" if theme == "dark" else "Switch to dark mode"
        st.button(
            "",
            icon=icon,
            help=tooltip,
            key="night_owl_theme_toggle",
            on_click=toggle_theme,
            width="stretch",
        )


def render_navigation() -> str:
    options = [f"{icon} {label}" for label, icon, _ in SECTIONS]
    active = st.segmented_control(
        "Primary navigation",
        options,
        default=options[0],
        key="night_owl_active_section",
        label_visibility="collapsed",
    )
    if not active:
        active_label = "Executive Overview"
    else:
        active_label = "Executive Overview"
        for option, (_, _, label) in zip(options, SECTIONS):
            if option == active:
                active_label = label
                break

    previous = st.session_state.setdefault("_active_dashboard_section", "")
    st.session_state["_kpi_entrance"] = previous != active_label
    st.session_state["_active_dashboard_section"] = active_label
    return active_label


def kpi_grid(kpis: list[str]) -> None:
    entrance = " kpi-grid-enter" if st.session_state.get("_kpi_entrance", False) else ""
    st.markdown(f'<div class="command-kpi-grid{entrance}">{"".join(kpis)}</div>', unsafe_allow_html=True)
    if entrance:
        st.session_state["_kpi_entrance"] = False


def render_filters(orders_all: pd.DataFrame) -> tuple[list[str], bool, tuple[int, int], tuple[date, date], list[str], list[str]]:
    with st.expander("Filter command center", expanded=False):
        all_cities = sorted(orders_all["city"].unique().tolist())
        cities = st.pills(
            "Cities",
            all_cities,
            selection_mode="multi",
            default=all_cities,
            key="filter_cities",
        )
        if not cities:
            cities = all_cities

        row1 = st.columns([1.15, 1.7, 1.7, 1.15], vertical_alignment="bottom")
        with row1[0]:
            post_launch = st.toggle(
                "Post-launch",
                value=True,
                key="filter_post_launch",
            )
        minimum_week = 9 if post_launch else 1
        with row1[1]:
            week_range = st.slider(
                "Week range",
                min_value=minimum_week,
                max_value=16,
                value=(minimum_week, 16),
                key="filter_weeks",
            )
        date_min = date(2026, 9, 28) if post_launch else date(2026, 8, 3)
        with row1[2]:
            date_range = st.date_input(
                "Date range",
                value=(date_min, date(2026, 11, 22)),
                min_value=date(2026, 8, 3),
                max_value=date(2026, 11, 22),
                key="filter_dates",
            )
            if not isinstance(date_range, tuple) or len(date_range) != 2:
                date_range = (date_min, date(2026, 11, 22))
        with row1[3]:
            st.caption("W9 = 28 Sep launch")

        row2 = st.columns(2, gap="medium")
        with row2[0]:
            order_window = st.pills(
                "Order window",
                ["night", "day"],
                selection_mode="multi",
                default=["night", "day"],
                key="filter_order_window",
            )
            if not order_window:
                order_window = ["night", "day"]
        with row2[1]:
            experiment_group = st.pills(
                "Descriptive experiment filter",
                ["free_delivery", "control"],
                selection_mode="multi",
                default=["free_delivery", "control"],
                key="filter_experiment",
            )
            if not experiment_group:
                experiment_group = ["free_delivery", "control"]

    return cities, post_launch, week_range, date_range, order_window, experiment_group


def executive_overview(
    df: pd.DataFrame,
    fixed_cost_filtered: float,
    is_full_exp_group: bool,
    sel_cities: list[str],
    sel_weeks: tuple[int, int],
    theme: str,
) -> None:
    st.markdown(
        section_heading(
            "Are late-night orders making or losing money?",
            "Executive profitability view across the selected period and city set.",
        ),
        unsafe_allow_html=True,
    )

    total_orders = len(df)
    night_df = df[df["is_night"]]
    day_df = df[~df["is_night"]]
    night_orders = len(night_df)
    night_share = 100.0 * night_orders / total_orders if total_orders else 0.0
    night_net_rev = float(night_df["net_revenue"].sum())
    night_var_cm = float(night_df["variable_contribution"].sum())
    night_fixed_alloc = fixed_cost_filtered if is_full_exp_group else float(night_df["allocated_night_store_cost"].sum())
    night_full_cm = night_var_cm - night_fixed_alloc
    night_cm_po = night_full_cm / night_orders if night_orders else 0.0
    executive_kpis = calculate_executive_kpis(
        df,
        fixed_cost_filtered,
        is_full_exp_group,
    )

    kpis = [
        kpi_card("Total delivered orders", f"{executive_kpis['delivered_orders']:,}", f"{len(sel_cities)} cities · W{sel_weeks[0]}–W{sel_weeks[1]}", "slate"),
        kpi_card("GMV", _fmt_inr(executive_kpis["gmv"], compact=True), "Gross merchandise value", "violet"),
        kpi_card("Average Order Value", f"₹{executive_kpis['aov']:,.2f}", "GMV / delivered order", "mint"),
        kpi_card("Contribution Margin / Order", f"₹{executive_kpis['cm_per_order']:,.2f}", "Loaded contribution", "coral" if executive_kpis["cm_per_order"] < 0 else "mint"),
        kpi_card("Customer Repeat Rate", f"{executive_kpis['repeat_rate']:.2f}%", "Customers with ≥2 orders", "mint"),
        kpi_card("On-time Delivery", f"{executive_kpis['on_time_pct']:.2f}%", "Delivered within promised minutes", "slate"),
    ]
    kpi_grid(kpis)

    st.markdown(
        insight_panel(
            "Night operations are losing money after fixed-cost absorption",
            '<span class="verdict-positive"><strong>Positive variable contribution:</strong> ₹48.71 per night order before fixed costs.</span> '
            '<span class="verdict-negative"><strong>Fully loaded result:</strong> −₹6.32 lakh, or −₹21.52 per night order.</span> '
            "The gap is primarily driven by ₹20.61 lakh of fixed night-store costs and the value-destructive blanket free-delivery experiment.",
            tone="coral",
            eyebrow="Executive verdict",
        ),
        unsafe_allow_html=True,
    )

    left, right = st.columns([1.15, 0.85], gap="medium")
    with left:
        n_cm = night_full_cm
        d_cm = float(day_df["variable_contribution"].sum())
        st.plotly_chart(
            bar_comparison_chart(
                ["Night · fully loaded", "Night · variable", "Day"],
                [n_cm, night_var_cm, d_cm],
                "Contribution margin comparison",
                y_title="Contribution ₹",
                colors=[CORAL if n_cm < 0 else MINT, AMBER, MINT],
                text_fmt="₹{:,.0f}",
                height=365,
                theme=theme,
            ),
            use_container_width=True,
            key="executive_contribution_comparison_v2",
        )
    with right:
        st.plotly_chart(
            bar_comparison_chart(
                ["Night", "Day"],
                [night_orders, len(day_df)],
                "Delivered order volume",
                y_title="Orders",
                colors=[MINT, INDIGO],
                text_fmt="{:,.0f}",
                height=365,
                theme=theme,
            ),
            use_container_width=True,
            key="executive_order_volume_v2",
        )


def night_vs_day(df: pd.DataFrame, fixed_cost_filtered: float, is_full_exp_group: bool, theme: str) -> None:
    st.markdown(
        section_heading(
            "Night vs day performance",
            "Operational and financial comparison across the selected population.",
        ),
        unsafe_allow_html=True,
    )
    comp_rows = []
    for day_night in ["night", "day"]:
        sub = df[df["day_night"] == day_night]
        if sub.empty:
            continue
        count = len(sub)
        gmv = float(sub["gmv"].sum())
        refund = float(sub["refund_amount"].sum())
        net_rev = float(sub["net_revenue"].sum())
        variable_cm = float(sub["variable_contribution"].sum())
        fixed = fixed_cost_filtered if day_night == "night" and is_full_exp_group else (
            float(sub["allocated_night_store_cost"].sum()) if day_night == "night" else 0.0
        )
        comp_rows.append({
            "Window": day_night.title(),
            "Orders": count,
            "AOV (₹)": round(gmv / count, 2),
            "On-time": round(100.0 * float(sub["is_on_time"].mean()), 2),
            "Refund rate": round(100.0 * refund / gmv, 2) if gmv else 0.0,
            "Revenue / order": round(net_rev / count, 2),
            "Variable CM / order": round(variable_cm / count, 2),
            "Loaded CM / order": round((variable_cm - fixed) / count, 2),
        })
    comp_df = pd.DataFrame(comp_rows)

    night_share_pct = 100.0 * len(df[df["is_night"]]) / len(df) if len(df) else 0.0
    st.markdown(
        status_strip([
            ("Night share", f"{night_share_pct:.1f}%", "mint"),
            ("Night AOV", f"₹{comp_df.loc[comp_df['Window']=='Night','AOV (₹)'].iloc[0]:,.2f}" if "Night" in comp_df["Window"].values else "—", "neutral"),
            ("Night on-time", f"{comp_df.loc[comp_df['Window']=='Night','On-time'].iloc[0]:.2f}%" if "Night" in comp_df["Window"].values else "—", "amber"),
            ("Night loaded CM", f"{comp_df.loc[comp_df['Window']=='Night','Loaded CM / order'].iloc[0]:,.2f}" if "Night" in comp_df["Window"].values else "—", "coral"),
        ]),
        unsafe_allow_html=True,
    )
    st.dataframe(comp_df, use_container_width=True, hide_index=True)

    c1, c2, c3 = st.columns(3, gap="medium")
    if not comp_df.empty:
        with c1:
            st.plotly_chart(bar_comparison_chart(comp_df["Window"].tolist(), comp_df["AOV (₹)"].tolist(), "Average order value", y_title="₹", colors=[MINT, INDIGO], text_fmt="₹{:.2f}", height=300, theme=theme), use_container_width=True, key="night_day_aov_v2")
        with c2:
            st.plotly_chart(bar_comparison_chart(comp_df["Window"].tolist(), comp_df["On-time"].tolist(), "On-time delivery", y_title="%", colors=[MINT, AMBER], text_fmt="{:.2f}%", height=300, theme=theme), use_container_width=True, key="night_day_on_time_v2")
        with c3:
            st.plotly_chart(bar_comparison_chart(comp_df["Window"].tolist(), comp_df["Refund rate"].tolist(), "Refund rate", y_title="% of GMV", colors=[CORAL, INDIGO], text_fmt="{:.2f}%", height=300, theme=theme), use_container_width=True, key="night_day_refund_v2")

    hourly = df.groupby("hour", as_index=False).agg(delivered_orders=("order_id", "count"), avg_contribution_margin=("contribution_margin", "mean")).sort_values("hour")
    st.plotly_chart(hourly_trend_chart(hourly, theme=theme), use_container_width=True, key="night_day_hourly_v2")


def city_performance(df: pd.DataFrame, spine_df: pd.DataFrame, sel_cities: list[str], sel_weeks: tuple[int, int], is_full_exp_group: bool, theme: str) -> None:
    st.markdown(
        section_heading("City performance", "Night economics ranked by fully loaded contribution per order."),
        unsafe_allow_html=True,
    )
    night_city = df[df["is_night"]].copy()
    if night_city.empty:
        st.info("No night orders match the current filters.")
        return

    city_agg = night_city.groupby("city", as_index=False).agg(
        night_orders=("order_id", "count"),
        net_gmv=("net_gmv", "sum"),
        net_revenue=("net_revenue", "sum"),
        variable_cm=("variable_contribution", "sum"),
        alloc_fixed=("allocated_night_store_cost", "sum"),
    )
    fixed_values = []
    store_nights_values = []
    for city in city_agg["city"]:
        fixed, store_nights = compute_fixed_cost_for_filter(spine_df, [city], sel_weeks, ["night"])
        fixed_values.append(fixed if is_full_exp_group else float(city_agg.loc[city_agg["city"] == city, "alloc_fixed"].iloc[0]))
        store_nights_values.append(store_nights)
    city_agg["store_nights"] = store_nights_values
    city_agg["fixed_night_cost"] = fixed_values
    city_agg["loaded_cm"] = city_agg["variable_cm"] - city_agg["fixed_night_cost"]
    city_agg["cm_per_night_order"] = city_agg["loaded_cm"] / city_agg["night_orders"]
    city_agg["orders_per_store_night"] = city_agg.apply(
        lambda row: row["night_orders"] / row["store_nights"] if row["store_nights"] else 0.0,
        axis=1,
    )
    city_agg = city_agg.sort_values("cm_per_night_order", ascending=True).reset_index(drop=True)

    weakest = city_agg.iloc[0]
    strongest = city_agg.iloc[-1]
    st.markdown(
        insight_panel(
            f"{weakest['city']} needs the most attention",
            f"<strong>{weakest['city']}: {weakest['cm_per_night_order']:.2f} per night order</strong> "
            f"at {weakest['orders_per_store_night']:.1f} orders per store-night. "
            f"<strong>Strongest city:</strong> {strongest['city']} at {strongest['cm_per_night_order']:.2f} per night order.",
            tone="amber",
            eyebrow="City signal",
        ),
        unsafe_allow_html=True,
    )

    left, right = st.columns([1.25, 0.75], gap="medium")
    with left:
        st.plotly_chart(
            bar_comparison_chart(
                city_agg["city"].tolist(),
                city_agg["cm_per_night_order"].round(2).tolist(),
                "Loaded contribution per night order",
                y_title="₹ / night order",
                colors=[CORAL if value < -20 else AMBER if value < 0 else MINT for value in city_agg["cm_per_night_order"]],
                text_fmt="₹{:.2f}",
                height=360,
                theme=theme,
            ),
            use_container_width=True,
            key="city_contribution_v2",
        )
    with right:
        st.plotly_chart(
            bar_comparison_chart(
                city_agg["city"].tolist(),
                city_agg["orders_per_store_night"].round(1).tolist(),
                "Orders per store-night",
                y_title="Orders",
                colors=[MINT, INDIGO, AMBER, CORAL],
                text_fmt="{:.1f}",
                height=360,
                theme=theme,
            ),
            use_container_width=True,
            key="city_store_night_volume_v2",
        )

    show_cols = city_agg[
        ["city", "night_orders", "store_nights", "orders_per_store_night", "net_gmv", "variable_cm", "fixed_night_cost", "loaded_cm", "cm_per_night_order"]
    ].copy()
    st.dataframe(show_cols.round({column: 2 for column in show_cols.select_dtypes("number").columns}), use_container_width=True, hide_index=True)


def unit_economics(df: pd.DataFrame, fixed_cost_filtered: float, is_full_exp_group: bool, active_store_nights: int, theme: str) -> None:
    st.markdown(
        section_heading("Unit economics", "Revenue, variable fulfillment costs, fixed store cost and contribution."),
        unsafe_allow_html=True,
    )
    night_df = df[df["is_night"]]
    if night_df.empty:
        st.info("No night orders match the current filter selection.")
        return

    count = len(night_df)
    net_rev_po = float(night_df["net_revenue"].sum()) / count
    rider_po = float(night_df["rider_cost"].sum()) / count
    pack_po = float(night_df["packaging_cost"].sum()) / count
    variable_po = net_rev_po - rider_po - pack_po
    fixed_total = fixed_cost_filtered if is_full_exp_group else float(night_df["allocated_night_store_cost"].sum())
    fixed_po = fixed_total / count
    fully_loaded_po = variable_po - fixed_po
    break_even = NIGHT_STORE_COST_INR / variable_po if variable_po > 0 else float("inf")

    kpis = [
        kpi_card("Net revenue / night order", f"₹{net_rev_po:,.2f}", "22% net pricing", "violet"),
        kpi_card("Variable cost / night order", f"₹{rider_po + pack_po:,.2f}", f"Rider ₹{rider_po:.0f} + pack ₹{pack_po:.0f}", "slate"),
        kpi_card("Variable CM / night order", f"₹{variable_po:,.2f}", "Before fixed store cost", "mint"),
        kpi_card("Fixed cost / night order", f"₹{fixed_po:,.2f}", f"{active_store_nights} store-nights", "coral"),
        kpi_card("Break-even / store-night", f"{break_even:.1f} orders", "₹2,300 / variable CM", "slate"),
    ]
    kpi_grid(kpis)

    st.plotly_chart(
        unit_economics_waterfall(net_rev_po, rider_po, pack_po, fixed_po, fully_loaded_po, theme=theme),
        use_container_width=True,
        key="unit_economics_waterfall_v2",
    )

    weekly = df.groupby(["week_number", "day_night"], as_index=False).agg(delivered_orders=("order_id", "count"), avg_cm=("contribution_margin", "mean"))
    hourly = df.groupby("hour", as_index=False).agg(delivered_orders=("order_id", "count"), avg_contribution_margin=("contribution_margin", "mean"))
    left, right = st.columns(2, gap="medium")
    with left:
        st.plotly_chart(weekly_margin_chart(weekly, theme=theme), use_container_width=True, key="unit_economics_weekly_v2")
    with right:
        st.plotly_chart(hourly_trend_chart(hourly, theme=theme), use_container_width=True, key="unit_economics_hourly_v2")


def experiment_section(exp: dict, theme: str) -> None:
    st.markdown(
        section_heading("Free delivery experiment", "Intent-to-treat results for the full randomized customer population."),
        unsafe_allow_html=True,
    )
    st.markdown(
        insight_panel(
            "42,000 assigned customers remain in every experiment view",
            "<strong>Free delivery:</strong> 21,098 customers · <strong>Control:</strong> 20,902 customers · "
            "<strong>Week 9–16:</strong> 28 Sep–22 Nov 2026 IST. "
            "SRM check passes (χ² = 0.9147, p = 0.339); city balance passes (p = 0.492).",
            tone="mint",
            eyebrow="Experiment integrity",
        ),
        unsafe_allow_html=True,
    )

    metric_map = {metric["metric"]: metric for metric in exp["metrics"]}
    kpis = [
        kpi_card("Orders / user", f"{metric_map['night_orders_per_user']['free_delivery_mean']:.4f}", "+14.86% vs control · significant", "mint"),
        kpi_card("Conversion rate", f"{metric_map['night_conversion_rate_pct']['free_delivery_mean']:.2f}%", "+0.35 pp · not significant", "slate"),
        kpi_card("Net revenue / user", f"₹{metric_map['night_net_revenue_per_user_inr']['free_delivery_mean']:.2f}", "−7.51% vs control · significant", "violet"),
        kpi_card("Variable CM / user", f"₹{metric_map['night_contribution_before_fixed_per_user_inr']['free_delivery_mean']:.2f}", "−₹12.48 · significant", "coral"),
        kpi_card("Fully loaded CM / user", f"-₹{abs(metric_map['night_contribution_after_fixed_per_user_inr']['free_delivery_mean']):.2f}", "4.55× deeper loss", "coral"),
    ]
    kpi_grid(kpis)

    experiment_rows = []
    for metric in exp["metrics"]:
        p_value = "N/A" if metric["p_value"] is None else (
            f"{metric['p_value']:.2e}" if metric["p_value"] < 0.001 else f"{metric['p_value']:.4f}"
        )
        experiment_rows.append({
            "Metric": metric["metric"],
            "Free delivery": metric["free_delivery_mean"],
            "Control": metric["control_mean"],
            "Absolute lift": metric["abs_lift"],
            "Change": metric["rel_lift_label"],
            "95% CI": f"[{metric['ci_95_low']}, {metric['ci_95_high']}]",
            "p-value": p_value,
            "Significant": "Yes" if metric["significant_at_0_05"] else "No",
        })
    st.dataframe(pd.DataFrame(experiment_rows), use_container_width=True, hide_index=True)

    weekly_novelty = exp.get("weekly_novelty", {})
    weekly_rows = weekly_novelty.get("weeks", [])
    if weekly_rows:
        week_numbers = [row["week_number"] for row in weekly_rows]
        treatment_orders = [
            row["night_orders_per_assigned_user"]["free_delivery"] for row in weekly_rows
        ]
        control_orders = [
            row["night_orders_per_assigned_user"]["control"] for row in weekly_rows
        ]
        weekly_fig = go.Figure()
        weekly_fig.add_scatter(
            x=week_numbers,
            y=treatment_orders,
            name="Free delivery",
            mode="lines+markers",
            line=dict(color=MINT, width=2.6),
            marker=dict(size=7),
            hovertemplate="Week %{x}<br>Orders/User: %{y:.4f}<extra></extra>",
        )
        weekly_fig.add_scatter(
            x=week_numbers,
            y=control_orders,
            name="Control",
            mode="lines+markers",
            line=dict(color=INDIGO, width=2.6),
            marker=dict(size=7),
            hovertemplate="Week %{x}<br>Orders/User: %{y:.4f}<extra></extra>",
        )
        weekly_fig.update_xaxes(title_text="Week Number", dtick=1)
        weekly_fig.update_yaxes(title_text="Night orders per assigned user")
        st.plotly_chart(
            apply_night_theme(
                weekly_fig,
                "Weekly novelty · night orders per assigned user",
                height=330,
                theme=theme,
            ),
            use_container_width=True,
            key="experiment_weekly_novelty_v2",
        )

    left, right = st.columns([1.15, 0.85], gap="medium")
    with left:
        fig = go.Figure()
        categories = ["Net revenue / user", "Variable CM / user", "Fully loaded CM / user"]
        fig.add_bar(name="Free delivery", x=categories, y=[
            metric_map["night_net_revenue_per_user_inr"]["free_delivery_mean"],
            metric_map["night_contribution_before_fixed_per_user_inr"]["free_delivery_mean"],
            metric_map["night_contribution_after_fixed_per_user_inr"]["free_delivery_mean"],
        ], marker_color=MINT)
        fig.add_bar(name="Control", x=categories, y=[
            metric_map["night_net_revenue_per_user_inr"]["control_mean"],
            metric_map["night_contribution_before_fixed_per_user_inr"]["control_mean"],
            metric_map["night_contribution_after_fixed_per_user_inr"]["control_mean"],
        ], marker_color=INDIGO)
        fig.update_layout(barmode="group")
        st.plotly_chart(apply_night_theme(fig, "Treatment vs control · per-user economics", height=360, theme=theme), use_container_width=True, key="experiment_per_user_v2")
    with right:
        st.markdown(
            insight_panel(
                "More orders did not produce more profit",
                "Volume increased by 14.86% through repeat frequency while conversion remained flat at +0.35 pp (p=0.377). "
                "Waiving the ₹25 delivery fee reduced net revenue while rider and packaging costs remained. "
                "The primary variable-contribution impact was −₹12.48 per user.",
                tone="coral",
                eyebrow="Experiment conclusion",
            ),
            unsafe_allow_html=True,
        )


def methodology(dq: dict) -> None:
    st.markdown(
        section_heading("Data quality & methodology", "Cleaning reconciliation, validation checks and analytical definitions."),
        unsafe_allow_html=True,
    )
    final_counts = dq["final_counts"]
    deduplication = dq["deduplication"]
    kpis = [
        kpi_card("Raw order rows", f"{dq['raw_orders_rows']:,}", "Source file · immutable", "slate"),
        kpi_card("Duplicates removed", f"{deduplication['total_duplicate_rows_removed']:,}", f"{deduplication['exact_duplicate_rows_removed']:,} exact · {deduplication['canonical_duplicate_rows_removed']:,} canonical", "slate"),
        kpi_card("Test orders excluded", f"{dq['test_orders']['test_orders_removed']:,}", "C_TEST_QA only", "coral"),
        kpi_card("Raw UTC rows", f"{dq['raw_source_system_counts']['legacy_pos_utc']:,}", "Converted to IST", "slate"),
        kpi_card("Delivered orders", f"{final_counts['cleaned_orders_delivered']:,}", "Exact reconciliation · pass", "mint"),
    ]
    kpi_grid(kpis)

    reconciliation = [
        {"Stage": "Raw order input", "Rows": dq["raw_orders_rows"], "Status": "Loaded", "Notes": "238,025 app · 102,224 legacy POS UTC"},
        {"Stage": "Exact duplicates", "Rows": -deduplication["exact_duplicate_rows_removed"], "Status": "Removed", "Notes": "Identical across all 15 raw columns"},
        {"Stage": "Canonical duplicates", "Rows": -deduplication["canonical_duplicate_rows_removed"], "Status": "Removed", "Notes": "City and IST timestamp standardized"},
        {"Stage": "Test orders", "Rows": -dq["test_orders"]["test_orders_removed"], "Status": "Excluded", "Notes": "Customer C_TEST_QA"},
        {"Stage": "Clean delivered orders", "Rows": final_counts["cleaned_orders_delivered"], "Status": "Pass", "Notes": "Inside 16-week IST window"},
        {"Stage": "Clean refunds", "Rows": final_counts["cleaned_refunds"], "Status": "Linked", "Notes": "66 full · 9,939 partial"},
        {"Stage": "Clean cancelled", "Rows": final_counts["cleaned_cancelled_orders"], "Status": "Preserved", "Notes": "Maintained separately for auditability"},
    ]
    st.dataframe(pd.DataFrame(reconciliation), use_container_width=True, hide_index=True)

    left, right = st.columns(2, gap="medium")
    with left:
        st.markdown(
            """
            <div class="method-card">
              <div class="method-eyebrow">Metric definitions</div>
              <div><strong>Night window</strong><span>00:00–04:00 IST</span></div>
              <div><strong>Post-launch</strong><span>From 28 September 2026</span></div>
              <div><strong>Net GMV</strong><span>GMV minus refunds</span></div>
              <div><strong>Net revenue</strong><span>22% × (GMV − discount) + delivery fee</span></div>
              <div><strong>Variable CM</strong><span>Net revenue − rider cost − ₹7 packaging</span></div>
              <div><strong>Fully loaded CM</strong><span>Variable CM − allocated night-store cost</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with right:
        st.markdown(
            """
            <div class="method-card">
              <div class="method-eyebrow">Validation & scope</div>
              <div><strong>Data validation</strong><span>17 of 17 checks pass</span></div>
              <div><strong>City normalization</strong><span>4 canonical cities · zero mismatches</span></div>
              <div><strong>Experiment integrity</strong><span>42,000 customers in ITT</span></div>
              <div><strong>Fixed cost model</strong><span>₹2,300 per enabled store-night</span></div>
              <div><strong>Scope limitation</strong><span>Costs are modeled averages, not live dispatch payouts</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def main() -> None:
    st.set_page_config(
        page_title="Night Owl Analytics",
        page_icon=":material/nights_stay:",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    st.session_state.setdefault("theme_mode", "light")
    theme = st.session_state.theme_mode
    render_theme_css(theme)

    render_header(theme)
    active_label = render_navigation()

    artifacts = cached_load_artifacts()
    orders_all = cached_load_orders()
    spine_df = cached_load_spine()

    dq = artifacts["dq"]
    exp = artifacts["exp"]

    cities, post_launch, weeks, date_range, order_window, experiment_group = render_filters(orders_all)

    df = filter_orders(
        orders_all,
        cities,
        weeks,
        order_window,
        experiment_group,
        post_launch_only=post_launch,
        date_range=date_range,
    )
    fixed_cost_filtered, active_store_nights = compute_fixed_cost_for_filter(
        spine_df,
        cities,
        weeks,
        order_window,
    )
    is_full_exp_group = set(experiment_group) == {"free_delivery", "control"}

    if df.empty:
        st.warning("No orders match the current filter selection. Widen the filter panel to restore the analysis.")
        return

    if active_label == "Executive Overview":
        executive_overview(df, fixed_cost_filtered, is_full_exp_group, cities, weeks, theme)
    elif active_label == "Night vs Day Performance":
        night_vs_day(df, fixed_cost_filtered, is_full_exp_group, theme)
    elif active_label == "City Performance":
        city_performance(df, spine_df, cities, weeks, is_full_exp_group, theme)
    elif active_label == "Unit Economics":
        unit_economics(df, fixed_cost_filtered, is_full_exp_group, active_store_nights, theme)
    elif active_label == "Free Delivery Experiment":
        experiment_section(exp, theme)
    elif active_label == "Data Quality & Methodology":
        methodology(dq)


if __name__ == "__main__":
    main()
