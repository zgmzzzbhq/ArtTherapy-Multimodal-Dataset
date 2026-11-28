import os
import json
import math
import hashlib
import pandas as pd
import numpy as np
import matplotlib
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

# =========================================================
# 0. Basic configuration
# =========================================================
matplotlib.rcParams["font.sans-serif"] = ["Microsoft YaHei", "Arial", "DejaVu Sans"]
matplotlib.rcParams["axes.unicode_minus"] = False

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(BASE_DIR, "dataset_draft", "metadata.csv")

OUT_DIR = os.path.join(BASE_DIR, "figures", "figure3")
INDIVIDUAL_DIR = os.path.join(OUT_DIR, "individual_participants")
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(INDIVIDUAL_DIR, exist_ok=True)

# =========================================================
# 1. Load data
# =========================================================
if not os.path.exists(DATA_PATH):
    raise FileNotFoundError(f"metadata.csv not found: {DATA_PATH}")

df = pd.read_csv(DATA_PATH, encoding="utf-8")
df = df.dropna(subset=["participant_id"]).copy()
df["participant_id"] = df["participant_id"].astype(int)
df = df.sort_values("participant_id").reset_index(drop=True)

# =========================================================
# 2. Required columns and normalization settings
# =========================================================
PRE_COLS = ["pre_GAD7_score", "pre_PHQ9_score", "pre_WHO5_score", "pre_PSS10_score"]
POST_COLS = ["aft_GAD7_score", "aft_PHQ9_score", "aft_WHO5_score", "aft_PSS10_score"]

LABELS = ["Anxiety", "Depression", "Well-being", "Stress"]

THEORETICAL_MAX = {
    "pre_GAD7_score": 21,
    "pre_PHQ9_score": 27,
    "pre_WHO5_score": 100,
    "pre_PSS10_score": 40,
    "aft_GAD7_score": 21,
    "aft_PHQ9_score": 27,
    "aft_WHO5_score": 100,
    "aft_PSS10_score": 40,
}

required_cols = ["participant_id"] + PRE_COLS + POST_COLS
missing_cols = [c for c in required_cols if c not in df.columns]
if missing_cols:
    raise ValueError(
        "The following required columns are missing from metadata.csv:\n"
        + "\n".join(missing_cols)
    )

# Normalize to theoretical range
for col in PRE_COLS + POST_COLS:
    df[col + "_norm"] = df[col].astype(float) / THEORETICAL_MAX[col]

PRE_NORM = [c + "_norm" for c in PRE_COLS]
POST_NORM = [c + "_norm" for c in POST_COLS]

# =========================================================
# 3. Plot settings
# =========================================================
PRE_COLOR = "#b22222"   # dark red
POST_COLOR = "#1f77b4"  # blue

ANGLE_COUNT = len(LABELS)
ANGLES = np.linspace(0, 2 * np.pi, ANGLE_COUNT, endpoint=False).tolist()
ANGLES += ANGLES[:1]

XTICK_FONTSIZE = 8
TITLE_FONTSIZE = 10
LEGEND_FONTSIZE = 10
FOOTNOTE_FONTSIZE = 10
RADIAL_TICK_FONTSIZE = 7

# =========================================================
# 4. Helper functions
# =========================================================
def close_values(values):
    """Repeat the first value at the end to close the radar polygon."""
    return values + values[:1]

def format_pid(pid):
    """Format participant ID as two digits."""
    return f"{int(pid):02d}"

def sha256_of_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(8192)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()

def draw_one_radar(ax, pre_vals, post_vals, title_text, show_legend=False):
    """Draw one participant radar chart."""
    ax.set_theta_offset(np.pi / 2 + np.pi / 4)  # rotate 45 degrees
    ax.set_theta_direction(-1)

    ax.set_xticks(ANGLES[:-1])
    ax.set_xticklabels(LABELS, fontsize=XTICK_FONTSIZE, color="dimgray")

    ax.set_ylim(0, 1.0)
    ax.set_yticks([0.25, 0.50, 0.75, 1.00])
    ax.set_yticklabels(["0.25", "0.50", "0.75", "1.00"], fontsize=RADIAL_TICK_FONTSIZE, color="gray")
    ax.grid(alpha=0.45)

    ax.plot(ANGLES, pre_vals, color=PRE_COLOR, linewidth=1.4, linestyle="-", label="Pre-intervention")
    ax.fill(ANGLES, pre_vals, color=PRE_COLOR, alpha=0.12)

    ax.plot(ANGLES, post_vals, color=POST_COLOR, linewidth=1.4, linestyle="--", label="Post-intervention")
    ax.fill(ANGLES, post_vals, color=POST_COLOR, alpha=0.10)

    ax.set_title(title_text, fontsize=TITLE_FONTSIZE, pad=10)

    if show_legend:
        ax.legend(loc="upper right", bbox_to_anchor=(1.35, 1.15), frameon=False, fontsize=LEGEND_FONTSIZE)

# =========================================================
# 5. Export plot data
# =========================================================
plot_rows = []
for _, row in df.iterrows():
    pid = int(row["participant_id"])
    for lab, pre_c, post_c in zip(LABELS, PRE_COLS, POST_COLS):
        plot_rows.append({
            "participant_id": pid,
            "dimension": lab,
            "pre_raw_score": row[pre_c],
            "post_raw_score": row[post_c],
            "pre_normalized_score": row[pre_c + "_norm"],
            "post_normalized_score": row[post_c + "_norm"],
            "theoretical_maximum": THEORETICAL_MAX[pre_c],
        })

