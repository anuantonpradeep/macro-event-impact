"""Make the README charts from the dbt result tables in data/macro.duckdb.

Run dbt first (`dbt run`), then: .venv/bin/python scripts/make_charts.py
Charts are written to docs/charts/.
"""
from pathlib import Path
import duckdb
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "macro.duckdb"
OUT = ROOT / "docs" / "charts"
OUT.mkdir(parents=True, exist_ok=True)

SURFACE, TEXT, TEXT_2, GRID = "#ffffff", "#191919", "#666666", "#e6e6e6"

# One colour and marker per event type, so the type looks the same in every chart.
STYLE = {
    "NFP":       {"label": "NFP (jobs)",         "color": "#257de0", "marker": "o"},
    "US_CPI":    {"label": "CPI m/m",            "color": "#f47230", "marker": "s"},
    "FOMC_RATE": {"label": "Fed rate decision",  "color": "#00b894", "marker": "^"},
}

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "text.color": TEXT, "axes.labelcolor": TEXT_2, "xtick.color": TEXT_2, "ytick.color": TEXT_2,
    "axes.edgecolor": GRID, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "font.size": 10,
})

con = duckdb.connect(str(DB), read_only=True)


def titles(fig, title, subtitle):
    fig.text(0.06, 0.95, title, fontsize=15, fontweight="bold", ha="left", va="top")
    fig.text(0.06, 0.895, subtitle, fontsize=10, color=TEXT_2, ha="left", va="top")


def by_offset_chart(column, ylabel, title, subtitle, note, filename, reference_label, label_dx=1.5, extra=None):
    rows = con.execute(
        f"select event_type, bar_offset * 5 as minute, {column} "
        "from rpt_impact_by_event_type order by event_type, bar_offset"
    ).fetchall()
    fig, ax = plt.subplots(figsize=(9, 5.4))
    fig.subplots_adjust(top=0.79, bottom=0.24, left=0.08, right=0.97)
    for event_type, style in STYLE.items():
        pts = [(m, v) for t, m, v in rows if t == event_type]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        ax.plot(xs, ys, color=style["color"], marker=style["marker"], markersize=6.5, linewidth=1.8,
                markeredgecolor=SURFACE, markeredgewidth=1.2, label=style["label"], zorder=3)
        peak = max(range(len(ys)), key=lambda i: ys[i])
        ax.text(xs[peak] + label_dx, ys[peak], style["label"], color=TEXT, fontsize=9.5, va="center", ha="left")
    ax.axhline(1, color=TEXT_2, linewidth=1, zorder=2)
    ax.text(30.5, 0.93, reference_label, color=TEXT_2, fontsize=9, va="top", ha="right")
    if extra:
        extra(ax)
    ax.set_xticks(range(-10, 35, 5))
    ax.set_xticklabels([f"{m:+d}" if m else "0" for m in range(-10, 35, 5)])
    ax.set_xlabel("Start of the 5-minute bar, minutes from the release")
    ax.set_ylabel(ylabel)
    ax.set_ylim(bottom=0)
    ax.legend(loc="upper right", frameon=False)
    titles(fig, title, subtitle)
    fig.text(0.06, 0.04, note, fontsize=8.5, color=TEXT_2, ha="left", va="bottom", wrap=True)
    fig.savefig(OUT / filename, dpi=200)
    plt.close(fig)


by_offset_chart(
    "median_range_ratio",
    "Bar range, times a normal bar",
    "Gold's 5-minute range jumps 5 to 8 times at the release, then fades",
    "Median range of each bar as a multiple of a normal bar at the same time of day, 72 US releases, Jan 2023 to Apr 2025",
    "Normal = median bar on other days at the same New York clock time (flat bars and event windows excluded;\n"
    "Thursdays excluded at 08:30). Range = mid high minus mid low. NFP 27 events, CPI 27, Fed decision 18.",
    "range_ratio.png",
    "normal bar",
    label_dx=6,
    extra=lambda ax: ax.annotate("Fed press conference\nusually starts here", xy=(30, 4.79), xytext=(17, 6.3),
                                 fontsize=8.5, color=TEXT_2, ha="center",
                                 arrowprops=dict(arrowstyle="-", color=TEXT_2, linewidth=0.8)),
)

by_offset_chart(
    "median_spread_ratio",
    "Spread, times a normal spread",
    "The spread is widest at the instant of the release",
    "Median spread at the close of each bar as a multiple of the normal spread at the same time of day, 72 US releases.\nIt is back to normal in the next bar.",
    "The bar starting at -5 closes at the release itself, so its spread is the spread at the moment of release.\n"
    "Spread is read at each bar's close; a spike lasting only seconds inside a bar is not visible in 5-minute bars.",
    "spread_ratio.png",
    "normal spread",
    label_dx=3.2,
)

