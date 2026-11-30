"""Static charts (PNG) for the business case documents (Word / PDF). Native, editable charts go in the deck.

Design rules (dataviz method): one axis per chart (no dual axes), thin marks, recessive grid, no top/right spines,
selective direct labels, a legend only for 2+ series, text in ink colours (never the series colour), the 1.00x cover
line and the payback point marked. Categorical palette (financial-report style) validated with the dataviz validator
(light surface, all pairs, all checks PASS): steel navy #2D5F95, bronze #B57B1F, teal #0F9483. The names BLUE /
ORANGE / AQUA are kept as slot names (1st / 2nd / 3rd series). Brand navy is for titles and tables only.
"""
# --- BD Agent Suite licence check: part of the licence terms, do not remove ---
def _bd_licence_check():
    import pathlib as _p, sys as _s
    _here = _p.Path(__file__).resolve().parent
    for _d in [_here, *_here.parents]:
        if (_d / "bd_licence.py").is_file():
            _s.path.insert(0, str(_d))
            try:
                import bd_licence
            finally:
                _s.path.pop(0)
            bd_licence.require("bd-business-review-agent")
            return
    _s.stderr.write("LICENCE: the BD Agent Suite licence check is missing. Reinstall the agent.\n")
    raise SystemExit(3)


_bd_licence_check()
del _bd_licence_check
# --- end of licence check ---

import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

BLUE, ORANGE, AQUA = "#2D5F95", "#B57B1F", "#0F9483"   # steel navy, bronze, teal
NAVY, INK, INK2, MUTED, GRID = "#0B2E4F", "#1F2937", "#52514e", "#6B7280", "#E5E7EB"
GOOD, BAD = "#1F7A4D", "#B42318"   # status colours: always with a text label
FONT = "Arial"

plt.rcParams.update({"font.family": FONT, "font.size": 9, "axes.edgecolor": "#C9CED6", "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.titlesize": 10, "axes.titleweight": "bold",
                     "axes.titlecolor": INK, "axes.titlelocation": "left", "axes.titlepad": 10,
                     "legend.frameon": False, "legend.fontsize": 8.5, "savefig.dpi": 220})


def _ax(w=6.6, h=3.0):
    fig, ax = plt.subplots(figsize=(w, h))
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.spines["left"].set_visible(False)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    return fig, ax


def _save(fig, path):
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path


def tkm(v, _=None):
    return f"{v:,.0f}"


def capex_breakdown(packages, path):
    """Horizontal bars, largest first: capital cost by package (Tk million)."""
    items = sorted(((p["name"], p["total"] / 1e6) for p in packages), key=lambda x: x[1])
    fig, ax = _ax(6.6, 0.42 * len(items) + 0.9)
    ax.yaxis.grid(False)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.barh([n for n, _ in items], [v for _, v in items], color=BLUE, height=0.55)
    tot = sum(v for _, v in items)
    for i, (_, v) in enumerate(items):
        ax.text(v + tot * 0.01, i, f"{v:,.1f}  ({v / tot:.0%})", va="center", fontsize=8.5, color=INK)
    ax.set_xlim(0, max(v for _, v in items) * 1.28)
    ax.xaxis.set_major_formatter(FuncFormatter(tkm))
    ax.set_title("Capital cost by package (Tk million, incl. duty and contingency)", loc="left")
    return _save(fig, path)


def funding(loan, equity, idc_fee, path):
    """One 100% bar: how the project is funded."""
    fig, ax = plt.subplots(figsize=(6.6, 1.35))
    ax.axis("off")
    tot = loan + equity
    left = 0
    for v, lab, col in ((loan, "Term loan", BLUE), (equity, "Sponsors' equity", ORANGE)):
        ax.barh(0, v / tot, left=left, color=col, height=0.5, edgecolor="white", linewidth=2)
        ax.text(left + v / tot / 2, 0, f"{lab}\nTk {v / 1e6:,.1f} m ({v / tot:.0%})", ha="center", va="center",
                color="white", fontsize=9, fontweight="bold")
        left += v / tot
    ax.set_xlim(0, 1)
    ax.set_title(f"Funding of the total project cost (Tk {tot / 1e6:,.1f} million)", loc="left", fontsize=10)
    return _save(fig, path)