plot_df = pd.DataFrame(plot_rows)
plot_df.to_csv(os.path.join(OUT_DIR, "figure3_plot_data.csv"), index=False, encoding="utf-8")

# =========================================================
# 6. Save individual participant figures
# =========================================================
for _, row in df.iterrows():
    pid = int(row["participant_id"])
    pid_str = format_pid(pid)

    pre_vals = close_values(row[PRE_NORM].astype(float).tolist())
    post_vals = close_values(row[POST_NORM].astype(float).tolist())

    fig, ax = plt.subplots(figsize=(4.4, 4.4), subplot_kw=dict(polar=True))
    draw_one_radar(
        ax=ax,
        pre_vals=pre_vals,
        post_vals=post_vals,
        title_text=f"Participant {pid_str}",
        show_legend=True
    )

    fig.text(
        0.5, 0.03,
        "Normalized score = observed score / theoretical maximum (0–1).\n"
        "Higher scores indicate more symptoms/stress on Anxiety, Depression and Stress,\n"
        "but greater well-being on Well-being.",
        ha="center", va="center", fontsize=8
    )

    plt.tight_layout(rect=[0, 0.10, 1, 1])

    png_path = os.path.join(INDIVIDUAL_DIR, f"participant_{pid_str}_radar.png")
    pdf_path = os.path.join(INDIVIDUAL_DIR, f"participant_{pid_str}_radar.pdf")
    svg_path = os.path.join(INDIVIDUAL_DIR, f"participant_{pid_str}_radar.svg")

    plt.savefig(png_path, dpi=600, bbox_inches="tight")
    plt.savefig(pdf_path, bbox_inches="tight")
    plt.savefig(svg_path, bbox_inches="tight")
    plt.close()

# =========================================================
# 7. Save combined overview figure
# =========================================================
n = len(df)
cols = 6
rows = math.ceil(n / cols)

fig, axes = plt.subplots(
    rows, cols,
    figsize=(18, 11),
    subplot_kw=dict(polar=True)
)
axes = np.array(axes).reshape(-1)

for idx, (_, row) in enumerate(df.iterrows()):
    pid = int(row["participant_id"])
    pid_str = format_pid(pid)

    pre_vals = close_values(row[PRE_NORM].astype(float).tolist())
    post_vals = close_values(row[POST_NORM].astype(float).tolist())

    draw_one_radar(
        ax=axes[idx],
        pre_vals=pre_vals,
        post_vals=post_vals,
        title_text=f"Participant {pid_str}",
        show_legend=False
    )

# remove unused axes
for j in range(n, len(axes)):
    fig.delaxes(axes[j])

legend_handles = [
    mpatches.Patch(color=PRE_COLOR, alpha=0.35, label="Pre-intervention"),
    mpatches.Patch(color=POST_COLOR, alpha=0.35, label="Post-intervention")
]

fig.legend(
    handles=legend_handles,
    loc="upper center",
    bbox_to_anchor=(0.5, 0.99),
    ncol=2,
    frameon=False,
    fontsize=LEGEND_FONTSIZE
)

fig.text(
    0.5, 0.035,
    "Normalized score = observed score / theoretical maximum (0–1).\n"
    "Higher scores indicate more symptoms/stress on Anxiety, Depression and Stress, "
    "but greater well-being on Well-being.",
    ha="center", va="center", fontsize=FOOTNOTE_FONTSIZE
)

plt.tight_layout(rect=[0.02, 0.07, 0.98, 0.95])

overview_png = os.path.join(OUT_DIR, "figure3_radar_overview.png")
overview_pdf = os.path.join(OUT_DIR, "figure3_radar_overview.pdf")
overview_svg = os.path.join(OUT_DIR, "figure3_radar_overview.svg")

plt.savefig(overview_png, dpi=600, bbox_inches="tight")
plt.savefig(overview_pdf, bbox_inches="tight")
plt.savefig(overview_svg, bbox_inches="tight")
plt.close()

# =========================================================
# 8. Save analysis manifest
# =========================================================
manifest = {
    "input_file": DATA_PATH,
    "input_sha256": sha256_of_file(DATA_PATH),
    "n_participants": int(len(df)),
    "dimensions": LABELS,
    "pre_columns": PRE_COLS,
    "post_columns": POST_COLS,
    "theoretical_maximum": THEORETICAL_MAX,
    "normalization_method": "observed score / theoretical maximum",
    "individual_figures_directory": INDIVIDUAL_DIR,
    "overview_figure_base": os.path.join(OUT_DIR, "figure3_radar_overview"),
    "output_formats": ["png", "pdf", "svg"]
}

with open(os.path.join(OUT_DIR, "analysis_manifest.json"), "w", encoding="utf-8") as f:
    json.dump(manifest, f, ensure_ascii=False, indent=2)

print(f"PASS: generated {len(df)} individual radar figures and 1 overview figure.")
print(f"Overview figure directory: {OUT_DIR}")
print(f"Individual figure directory: {INDIVIDUAL_DIR}")