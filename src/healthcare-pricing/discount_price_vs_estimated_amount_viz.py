import polars as pl
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

# === Load data ===
parquet_path = "/Users/AnoushkaGehani/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/FINAL STD Price Transparency File.parquet"
df = pl.scan_parquet(parquet_path).select([
    "hospital name 2.0", "cpt_code", "Payer Name", "Plan Name",
    "Standard Charge|Min_clean", "Standard Charge|Discounted Cash_clean",
    "Final Rate_estimated", "Description"
])

# === Define filters ===
payers = ['UnitedHealthCare (UHC)', 'Aetna', 'Blue Cross Blue Shield (BCBS)', 'Cigna', 'Humana']
top_hospitals = [
    'Advocate South Suburban Hospital', 'Rush University Medical Center',
    'Northwestern Medicine McHenry Hospital', 'Northwestern Medicine Central DuPage Hospital',
    'Rush Copley Memorial Hospital', 'Rush Oak Park Hospital',
    'Northwestern Medicine Delnor Hospital', 'Northwestern Memorial Hospital',
    'University Of Chicago Hospitals', 'Advocate Christ Medical Center',
    'Advocate Illinois Masonic Medical Center', 'Advocate Trinity Hospital',
    'Ingalls Memorial Hospital', 'Palos Community Hospital'
]
invalid_vals = {0, -1, -2, -3, -4, -5, 99999, 999999, 9999999, 99999999, 999999999}
target_codes = ["73630", "74177", "76805", "77067", "78306", "71045"]

# === Compute median discounted and estimated rates ===
discounted = df.filter(
    pl.col("Payer Name").is_in(payers) &
    pl.col("hospital name 2.0").is_in(top_hospitals) &
    ~pl.col("Standard Charge|Discounted Cash_clean").is_in(invalid_vals) &
    pl.col("cpt_code").is_in(target_codes)
).group_by(["hospital name 2.0", "cpt_code"]).agg(
    pl.col("Standard Charge|Discounted Cash_clean").median().alias("median_discounted")
)

estimated = df.filter(
    pl.col("Payer Name").is_in(payers) &
    pl.col("hospital name 2.0").is_in(top_hospitals) &
    ~pl.col("Final Rate_estimated").is_in(invalid_vals) &
    pl.col("cpt_code").is_in(target_codes)
).group_by(["hospital name 2.0", "cpt_code"]).agg(
    pl.col("Final Rate_estimated").median().alias("median_estimated")
)

# === Join and collect ===
merged = discounted.join(estimated, on=["hospital name 2.0", "cpt_code"], how="inner").collect().to_pandas()

# === Add CPT descriptions ===
desc_map = (
    df.filter(
        pl.col("Description").is_not_null() &
        pl.col("cpt_code").is_in(target_codes)
    )
    .group_by("cpt_code")
    .agg(pl.col("Description").mode().alias("desc"))
    .collect()
    .to_pandas()
    .set_index("cpt_code")["desc"]
    .to_dict()
)

merged["procedure_desc"] = merged["cpt_code"].map(lambda x: f"{x}: {desc_map.get(x, 'Unknown')}")

# === CPT facet order for consistency ===
cpt_order = sorted(merged["cpt_code"].unique().tolist())

# === Plot discounted cash prices ===
fig = px.scatter(
    merged,
    x="median_discounted",
    y="hospital name 2.0",
    facet_row="cpt_code",
    category_orders={"cpt_code": cpt_order},
    color="hospital name 2.0",
    orientation="h",
    hover_name="hospital name 2.0",
    title="Discounted Cash Prices vs. Median Estimated Rates (across Payers)",
    labels={
        "median_discounted": "Discounted Cash Price ($)",
        "hospital name 2.0": "Hospital"
    },
    height=125 * len(cpt_order),
    width=1200
)

# === Overlay estimated medians (black diamonds) ===
color_map = {trace.name: trace.marker.color for trace in fig.data}

for _, row in merged.iterrows():
    facet_row = cpt_order.index(row["cpt_code"]) + 1
    fig.add_trace(
        go.Scatter(
            x=[row["median_estimated"]],
            y=[row["hospital name 2.0"]],
            mode="markers",
            marker=dict(
                symbol="diamond",
                size=9,
                color=color_map.get(row["hospital name 2.0"], "black")
            ),
            name="Estimated Median",
            legendgroup="estimated",
            showlegend=False
        ),
        row=facet_row,
        col=1
    )

# === Layout cleanup ===
seen = set()
for ann in fig.layout.annotations:
    if ann.text in seen:
        ann.text = ""
    else:
        seen.add(ann.text)

fig.update_yaxes(title=None, showticklabels=False)
fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1], font=dict(size=11), textangle=0))
fig.update_traces(marker=dict(size=9))
fig.update_layout(
    font=dict(size=14),
    showlegend=True,
    title_x=0.5,
    margin=dict(l=20, r=50, t=80, b=40)
)

fig.show()








import plotly.express as px

# === CPT facet order for consistency ===
cpt_order = sorted(merged["cpt_code"].unique().tolist())

# === Plot only discounted cash prices ===
fig = px.scatter(
    merged,
    x="median_discounted",
    y="hospital name 2.0",
    facet_row="cpt_code",
    category_orders={"cpt_code": cpt_order},
    color="hospital name 2.0",
    orientation="h",
    hover_name="hospital name 2.0",
    title="Median Discounted Cash Prices Across Hospitals (Selected CPT Codes)",
    labels={
        "median_discounted": "Discounted Cash Price ($)",
        "hospital name 2.0": "Hospital"
    },
    height=125 * len(cpt_order),
    width=1200
)

# === Clean facet labels and layout ===
seen = set()
for ann in fig.layout.annotations:
    if ann.text in seen:
        ann.text = ""
    else:
        seen.add(ann.text)

fig.update_yaxes(title=None, showticklabels=False)
fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1], font=dict(size=11), textangle=0))
fig.update_traces(marker=dict(size=9))
fig.update_layout(
    font=dict(size=14),
    showlegend=True,
    title_x=0.5,
    margin=dict(l=20, r=50, t=80, b=40)
)

fig.show()