def revenue_ebitda(years, rev, ebitda, path):
    fig, ax = _ax()
    x = range(len(years))
    w = 0.38
    ax.bar([i - w / 2 for i in x], [v / 1e6 for v in rev], w, color=BLUE, label="Revenue")
    ax.bar([i + w / 2 for i in x], [v / 1e6 for v in ebitda], w, color=ORANGE, label="EBITDA")
    ax.set_xticks(list(x), years)
    ax.yaxis.set_major_formatter(FuncFormatter(tkm))
    for i in (0, len(years) - 1):
        ax.text(i - w / 2, rev[i] / 1e6, f"{rev[i] / 1e6:,.0f}", ha="center", va="bottom", fontsize=8, color=INK)
        ax.text(i + w / 2, ebitda[i] / 1e6, f"{ebitda[i] / 1e6:,.0f}", ha="center", va="bottom", fontsize=8, color=INK)
    ax.legend(loc="upper left", ncol=2)
    ax.set_title("Revenue and EBITDA by fiscal year (Tk million)")
    return _save(fig, path)


def dscr(years, values, path, bank_min=None):
    """DSCR by year (repayment and grace years) with the 1.00x line and the bank's minimum."""
    pts = [(y, v) for y, v in zip(years, values) if v is not None]
    fig, ax = _ax()
    ax.bar([y for y, _ in pts], [v for _, v in pts], color=BLUE, width=0.55)
    for i, (y, v) in enumerate(pts):
        ax.text(i, v, f"{v:.2f}x", ha="center", va="bottom", fontsize=8, color=INK)
    ax.axhline(1.0, color=BAD, linewidth=1.2, linestyle="--", label="1.00x: cash flow just covers debt service")
    ax.legend(loc="upper left")
    if bank_min:
        ax.axhline(bank_min, color=INK2, linewidth=1, linestyle=":")
        ax.text(-0.4, bank_min, f"bank minimum {bank_min:.2f}x", va="bottom", fontsize=8, color=INK2)
    ax.set_ylim(0, max(v for _, v in pts) * 1.18)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.1f}x"))
    ax.set_title("Debt service cover ratio by year (cash flow available / interest + principal)")
    return _save(fig, path)


def loan_balance(years, bal, path):
    fig, ax = _ax(6.6, 2.6)
    ax.fill_between(range(len(years)), [b / 1e6 for b in bal], color=BLUE, alpha=0.18, linewidth=0)
    ax.plot(range(len(years)), [b / 1e6 for b in bal], color=BLUE, linewidth=2)
    ax.set_xticks(range(len(years)), years)
    ax.yaxis.set_major_formatter(FuncFormatter(tkm))
    i = max(range(len(bal)), key=lambda k: bal[k])
    ax.annotate(f"peak Tk {bal[i] / 1e6:,.1f} m", (i, bal[i] / 1e6), xytext=(6, 6), textcoords="offset points",
                fontsize=8, color=INK)
    ax.set_title("Term loan outstanding at year-end (Tk million)")
    return _save(fig, path)


