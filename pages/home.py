import streamlit as st

from portal_auth import get_stats, require_login

require_login()

st.title("Welcome to Pricing Intelligence")
st.caption(
    f"Signed in as **{st.session_state.get('username', 'User')}**. "
    "Use the portal to explore product pricing and competitor analytics."
)

stats = get_stats()

metric_columns = st.columns(5)
metric_columns[0].metric("Registered Accounts", f"{stats['registered_users']:,}")
metric_columns[1].metric("Unique Visitors", f"{stats['unique_visitors']:,}")
metric_columns[2].metric("Portal Visits", f"{stats['portal_visits']:,}")
metric_columns[3].metric("Active Sessions", f"{stats['active_sessions']:,}")
metric_columns[4].metric("Visits in 7 Days", f"{stats['visits_last_7_days']:,}")

st.caption(
    "Visitor metrics are based on registered accounts. A portal visit is counted "
    "once after each successful login, not on every page refresh. Active sessions "
    "are sessions seen in the last 3 minutes. Daily and weekly counts use UTC."
)

st.divider()
st.subheader("Available dashboards")

left, right = st.columns(2)

with left:
    with st.container(border=True):
        st.markdown("### 📊 Streamlit Analytics")
        st.write(
            "Explore category pricing, competitor scorecards, discount trends, "
            "dataset quality and product-level observations."
        )
        st.info("Open **Streamlit Analytics** from the sidebar.")

with right:
    with st.container(border=True):
        st.markdown("### 📈 Power BI Dashboard")
        st.write(
            "Explore the executive overview, category and brand analysis, "
            "and pricing insights."
        )
        st.info("Open **Power BI Dashboard** from the sidebar.")

st.divider()
st.info(
    "This is an educational project using synthetic demonstration data. "
    "Units sold and revenue are simulated, not live market results."
)
