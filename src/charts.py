"""Static report charts (PNG). Colours follow a validated categorical order; text stays in text inks."""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from pipeline import ROOT, connect  # noqa: E402

OUT = ROOT / "outputs"
FIG = ROOT / "report" / "figures"
BLUE, ORANGE, AQUA, YELLOW, RED, GRAY = "#257de0", "#f47230", "#00b894", "#f2a600", "#ec4647", "#9c9c9c"
TXT, TXT2, GRID = "#191919", "#666666", "#e6e6e6"
CITY_COL = {"Bengaluru": BLUE, "Mumbai": ORANGE, "Gurugram": AQUA, "Hyderabad": YELLOW}

plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": TXT2, "xtick.color": TXT2, "ytick.color": TXT2,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.spines.top": False,
    "axes.spines.right": False, "axes.titlecolor": TXT, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.titlelocation": "left", "figure.dpi": 160, "axes.axisbelow": True, "savefig.bbox": "tight", "legend.frameon": False,
})


def save(fig, name):
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / name, facecolor="white")
    plt.close(fig)


def waterfall():
    b = pd.read_csv(OUT / "ue_by_band.csv").set_index("hour_band")
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6), sharey=True)
    for ax, band, title in [(axes[0], "Night 00-04", "Night order"), (axes[1], "Evening 17-22", "Day order (evening)")]:
        r = b.loc[band]
        steps = [("Net revenue", r.net_revenue_per_order), ("Rider", -r.rider_per_order),
                 ("Packaging", -r.packaging_per_order), ("Night store", -r.store_cost_per_order)]
        steps = [s for s in steps if abs(s[1]) > 0.01]
        run = 0
        for i, (lab, v) in enumerate(steps):
            col = BLUE if v > 0 else RED
            lo, hi = (run, run + v) if v > 0 else (run + v, run)
            ax.bar(i, hi - lo, bottom=lo, color=col, width=0.6)
            ax.text(i, (hi + 3) if v > 0 else (lo - 9), f"{v:+.1f}", ha="center", color=TXT, fontsize=9)
            run += v
        n = len(steps)
        ax.bar(n, run, color=BLUE if run > 0 else RED, width=0.6)
        lab = f"-₹{abs(run):.1f}" if run < 0 else f"₹{run:.1f}"
        ax.text(n, (run + 3) if run > 0 else (run - 12), lab, ha="center", color=TXT, fontsize=10, fontweight="bold")
        ax.set_ylim(-45, 160)
        ax.axhline(0, color=TXT2, lw=0.8)
        ax.set_xticks(range(len(steps) + 1), [s[0] for s in steps] + ["Margin"], fontsize=8.5)
        ax.set_title(title)
    axes[0].set_ylabel("₹ per order")
    fig.suptitle("Night orders cover rider and packaging; the store cost sinks them", x=0.01, ha="left",
                 color=TXT, fontsize=12, fontweight="bold", y=1.04)
    save(fig, "01_unit_economics_waterfall.png")