def cumulative_cash(years, fcf, payback, path):
    cum, c = [], 0
    for v in fcf:
        c += v
        cum.append(c / 1e6)
    fig, ax = _ax()
    ax.axhline(0, color="#9CA3AF", linewidth=0.8)
    ax.plot(range(len(years)), cum, color=BLUE, linewidth=2, marker="o", markersize=4)
    ax.fill_between(range(len(years)), cum, 0, where=[v < 0 for v in cum], interpolate=True, color=ORANGE, alpha=0.15,
                    linewidth=0)
    ax.fill_between(range(len(years)), cum, 0, where=[v >= 0 for v in cum], interpolate=True, color=BLUE, alpha=0.12,
                    linewidth=0)
    ax.set_xticks(range(len(years)), years)
    ax.yaxis.set_major_formatter(FuncFormatter(tkm))
    if payback:
        ax.axvline(payback - 1, color=INK2, linewidth=1, linestyle=":")
        ax.text(payback - 1, min(cum), f"  payback after {payback:.1f} years", fontsize=8, color=INK2, va="bottom")
    ax.set_title("Cumulative project free cash flow (Tk million): the investment and its recovery")
    return _save(fig, path)


def tornado(rows, base_npv, path, labels):
    """NPV change for each driver at -10% and +10%, largest swing on top (one axis, diverging from the Base NPV)."""
    rows = list(reversed(rows))
    fig, ax = _ax(6.6, 0.45 * len(rows) + 1.1)
    ax.yaxis.grid(False)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    names = [labels[r["driver"]] for r in rows]
    lo = [(r["npv_low"] - base_npv) / 1e6 for r in rows]
    hi = [(r["npv_high"] - base_npv) / 1e6 for r in rows]
    ax.barh(names, lo, color=ORANGE, height=0.5, label="driver -10%")
    ax.barh(names, hi, color=BLUE, height=0.5, label="driver +10%")
    ax.axvline(0, color=INK2, linewidth=1)
    for i in range(len(rows)):
        for v in (lo[i], hi[i]):
            ax.text(v + (6 if v >= 0 else -6), i, f"{v:+,.0f}", va="center", ha="left" if v >= 0 else "right", fontsize=8,
                    color=INK)
    m = max(abs(v) for v in lo + hi)
    ax.set_xlim(-m * 1.3, m * 1.3)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:+,.0f}"))
    ax.legend(loc="lower right")
    ax.set_title(f"Change in project NPV from the Base case (Tk {base_npv / 1e6:,.1f} m), Tk million", loc="left")
    return _save(fig, path)


def scenarios(metrics, path):
    names = ("Downside", "Base", "Upside")
    vals = [metrics[n]["npv"] / 1e6 for n in names]
    fig, ax = _ax(6.6, 2.6)
    ax.bar(names, vals, color=[ORANGE, BLUE, AQUA], width=0.5)
    ax.axhline(0, color="#9CA3AF", linewidth=0.8)
    for i, (n, v) in enumerate(zip(names, vals)):
        irr = metrics[n]["irr"]
        ax.text(i, v + (8 if v >= 0 else -8), f"NPV {v:,.0f}\nIRR {irr:.1%}" if irr is not None else f"NPV {v:,.0f}",
                ha="center", va="bottom" if v >= 0 else "top", fontsize=8, color=INK)
    lo, hi = min(vals + [0]), max(vals + [0])
    ax.set_ylim(lo * 2.1 if lo < 0 else 0, hi * 1.35)
    ax.tick_params(axis="x", pad=6)
    ax.yaxis.set_major_formatter(FuncFormatter(tkm))
    ax.set_title("Project NPV by scenario (Tk million)")
    return _save(fig, path)


def market_series(points, title, unit, path):
    """A market indicator over time from cited data points (bars, labelled)."""
    pts = sorted(points, key=lambda m: str(m["year"]))
    fig, ax = _ax(6.6, 2.5)
    ax.bar([str(m["year"]) for m in pts], [m["value"] for m in pts], color=BLUE, width=0.45)
    for i, m in enumerate(pts):
        ax.text(i, m["value"], f"{m['value']:,.1f} {unit}", ha="center", va="bottom", fontsize=8.5, color=INK)
    ax.set_ylim(0, max(m["value"] for m in pts) * 1.25)
    ax.set_title(title)
    return _save(fig, path)


