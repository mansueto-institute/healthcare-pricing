import polars as pl
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd

import os
from dotenv import load_dotenv

load_dotenv()
df = os.getenv("MASTER_FILE")

# === Step 1: Define paths and filters ===
parquet_path = os.getenv("MASTER_FILE")

payers = ['UnitedHealthCare (UHC)', 'Aetna', 'Blue Cross Blue Shield (BCBS)', 'Cigna', 'Humana']

hos_to_keep = [
    'Advocate South Suburban Hospital', 'Rush University Medical Center',
    'Northwestern Medicine McHenry Hospital', 'Northwestern Medicine Central DuPage Hospital',
    'Rush Copley Memorial Hospital', 'Rush Oak Park Hospital',
    'Northwestern Medicine Delnor Hospital', 'Northwestern Memorial Hospital',
    'University Of Chicago Hospitals', 'Advocate Christ Medical Center',
    'Advocate Illinois Masonic Medical Center', 'Advocate Trinity Hospital',
    'Ingalls Memorial Hospital', 'Palos Community Hospital'
]

cpt_codes = {
    "Radiologic examination, foot": "73630",
    "CT Scan, abdomen and pelvis": "74177",
    "Ultrasound (Pregnancy)": "76805",
    "Screening mammography": "77067",
    "Bone and/or joint imaging": "78306",
    "Radiologic examination, chest": "71045"
}
target_cpt = list(cpt_codes.values())

invalid_vals = {0, -1, -2, -3, -4, -5, 99999, 999999, 9999999, 99999999, 999999999}

# === Step 2: Load data ===
df = pl.scan_parquet(parquet_path)

# === Step 3: Filter and compute discounted medians ===
discounted = df.filter(
    (pl.col("Payer Name").is_in(payers)) &
    (pl.col("hospital name 2.0").is_in(hos_to_keep)) &
    (pl.col("cpt_code").is_in(target_cpt)) &
    (~pl.col("Standard Charge|Discounted Cash_clean").is_in(invalid_vals))
).group_by(["hospital name 2.0", "cpt_code", "Payer Name"]).agg(
    pl.col("Standard Charge|Discounted Cash_clean").median().alias("median_discounted")
)

# === Step 4: Filter and compute estimated medians ===
estimated = df.filter(
    (pl.col("Payer Name").is_in(payers)) &
    (pl.col("hospital name 2.0").is_in(hos_to_keep)) &
    (pl.col("cpt_code").is_in(target_cpt)) &
    (~pl.col("Final Rate_estimated").is_in(invalid_vals))
).group_by(["hospital name 2.0", "cpt_code", "Payer Name"]).agg(
    pl.col("Final Rate_estimated").median().alias("median_estimated")
)

# === Step 5: Join discounted and estimated ===
merged_polars = discounted.join(
    estimated,
    on=["hospital name 2.0", "cpt_code", "Payer Name"],
    how="inner"
)

# === Step 6: Create CPT description map ===
desc_map = (
    df.filter(
        pl.col("Description").is_not_null() &
        pl.col("cpt_code").is_in(target_cpt)
    )
    .group_by("cpt_code")
    .agg(pl.col("Description").first().alias("desc"))
    .collect()
    .to_pandas()
    .set_index("cpt_code")["desc"]
    .to_dict()
)

# === Step 7: Final merged_df for plotting ===
merged_df = merged_polars.collect().to_pandas()
merged_df["procedure_desc"] = merged_df["cpt_code"].map(lambda x: f"{x}: {desc_map.get(x, 'Unknown')}")


"""
#VISUALIZATION: Discounted Prices
# This function creates a Plotly figure that visualizes discounted cash prices 
# across hospitals, faceted by CPT code. It uses circles for discounted prices. 
# The figure is designed to be interactive and visually appealing, with custom colors for each hospital and
# appropriate labels for clarity. The function returns a Plotly figure object that can be displayed or saved.
# It also includes a function to save the Plotly chart as an HTML file for easy sharing
"""
def plot_discounted_prices_plotly(
    merged_df: pd.DataFrame,
    hospital_col: str = "hospital name 2.0",
    cpt_col: str = "cpt_code",
    price_col: str = "median_discounted",
    desc_col: str = "procedure_desc"
) -> go.Figure:
    """
    Plot only discounted cash prices across hospitals, faceted by CPT code.

    Args:
        merged_df (pd.DataFrame): Data with discounted medians and CPTs.
        hospital_col (str): Column with hospital names.
        cpt_col (str): Column with CPT codes.
        price_col (str): Column with discounted cash prices.
        desc_col (str): Column with CPT code descriptions.

    Returns:
        plotly.graph_objects.Figure
    """
    # Sort CPTs for consistent facet order
    cpt_order = sorted(merged_df[cpt_col].unique().tolist())

    # Build figure
    fig = px.scatter(
        merged_df,
        x=price_col,
        y=hospital_col,
        facet_row=cpt_col,
        category_orders={cpt_col: cpt_order},
        color=hospital_col,
        orientation="h",
        hover_name=hospital_col,
        title="Discounted Cash Prices across Hospitals",
        labels={
            price_col: "Discounted Cash Price ($)",
            hospital_col: "Hospital",
            cpt_col: "CPT Code"
        },
        height=125 * len(cpt_order),
        width=1500
    )

    # Clean up repeated facet labels
    seen = set()
    for ann in fig.layout.annotations:
        if ann.text in seen:
            ann.text = ""
        else:
            seen.add(ann.text)

    # Style tweaks
    fig.update_yaxes(title=None, showticklabels=False)
    fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1], font=dict(size=11), textangle=0))
    fig.update_traces(marker=dict(size=9))
    fig.update_layout(
        font=dict(size=14),
        showlegend=True,
        title_x=0.5,
        margin=dict(l=20, r=50, t=80, b=40)
    )

    return fig