# Chart 3: does the surprise set the direction of gold's move?
fig, axes = plt.subplots(1, 2, figsize=(9.5, 5.2), sharey=True)
fig.subplots_adjust(top=0.72, bottom=0.2, left=0.08, right=0.97, wspace=0.08)
corr = dict(con.execute(
    "select event_type, direction_vs_release_move from rpt_surprise_correlation where event_type in ('NFP','US_CPI')"
).fetchall())
panels = [("NFP", "Surprise: actual minus forecast, thousand jobs"), ("US_CPI", "Surprise: actual minus forecast, percentage points")]
for ax, (event_type, xlabel) in zip(axes, panels):
    style = STYLE[event_type]
    pts = con.execute(
        "select surprise, release_move from fct_event_surprise where event_type = ?", [event_type]
    ).fetchall()
    ax.scatter([p[0] for p in pts], [p[1] for p in pts], s=55, color=style["color"], alpha=0.8,
               marker=style["marker"], edgecolors=SURFACE, linewidths=1.2, zorder=3)
    ax.axhline(0, color=TEXT_2, linewidth=1, zorder=2)
    ax.axvline(0, color=TEXT_2, linewidth=1, zorder=2)
    ax.set_xlabel(xlabel)
    if event_type == "US_CPI":
        ax.set_xticks([-0.2, -0.1, 0, 0.1, 0.2])
    ax.set_title(f"{style['label']}   rank correlation {corr[event_type]:.2f}", loc="left", fontsize=10.5,
                 color=TEXT, pad=8)
axes[0].set_ylabel("Gold move in the release bar, USD (up is positive)")
titles(fig, "Hot data pushes gold down, soft data pushes it up",
       "One dot per release, 27 NFP and 27 CPI, Jan 2023 to Apr 2025.\nCPI surprises come in steps of 0.1, so several CPI dots overlap.")
fig.text(0.06, 0.04, "Move = mid close minus mid open of the 5-minute release bar. The Fed decision is left out: "
         "17 of 18 had no surprise.\nAn association in a small sample, not proof of cause.",
         fontsize=8.5, color=TEXT_2, ha="left", va="bottom")
fig.savefig(OUT / "surprise_direction.png", dpi=200)
plt.close(fig)

# Chart 4: the spread at four points inside the release bar.
READINGS = [("open", "Start of the\nrelease bar"), ("at_low", "At the bar's\nlow"),
            ("at_high", "At the bar's\nhigh"), ("close", "End of the\nrelease bar")]
rows = con.execute(
    "select event_type, reading, spread_ratio from rpt_inbar_spread where bar_offset = 0"
).fetchall()
ratio = {(t, r): v for t, r, v in rows}
fig, ax = plt.subplots(figsize=(9, 5.4))
fig.subplots_adjust(top=0.74, bottom=0.26, left=0.08, right=0.97)
width = 0.26
for i, (event_type, style) in enumerate(STYLE.items()):
    xs = [k + (i - 1) * width for k in range(len(READINGS))]
    ys = [ratio[(event_type, reading)] for reading, _ in READINGS]
    ax.bar(xs, ys, width=width, color=style["color"], edgecolor=SURFACE, linewidth=1.5,
           label=style["label"], zorder=3)
ax.axhline(1, color=TEXT_2, linewidth=1, zorder=4, label="Normal spread")
ax.set_xticks(range(len(READINGS)))
ax.set_xticklabels([label for _, label in READINGS])
ax.set_ylabel("Spread, times a normal spread")
ax.set_ylim(bottom=0)
ax.grid(axis="x", visible=False)
ax.legend(loc="upper right", frameon=False)
titles(fig, "Spread starts the release bar 3 times wide, normal by its close",
       "Median spread at four points of the release bar, as a multiple of the normal spread, 72 releases.\n"
       "The bid high and ask high may not happen at the same instant, so the high and low readings are indications.")
fig.text(0.06, 0.04, "Open = ask open minus bid open, high = ask high minus bid high, low = ask low minus bid low, "
         "close = ask close minus bid close.\nNFP 27 events, CPI 27, Fed decision 18.",
         fontsize=8.5, color=TEXT_2, ha="left", va="bottom")
fig.savefig(OUT / "spread_inside_release_bar.png", dpi=200)
plt.close(fig)

print("wrote", *sorted(p.name for p in OUT.glob("*.png")))