def utilisation(years, util, path):
    fig, ax = _ax(6.6, 2.4)
    ax.plot(range(len(years)), [u * 100 for u in util], color=BLUE, linewidth=2, marker="o", markersize=4)
    ax.set_xticks(range(len(years)), years)
    ax.set_ylim(0, 100)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    for i in (0, len(util) - 1):
        ax.text(i, util[i] * 100 + 4, f"{util[i]:.0%}", ha="center", fontsize=8, color=INK)
    ax.set_title("Capacity utilisation: the ramp-up assumed in the model")
    return _save(fig, path)


def all_charts(meta, nar, out_dir):
    """Every chart the documents use; returns {name: path}."""
    os.makedirs(out_dir, exist_ok=True)
    S, M, nc, fy0, N = meta["series"]["Base"], meta["metrics"], meta["nc"], meta["first_fy"], meta["N"]
    ops = list(range(nc, nc + N))
    yrs = [f"FY{str(fy0 + i)[2:]}" for i in ops]
    all_yrs = [f"FY{str(fy0 + i)[2:]}" for i in range(nc + N)]
    B = M["Base"]
    labels = {"price": "Selling prices", "volume": "Sales volumes", "var": "Variable cost a unit",
              "capex": "Capital cost", "fixed": "Fixed costs"}
    p = lambda n: os.path.join(out_dir, n + ".png")  # noqa: E731
    c = {"capex": capex_breakdown(meta["packages"], p("capex")),
         "funding": funding(B["loan"], B["equity"], B["idc"] + B["fee"], p("funding")),
         "rev_ebitda": revenue_ebitda(yrs, [S["rev"][i] for i in ops], [S["ebitda"][i] for i in ops], p("rev_ebitda")),
         "dscr": dscr(yrs, [S["dscr"][i] for i in ops], p("dscr")),
         "loan": loan_balance(all_yrs, S["bal_close"], p("loan")),
         "cumcash": cumulative_cash(all_yrs, S["fcf"], B["payback"], p("cumcash")),
         "tornado": tornado(meta["sensitivity"]["tornado"], B["npv"], p("tornado"), labels),
         "scenarios": scenarios(M, p("scenarios")),
         "util": utilisation(yrs, meta["util"], p("util"))}
    groups = {}
    for m in nar.get("market_data") or []:
        if isinstance(m["value"], (int, float)):
            groups.setdefault((m["label"], m.get("unit", "")), []).append(m)
    trend = next(((k, v) for k, v in groups.items() if len(v) >= 2), None)
    if trend:
        (lab, unit), pts = trend
        c["market"] = market_series(pts, f"{lab} ({unit})", unit, p("market"))
        c["market_source"] = sorted({m["source"] for m in pts})
    return c


def financing_costs(options, path):
    """Effective after-tax cost on funds used, by option; ineligible options in grey and labelled."""
    opts = sorted(options, key=lambda o: o["effective_after_tax"] or 9)
    fig, ax = _ax(6.6, 0.5 * len(opts) + 1.0)
    ax.yaxis.grid(False)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    names = [o["name"] for o in reversed(opts)]
    vals = [(o["effective_after_tax"] or 0) * 100 for o in reversed(opts)]
    cols = [BLUE if o["eligible"] else "#C9CED6" for o in reversed(opts)]
    ax.barh(names, vals, color=cols, height=0.55)
    for i, o in enumerate(reversed(opts)):
        ax.text(vals[i] + 0.05, i, f"{vals[i]:.2f}%" + ("" if o["eligible"] else "  not eligible"), va="center",
                fontsize=8.5, color=INK if o["eligible"] else MUTED)
    ax.set_xlim(min(vals) * 0.9, max(vals) * 1.12)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.1f}%"))
    ax.set_title("Effective cost on funds used, after tax (lower is better)", loc="left")
    return _save(fig, path)