def city_margin():
    c = pd.read_csv(OUT / "ue_by_city_band.csv")
    piv = c.pivot(index="city", columns="band", values="cm_per_order").loc[["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]]
    fig, ax = plt.subplots(figsize=(8, 3.4))
    x = range(len(piv))
    ax.bar([i - 0.18 for i in x], piv["Day"], width=0.34, color=ORANGE, label="Day")
    ax.bar([i + 0.18 for i in x], piv["Night"], width=0.34, color=BLUE, label="Night")
    for i, (d, n) in enumerate(zip(piv["Day"], piv["Night"])):
        ax.text(i - 0.18, d + 2, f"₹{d:.0f}", ha="center", fontsize=8.5, color=TXT)
        ax.text(i + 0.18, n - 9 if n < 0 else n + 2, f"-₹{abs(n):.1f}" if n < 0 else f"₹{n:.1f}", ha="center", fontsize=8.5, color=TXT)
    ax.axhline(0, color=TXT2, lw=0.8)
    ax.set_xticks(list(x), piv.index)
    ax.set_ylabel("Contribution margin, ₹ per order")
    ax.legend(loc="lower left", ncol=2)
    ax.set_title("Day economics are the same everywhere; night losses depend on the city")
    save(fig, "02_margin_by_city.png")


def density():
    d = pd.read_csv(OUT / "density_by_city.csv").set_index("city").loc[["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]]
    fig, ax = plt.subplots(figsize=(8, 3.2))
    y = range(len(d))
    ax.barh(list(y), d.orders_per_store_night, color=[CITY_COL[c] for c in d.index], height=0.5)
    be25 = d.breakeven_orders_fee25.mean()
    befree = d.breakeven_orders_free.mean()
    ax.axvline(be25, color=TXT, lw=1.2, ls="--")
    ax.axvline(befree, color=TXT2, lw=1.2, ls=":")
    ax.text(be25 + 0.6, -0.45, f"break-even, ₹25 fee ≈ {be25:.0f}", fontsize=8.5, color=TXT)
    ax.text(befree + 0.6, 1.0, f"break-even,\nfree delivery ≈ {befree:.0f}", fontsize=8.5, color=TXT2)
    for i, v in enumerate(d.orders_per_store_night):
        ax.text(v - 1, i, f"{v:.1f}", va="center", ha="right", color="white", fontsize=9, fontweight="bold")
    ax.set_yticks(list(y), d.index)
    ax.invert_yaxis()
    ax.set_xlabel("Night orders per store per night (since launch)")
    ax.set_xlim(0, 70)
    ax.set_title("Gurugram and Hyderabad run at about half the break-even density")
    save(fig, "03_density_vs_breakeven.png")


def novelty():
    w = pd.read_csv(OUT / "experiment_weekly_lift.csv")
    s = json.loads((OUT / "experiment_summary.json").read_text())["novelty"]
    fig, ax = plt.subplots(figsize=(8, 3.4))
    ax.fill_between(w.post_week, w.ci_low, w.ci_high, color=BLUE, alpha=0.15, lw=0)
    ax.plot(w.post_week, w.lift_per_100, color=BLUE, lw=2, marker="o", ms=6)
    ax.axhline(0, color=TXT2, lw=0.8)
    for _, r in w.iterrows():
        ax.text(r.post_week, r.ci_high + 0.15, f"{r.rel_lift_pct:+.0f}%".replace("-0%", "0%").replace("+0%", "0%"), ha="center", fontsize=8, color=TXT2)
    ax.set_xlabel("Week since launch")
    ax.set_ylabel("Extra night orders per 100 users")
    ax.set_xticks(range(1, 9))
    ax.set_ylim(-0.9, 4.1)
    ax.set_title(f"Free-delivery lift fades from +37% to 0% (slope {s['rel_lift_slope_pct_points_per_week']} pts/week)")
    save(fig, "04_novelty_decay.png")


def weekly_orders():
    con = connect(read_only=True)
    df = con.execute("""SELECT week_no, count(*) FILTER (WHERE is_night) AS night, count(*) FILTER (WHERE NOT is_night) AS day,
                               sum(contribution_margin) AS cm
                        FROM order_margin GROUP BY 1 ORDER BY 1""").df()
    con.close()
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.2))
    ax, ax2 = axes
    ax.plot(df.week_no, df.day / 1000, color=ORANGE, lw=2, label="Day")
    ax.plot(df.week_no, df.night / 1000, color=BLUE, lw=2, label="Night")
    ax.axvline(8.5, color=TXT2, lw=0.8, ls="--")
    ax.text(8.7, df.day.max() / 1000 * 0.55, "night launch", fontsize=8, color=TXT2)
    ax.set_title("Night orders added; day orders held")
    ax.set_xticks(range(2, 17, 2))
    ax2.set_xticks(range(2, 17, 2))
    ax.set_xlabel("Week")
    ax.set_ylabel("Delivered orders (thousands)")
    ax.legend(loc="center left")
    ax2.plot(df.week_no, df.cm / 100000, color=BLUE, lw=2, marker="o", ms=5)
    pre, post = df[df.week_no < 9].cm.mean() / 1e5, df[df.week_no >= 9].cm.mean() / 1e5
    ax2.hlines(pre, 1, 8, color=TXT2, lw=1, ls="--")
    ax2.hlines(post, 9, 16, color=TXT2, lw=1, ls="--")
    ax2.text(1, pre + 0.06, f"avg ₹{pre:.2f} L", fontsize=8.5, color=TXT2)
    ax2.text(9, post - 0.16, f"avg ₹{post:.2f} L", fontsize=8.5, color=TXT2)
    ax2.axvline(8.5, color=TXT2, lw=0.8, ls="--")
    ax2.set_title("Company margin per week fell after launch")
    ax2.set_xlabel("Week")
    ax2.set_ylabel("Contribution margin (₹ lakh / week)")
    save(fig, "05_weekly_orders_and_margin.png")


def policy():
    p = pd.read_csv(OUT / "policy_by_city.csv").set_index("city").loc[["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]]
    fig, ax = plt.subplots(figsize=(8, 3.3))
    x = range(len(p))
    ax.bar([i - 0.2 for i in x], p.actual_night_pnl_8w / 100000, width=0.36, color=GRAY, label="Today (4 stores, 50/50 test)")
    ax.bar([i + 0.2 for i in x], p.rec_night_pnl_8w / 100000, width=0.36, color=BLUE, label="Plan: ₹25 fee + right-sized stores")
    for i, (a, r, s) in enumerate(zip(p.actual_night_pnl_8w, p.rec_night_pnl_8w, p.rec_stores)):
        ax.text(i + 0.2, r / 100000 + 0.05, f"{int(s)} stores", ha="center", fontsize=8, color=TXT)
    ax.axhline(0, color=TXT2, lw=0.8)
    ax.set_xticks(list(x), p.index)
    ax.set_ylabel("Night P&L per 8 weeks (₹ lakh)")
    ax.legend(loc="lower left", fontsize=8.5)
    ax.set_ylim(top=1.55)
    ax.set_title(f"Nights go from -₹{abs(p.actual_night_pnl_8w.sum())/1e5:.2f} lakh to +₹{p.rec_night_pnl_8w.sum()/1e5:.2f} lakh per 8 weeks")
    save(fig, "06_policy_pnl.png")


def forecast():
    con = connect(read_only=True)
    hist = con.execute("""SELECT order_date AS date, count(*) AS n FROM delivered WHERE is_night GROUP BY 1 ORDER BY 1""").df()
    con.close()
    fc = pd.read_csv(OUT / "bonus_forecast_daily.csv")
    fc = fc[fc.city == "All cities"]
    fig, ax = plt.subplots(figsize=(8, 3))
    ax.plot(pd.to_datetime(hist.date), hist.n, color=BLUE, lw=1.8, label="Actual")
    d = pd.to_datetime(fc.date)
    ax.fill_between(d, fc.low_80, fc.high_80, color=BLUE, alpha=0.15, lw=0, label="80% band")
    ax.plot(d, fc.forecast, color=BLUE, lw=1.8, ls="--", label="Forecast")
    ax.set_ylabel("Night orders per night")
    ax.legend(loc="lower left", ncol=3, fontsize=8.5)
    ax.set_title(f"Night demand has settled at about {fc.forecast.mean():.0f} orders a night")
    save(fig, "07_forecast.png")


def run():
    for f in (waterfall, city_margin, density, novelty, weekly_orders, policy, forecast):
        f()
    print("charts written to report/figures")


if __name__ == "__main__":
    run()