discounted_df = discounted.collect().to_pandas()
discounted_df["procedure_desc"] = discounted_df["cpt_code"].map(lambda x: f"{x}: {desc_map.get(x, 'Unknown')}")
fig = plot_discounted_prices_plotly(discounted_df)
#fig.show()


def save_plotly_chart(fig, folder_name: str, chart_name: str) -> None:
    import os

    # Create output directory if needed
    dir_path = os.path.join(os.getcwd(), folder_name)
    os.makedirs(dir_path, exist_ok=True)

    # Ensure the file ends with .html
    if not chart_name.endswith(".html"):
        chart_name += ".html"

    file_path = os.path.join(dir_path, chart_name)
    print(f"Saving HTML chart to: {file_path}")

    # Save as interactive HTML
    #fig.write_html(file_path, include_plotlyjs='cdn')


#save_plotly_chart(
    fig=fig,
    folder_name="/Users/AnoushkaGehani/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/discounted prices visualizations",
    chart_name="discounted_prices_top10hospitals_common_procedures.html"


# === Save final discounted_df to CSV ===
csv_output_path = os.path.join(
    "/Users/AnoushkaGehani/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/deliverables",
    "discounted_prices_top10hospitals_common_procedures.csv"
)

discounted_df.to_csv(csv_output_path, index=False)
print(f"Saved CSV to: {csv_output_path}")




"""
#VISUALIZATION: Discounted vs Estimated Prices Plotly
# This function creates a Plotly figure that visualizes discounted cash prices vs. median estimated rates
# across hospitals, faceted by CPT code. It uses circles for discounted prices and diamonds for estimated prices.
# The figure is designed to be interactive and visually appealing, with custom colors for each hospital and
# appropriate labels for clarity. The function returns a Plotly figure object that can be displayed or saved.
# It is intended to be used after merging the discounted and estimated prices dataframes, and it
# requires the merged dataframe to contain columns for hospital names, CPT codes, discounted prices,
# estimated prices, and procedure descriptions.
# It also includes a function to save the Plotly chart as an HTML file for easy sharing
"""
def plot_discounted_vs_estimated_prices_plotly(
    merged_df: pd.DataFrame,
    hospital_col: str = "hospital name 2.0",
    cpt_col: str = "cpt_code",
    disc_col: str = "median_discounted",
    est_col: str = "median_estimated",
    desc_col: str = "procedure_desc"
) -> go.Figure:
    import plotly.express as px
    import plotly.graph_objects as go

    # Sort CPTs
    cpt_order = sorted(merged_df[cpt_col].unique().tolist())

    # Define a color map for hospitals
    hospitals = merged_df[hospital_col].unique().tolist()
    color_map = px.colors.qualitative.Set3  # Or Set1, Pastel, etc.
    hospital_colors = {h: color_map[i % len(color_map)] for i, h in enumerate(hospitals)}

    # Plot discounted cash prices as circles
    fig = px.scatter(
        merged_df,
        x=disc_col,
        y=hospital_col,
        facet_row=cpt_col,
        category_orders={cpt_col: cpt_order},
        color=hospital_col,
        color_discrete_map=hospital_colors,
        orientation="h",
        hover_name=hospital_col,
        title="Discounted Cash Prices vs. Median Estimated Rates (across Payers)",
        labels={
            disc_col: "Discounted Cash Price ($)",
            hospital_col: "Hospital",
            cpt_col: "CPT Code"
        },
        height=125 * len(cpt_order),
        width=1500
    )

    # Overlay estimated prices as diamonds
    for _, row in merged_df.iterrows():
        facet_row_num = cpt_order.index(row[cpt_col]) + 1
        fig.add_trace(
            go.Scatter(
                x=[row[est_col]],
                y=[row[hospital_col]],
                mode="markers",
                marker=dict(
                    symbol="diamond",
                    size=10,
                    color=hospital_colors[row[hospital_col]],
                    line=dict(color="black", width=0.5)
                ),
                name=row[hospital_col],
                hovertemplate=f"Hospital={row[hospital_col]}<br>{cpt_col}={row[cpt_col]}<br>Estimated=${row[est_col]:,.0f}",
                legendgroup=row[hospital_col],
                showlegend=False
            ),
            row=facet_row_num,
            col=1
        )

    # Cleanup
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

    return fig
fig_combo = plot_discounted_vs_estimated_prices_plotly(merged_df)
fig_combo.show()
# Save the combined figure as an HTML file
save_plotly_chart(
    fig=fig_combo,
    folder_name="/Users/AnoushkaGehani/Library/CloudStorage/Box-Box/Summer Data Journalism 2025/A. Healthcare/deliverables/discounted prices visualizations",
    chart_name="discounted_vs_estimated_prices_top10hospitals_common_procedures.html"
)