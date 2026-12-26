# Zippto Night Owl – Are Late-Night Orders Making or Losing Money?

An end-to-end Data Analytics project investigating late-night order unit economics and the free-delivery experiment.

## Live Dashboard

[Open the live Streamlit dashboard](https://zippto-night-owl-kuufg7ktntg6fsuk6bzst6.streamlit.app/)

> **Project Status:** Phase 1–4 complete. Raw files are preserved unchanged; cleaned and Phase 3 verified outputs are available in `data/processed/`; the Streamlit dashboard is implemented in `dashboard/app.py`.

## Project Overview

This project audits 340,249 raw order records for Zippto's 16-week Night Owl period, evaluates post-launch late-night profitability, and estimates the impact of a randomized free-delivery experiment. The analysis uses Python, DuckDB SQL, Pandas, SciPy, and a Streamlit dashboard.

**Key findings**

- Late-night operations generated a fully loaded contribution margin of **−₹631,513.43** (−₹21.52 per night order) in the 8 post-launch weeks.
- Night operation has positive variable contribution of **+₹48.71 per order** before fixed store costs; the loss is mainly under-absorbed night-store fixed cost.
- The free-delivery treatment increased night orders per assigned user and GMV, but significantly reduced net revenue and variable contribution per assigned user.
- Hyderabad and Gurugram are the weakest city economics and should be prioritized for store consolidation or density improvements.

See [the final report](reports/final_report.md), [CFO memo](reports/cfo_memo.md), [experiment report](reports/experiment_report.md), and [business analysis report](reports/business_analysis_report.md) for details.

---

## Project Structure

```text
Zippto-Night-Owl/
├── data/
│   ├── raw/                     # Original supplied dataset files (do not modify)
│   │   ├── orders.csv
│   │   ├── customers.csv
│   │   ├── stores.csv
│   │   ├── riders.csv
│   │   ├── experiment_assignment.csv
│   │   ├── cost_sheet.json
│   │   ├── cost_rider_by_hour.csv
│   │   ├── questions.md
│   │   └── README.md
│   └── processed/               # Cleaned, analysis-ready outputs
├── notebooks/
│   └── analysis.ipynb           # Exploratory & narrative analysis notebook
├── src/
│   ├── __init__.py
│   ├── data_audit.py            # Schema, missingness, duplicate & anomaly audits
│   ├── data_cleaning.py         # Modular cleaning pipelines
│   ├── validation.py            # Quality assertions & integrity checks
│   ├── analysis.py              # Business question metrics & aggregations
│   ├── unit_economics.py        # Order-level revenue, cost & margin modeling
│   └── experiment.py            # SRM, balance checks & statistical testing
├── sql/
│   ├── schema.sql               # DuckDB table schemas
│   ├── cleaning.sql             # SQL cleaning & transformation layer
│   ├── business_questions.sql   # Business question queries
│   └── experiment.sql           # Experiment evaluation queries
├── dashboard/
│   ├── app.py                   # Streamlit entry point
│   ├── components/              # Reusable UI components
│   └── assets/                  # Custom styles, fonts & visual assets
├── reports/
│   ├── data_quality_report.md
│   ├── design_system.md         # Premium Night-Tech Analytics guidelines
│   ├── experiment_report.md
│   ├── cfo_memo.md
│   └── final_report.md
├── tests/
│   └── test_analysis.py         # Automated validation & unit tests
├── requirements.txt
├── .gitignore
└── README.md
```

---

## Planned Technology Stack

- **Language:** Python
- **Data Processing:** Pandas, NumPy
- **Analytical Database:** DuckDB, SQL
- **Exploration:** Jupyter Notebook
- **Statistical Testing:** SciPy
- **Dashboard & Visualization:** Streamlit, Plotly
- **Testing:** pytest

---

## Setup

1. Create and activate a Python virtual environment:
   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   ```
2. Install dependencies:
   ```powershell
   .venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
3. Run the complete data pipeline:
   ```powershell
   .venv\Scripts\python.exe -m src.data_cleaning
   .venv\Scripts\python.exe -m src.analysis
   .venv\Scripts\python.exe -m src.experiment
   .venv\Scripts\python.exe -m src.validation
   ```
4. Run the dashboard:
   ```powershell
   .venv\Scripts\python.exe -m streamlit run dashboard/app.py
   ```
5. Run the test suite:
   ```powershell
   .venv\Scripts\python.exe -m pytest -q
   ```

## Dashboard Instructions

Use the city, week, date, order-window, and experiment filters in the sidebar. The dashboard includes executive KPIs, night-versus-day economics, city/store contribution views, hourly and weekly trends, experiment ITT results, and filtered empty-state handling. Preserve the link above for the deployed dashboard.

---

## Working Rules

- Keep raw dataset files in `data/raw/` completely untouched; write derived outputs to `data/processed/`.
- Use relative file paths so the project remains portable across VS Code and Codex environments.
- Follow the visual identity documented in [reports/design_system.md](reports/design_system.md) when building the dashboard.
- Licensing decisions are intentionally deferred; no license file is included yet.
