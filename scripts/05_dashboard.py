"""
Step 5 (BONUS): Streamlit Dashboard
=====================================
Run with:  streamlit run scripts/05_dashboard.py

Displays interactive visualisations of the patent database.
Requires:  pip install streamlit plotly pandas
"""

import sqlite3
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from pathlib import Path

DB_PATH = Path("patents.db")

# ── Page Config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Patent Intelligence Dashboard",
    page_icon="🔬",
    layout="wide",
)

# ── Database Helper ───────────────────────────────────────────────────────────

@st.cache_data(ttl=300)
def run_query(sql: str) -> pd.DataFrame:
    with sqlite3.connect(DB_PATH) as c:
        return pd.read_sql_query(sql, c)


# ── Load Data ─────────────────────────────────────────────────────────────────

total_df = run_query("SELECT COUNT(*) AS total FROM patents")
total = int(total_df["total"].iloc[0])

yearly = run_query("""
    SELECT year, COUNT(*) AS patents_granted
    FROM patents WHERE year BETWEEN 1976 AND 2025
    GROUP BY year ORDER BY year
""")

top_inv = run_query("""
    SELECT i.name, i.country, COUNT(DISTINCT r.patent_id) AS patents
    FROM inventors i JOIN relationships r ON i.inventor_id = r.inventor_id
    GROUP BY i.inventor_id ORDER BY patents DESC LIMIT 30
""")

top_co = run_query("""
    SELECT c.name, c.country, COUNT(DISTINCT r.patent_id) AS patents
    FROM companies c JOIN relationships r ON c.company_id = r.company_id
    GROUP BY c.company_id ORDER BY patents DESC LIMIT 30
""")

top_ctry = run_query("""
    SELECT i.country, COUNT(DISTINCT r.patent_id) AS patents
    FROM inventors i JOIN relationships r ON i.inventor_id = r.inventor_id
    WHERE i.country IS NOT NULL
    GROUP BY i.country ORDER BY patents DESC LIMIT 20
""")

recent_patents = run_query("""
    SELECT p.patent_id, p.title, p.year, i.name AS inventor, c.name AS company
    FROM patents p
    LEFT JOIN relationships r  ON p.patent_id   = r.patent_id
    LEFT JOIN inventors i      ON r.inventor_id = i.inventor_id
    LEFT JOIN companies c      ON r.company_id  = c.company_id
    ORDER BY p.year DESC LIMIT 200
""")

# ── Layout ────────────────────────────────────────────────────────────────────

st.title("🔬 Global Patent Intelligence Dashboard")
st.caption("Data sourced from USPTO PatentsView Granted Patent Disambiguated Dataset")

# KPI row
col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Patents", f"{total:,}")
col2.metric("Unique Inventors", f"{run_query('SELECT COUNT(*) AS n FROM inventors').iloc[0,0]:,}")
col3.metric("Unique Companies", f"{run_query('SELECT COUNT(*) AS n FROM companies').iloc[0,0]:,}")
col4.metric("Years Covered", "1976 – 2025")

st.divider()

# Row 1: Yearly trend (full width)
st.subheader("📈 Patents Granted Per Year")
fig_trend = px.area(
    yearly, x="year", y="patents_granted",
    labels={"year": "Year", "patents_granted": "Patents Granted"},
    color_discrete_sequence=["#5c7cfa"],
    template="plotly_dark",
)
fig_trend.update_traces(fill="tozeroy", line_width=2)
st.plotly_chart(fig_trend, use_container_width=True)

# Row 2: Inventors | Companies
col_a, col_b = st.columns(2)

with col_a:
    st.subheader("🏆 Top 20 Inventors")
    n_inv = st.slider("Show top N inventors", 5, 30, 15, key="inv_n")
    fig_inv = px.bar(
        top_inv.head(n_inv).sort_values("patents"),
        x="patents", y="name", orientation="h",
        color="patents", color_continuous_scale="Blues",
        template="plotly_dark",
        labels={"name": "Inventor", "patents": "Patents"},
    )
    fig_inv.update_layout(showlegend=False, coloraxis_showscale=False)
    st.plotly_chart(fig_inv, use_container_width=True)

with col_b:
    st.subheader("🏢 Top 20 Companies")
    n_co = st.slider("Show top N companies", 5, 30, 15, key="co_n")
    fig_co = px.bar(
        top_co.head(n_co).sort_values("patents"),
        x="patents", y="name", orientation="h",
        color="patents", color_continuous_scale="Purples",
        template="plotly_dark",
        labels={"name": "Company", "patents": "Patents"},
    )
    fig_co.update_layout(showlegend=False, coloraxis_showscale=False)
    st.plotly_chart(fig_co, use_container_width=True)

# Row 3: Countries
st.subheader("🌍 Patents by Country")
col_c, col_d = st.columns([1.5, 1])

with col_c:
    fig_map = px.choropleth(
        top_ctry, locations="country",
        locationmode="ISO-3", color="patents",
        color_continuous_scale="Viridis",
        template="plotly_dark",
        labels={"patents": "Patent Count"},
    )
    fig_map.update_layout(geo=dict(showframe=False))
    st.plotly_chart(fig_map, use_container_width=True)

with col_d:
    fig_pie = px.pie(
        top_ctry.head(10), values="patents", names="country",
        template="plotly_dark",
        color_discrete_sequence=px.colors.qualitative.Plotly,
    )
    st.plotly_chart(fig_pie, use_container_width=True)

# Row 4: Recent patents table
st.subheader("📋 Recent Patents (sample)")
st.dataframe(recent_patents, use_container_width=True, height=320)

st.caption("💡 Powered by USPTO PatentsView | Built with Streamlit + Plotly")