def debt_service_profiles(options, path):
    """Annual debt service (interest + principal + fees) for up to three options, one axis."""
    fig, ax = _ax()
    for o, col in zip(options[:3], (BLUE, ORANGE, AQUA)):
        rows = [r for r in o["rows"] if r["op"]]
        ax.plot([f"FY{str(r['fy'])[2:]}" for r in rows], [(r["interest"] + r["principal"] + r["fees"]) / 1e6 for r in rows],
                color=col, linewidth=2, marker="o", markersize=3.5, label=o["name"])
    ax.yaxis.set_major_formatter(FuncFormatter(tkm))
    ax.legend(loc="upper right", fontsize=8)
    ax.set_title("Debt service by year, Tk million (a bullet bond repays everything in its final year)")
    return _save(fig, path)


def share_bars(table, path):
    """Market shares from one table (one metric, one year), largest first, 'Others' last."""
    rows = [r for r in table["rows"] if r.get("share") is not None]
    others = [r for r in rows if "other" in r["company"].lower()]
    main = sorted([r for r in rows if r not in others], key=lambda r: r["share"])
    rows = others + main
    fig, ax = _ax(6.6, 0.42 * len(rows) + 1.0)
    ax.yaxis.grid(False)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    names = [r["company"].replace(" (remainder, firm's arithmetic)", "") for r in rows]
    vals = [r["share"] * 100 for r in rows]
    ax.barh(names, vals, color=["#C9CED6" if r in others else BLUE for r in rows], height=0.55)
    for i, v in enumerate(vals):
        ax.text(v + 0.5, i, f"{v:.1f}%", va="center", fontsize=8.5, color=INK)
    ax.set_xlim(0, max(vals) * 1.2)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.set_title(f"{table['table']}", loc="left")
    return _save(fig, path)


def subject_series(findings, subjects, unit, title, path):
    """Up to three subjects sharing one unit, plotted by year (one axis)."""
    fig, ax = _ax(6.6, 2.8)
    import re
    years = sorted({str(f["year"]) for f in findings if f.get("subject") in subjects},
                   key=lambda y: (int(re.search(r"\d{4}", y).group()) if re.search(r"\d{4}", y) else 0, y))
    k = len(subjects[:3])
    w = 0.8 / k
    for j, (s, col) in enumerate(zip(subjects, (BLUE, ORANGE, AQUA))):
        pts = {str(f["year"]): f["value"] for f in findings if f.get("subject") == s}
        xs = [years.index(y) - 0.4 + w * (j + 0.5) for y in years if y in pts]
        ys = [pts[y] for y in years if y in pts]
        ax.bar(xs, ys, width=w * 0.92, color=col, label=s)        # bars from zero: no exaggerated change
        for x, y in zip(xs, ys):
            ax.text(x, y, f"{y:,.1f}", fontsize=8, color=INK, va="bottom", ha="center")
    ax.set_xticks(range(len(years)), years)
    ax.set_ylim(0, max(f["value"] for f in findings if f.get("subject") in subjects) * 1.2)
    if k > 1:
        ax.legend(loc="upper left")
    ax.set_title(f"{title} ({unit})", loc="left")
    return _save(fig, path)


def confidence_mix(findings, dims, path):
    """Stacked bars: findings by dimension and confidence (status-style colours with labels)."""
    labels = [d["title"] for d in dims]
    data = {c: [sum(1 for f in findings if f.get("dimension") == d["id"] and f.get("confidence") == c) for d in dims]
            for c in ("high", "medium", "low")}
    fig, ax = _ax(6.6, 0.38 * len(dims) + 1.1)
    ax.yaxis.grid(False)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    left = [0] * len(dims)
    for c, col in (("high", "#1F7A4D"), ("medium", "#C98500"), ("low", "#B42318")):
        ax.barh(labels, data[c], left=left, color=col, height=0.55, label=c, edgecolor="white", linewidth=1.5)
        left = [a + b for a, b in zip(left, data[c])]
    ax.invert_yaxis()
    ax.legend(loc="lower right", ncol=3)
    ax.set_title("Findings by dimension and confidence", loc="left")
    return _save(fig, path)
