import os
from urllib.parse import quote_plus

import pandas as pd
import plotly.express as px
import streamlit as st
from sqlalchemy import create_engine, text

st.set_page_config(
    page_title="Restaurant Chain Analytics",
    page_icon="🍽️",
    layout="wide",
)

st.markdown("""
<style>
[data-testid="stMetric"] {
    background: linear-gradient(135deg, #D4AF37, #B8860B);
    padding: 20px;
    border-radius: 12px;
    color: white;
}
[data-testid="stMetricLabel"],
[data-testid="stMetricValue"] {
    color: #FFFFFF !important;
}
</style>
""", unsafe_allow_html=True)

st.title("Restaurant Chain Analytics Dashboard")
st.caption("Sales views from the restaurant_dwh MySQL warehouse")


def setting(name, default=None):
    """Read a setting from environment variables or Streamlit secrets."""
    value = os.getenv(name)
    if value:
        return value
    try:
        return st.secrets.get(name, default)
    except Exception:
        return default


DB_USER = setting("MYSQL_USER", "root")
DB_PASSWORD = setting("MYSQL_PASSWORD")
DB_HOST = setting("MYSQL_HOST", "127.0.0.1")
DB_PORT = setting("MYSQL_PORT", "3306")
DB_NAME = setting("MYSQL_DATABASE", "restaurant_dwh")

if not DB_PASSWORD:
    st.error("Set the MYSQL_PASSWORD environment variable, then start the dashboard again.")
    st.stop()


@st.cache_resource
def get_engine():
    password = quote_plus(DB_PASSWORD)
    connection_string = (
        f"mysql+pymysql://{DB_USER}:{password}"
        f"@{DB_HOST}:{DB_PORT}/{DB_NAME}"
    )
    return create_engine(connection_string, pool_pre_ping=True)


engine = get_engine()


@st.cache_data(ttl=60)
def load_view(view_name):
    # The names come from the fixed list below, not from user input.
    return pd.read_sql(text(f"SELECT * FROM `{view_name}`"), engine)


view_names = [
    "vw_sales_overview",
    "vw_monthly_sales",
    "vw_branch_sales",
    "vw_product_sales",
    "vw_category_sales",
    "vw_day_period_sales",
    "vw_daily_sales",
    "vw_customer_sales",
    "vw_customer_type_sales",
    "vw_sales_heatmap",
]

try:
    data = {name: load_view(name) for name in view_names}
except Exception:
    st.error("Could not load the data marts. Check the MySQL settings and run the views SQL file.")
    st.stop()

overview = data["vw_sales_overview"]
if overview.empty:
    st.warning("No sales data is available yet.")
    st.stop()

kpi = overview.iloc[0]


def metric_value(column):
    value = kpi.get(column, 0)
    return 0 if pd.isna(value) else value


st.subheader("Business Overview")
first_row = st.columns(4)
first_row[0].metric("Net Sales", f"{metric_value('net_sales'):,.2f}")
first_row[1].metric("Gross Sales", f"{metric_value('gross_sales'):,.2f}")
first_row[2].metric("Total Orders", f"{metric_value('total_orders'):,.0f}")
first_row[3].metric("Items Sold", f"{metric_value('total_items_sold'):,.0f}")

second_row = st.columns(4)
second_row[0].metric("Total Discounts", f"{metric_value('total_discounts'):,.2f}")
second_row[1].metric("Average Order Value", f"{metric_value('average_order_value'):,.2f}")
second_row[2].metric("Average Net Sales per Item", f"{metric_value('average_net_sales_per_item'):,.2f}")
second_row[3].metric("Discount Rate", f"{metric_value('discount_rate'):.2f}%")

st.divider()
st.header("Sales Trends")
monthly = data["vw_monthly_sales"]
daily = data["vw_daily_sales"]
left, right = st.columns(2)

with left:
    st.subheader("Monthly Net Sales")
    if not monthly.empty:
        month_order = ["January", "February", "March", "April", "May", "June",
                       "July", "August", "September", "October", "November", "December"]
        fig = px.line(
            monthly,
            x="month_name",
            y="net_sales",
            color="calendar_year",
            markers=True,
            category_orders={"month_name": month_order},
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No monthly sales data.")

with right:
    st.subheader("Daily Net Sales")
    if not daily.empty:
        fig = px.bar(daily, x="full_date", y="net_sales")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No daily sales data.")

st.header("Branch Performance")
branches = data["vw_branch_sales"]
if not branches.empty:
    fig = px.bar(branches.sort_values("net_sales", ascending=False), x="branch_name", y="net_sales", color="net_sales")
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(branches, use_container_width=True)
else:
    st.info("No branch sales data.")

st.header("Menu Performance")
products = data["vw_product_sales"]
categories = data["vw_category_sales"]
left, right = st.columns(2)

with left:
    st.subheader("Top 10 Items by Quantity")
    if not products.empty:
        top_products = products.nlargest(10, "total_quantity_sold").sort_values("total_quantity_sold")
        fig = px.bar(top_products, x="total_quantity_sold", y="item_name", orientation="h")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No product data.")

with right:
    st.subheader("Net Sales by Category")
    if not categories.empty:
        fig = px.pie(categories, names="category", values="net_sales", hole=0.4)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No category data.")

st.header("Customer Analysis")
customers = data["vw_customer_sales"]
customer_types = data["vw_customer_type_sales"]
left, right = st.columns(2)

with left:
    st.subheader("Top 10 Customers by Spending")
    if not customers.empty:
        top_customers = customers.nlargest(10, "total_spending")
        fig = px.bar(top_customers, x="customer_name", y="total_spending")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No registered customer sales data.")

with right:
    st.subheader("Guest and Registered Orders")
    if not customer_types.empty:
        fig = px.pie(customer_types, names="customer_type", values="total_orders", hole=0.4)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No customer type data.")

st.header("Sales by Time")
periods = data["vw_day_period_sales"]
if not periods.empty:
    fig = px.bar(periods, x="day_period", y="net_sales", color="day_period")
    st.plotly_chart(fig, use_container_width=True)

heatmap = data["vw_sales_heatmap"]
if not heatmap.empty:
    st.subheader("Sales by Day and Hour")
    day_order = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
    heatmap["day_name"] = pd.Categorical(heatmap["day_name"], categories=day_order, ordered=True)
    pivot = heatmap.pivot_table(index="day_name", columns="hour", values="net_sales", aggfunc="sum", fill_value=0)
    fig = px.imshow(pivot, labels={"x": "Hour", "y": "Day", "color": "Net Sales"}, aspect="auto")
    st.plotly_chart(fig, use_container_width=True)

with st.expander("View Data Mart Results"):
    selected_view = st.selectbox("Select a view", view_names)
    st.dataframe(data[selected_view], use_container_width=True)

if st.sidebar.button("Refresh Dashboard"):
    st.cache_data.clear()
    st.rerun()

st.sidebar.success("Connected to restaurant_dwh")
