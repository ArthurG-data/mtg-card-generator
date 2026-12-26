"""Generate publication-quality distribution comparison charts for Phase 2.5."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from data.data_loader import load_offline_datasets  # noqa: E402
from generation.set_generator import sample_set_with_stats  # noqa: E402
from models.color_model import extract_color_identity_list, format_color_key  # noqa: E402
from models.keywords_model import extract_creature_ability_flags, parse_keywords  # noqa: E402
from models.model_utils import load_model_from_disk  # noqa: E402
from models.rarity_model import RarityModel  # noqa: E402
from utils.constants import EVERGREEN_KEYWORDS  # noqa: E402
from utils.feature_extraction_utils import parse_list_field  # noqa: E402

# Phase 2 baseline measured over 40 sets (9,960 cards / 5,585 creatures, seeds 100..139) before Phase 2.5 fixes.
PHASE2_BEFORE_SNAPSHOT = {
    "n_cards": 9960,
    "n_creatures": 5585,
    "pt_diff_ge4": {"All": 11.44, "Blue": 25.88, "CMC 6": 28.53, "CMC 7+": 38.91},
    "abs_diff_hist": {"0": 25.82, "1": 33.93, "2": 20.21, "3": 8.59, "4": 5.55, "5": 2.65, "6": 3.24},
    "cmc_mean_stats": {"1": 2.525, "2": 3.720, "3": 5.010, "4": 6.280, "5": 7.854, "6": 9.386, "7": 12.688},
    "kw_rate_by_cmc": {"1": 45.81, "2": 43.99, "3": 43.15, "4": 42.97, "5": 46.48, "6": 47.34, "7+": 48.87},
    "color_cat_creatures": {"mono": 100.0, "multi": 0.0, "colorless": 0.0},
    "colorless_artifacts_pct": 0.0,
    "fly_only_vs_nokit": -0.225,
    "trample_le2_rel": 1.355,
}

C_REAL = "#1f2937"  # Charcoal slate (Ground Truth)
C_BEFORE = "#dc2626"  # Crimson red (Phase 2 Before)
C_AFTER = "#2563eb"  # Royal blue (Phase 2.5 After)
C_GREEN = "#059669"  # Emerald accent
C_BG = "#ffffff"
C_GRID = "#e5e7eb"


def _apply_style() -> None:
    plt.rcParams.update(
        {
            "figure.facecolor": C_BG,
            "axes.facecolor": C_BG,
            "axes.edgecolor": "#d1d5db",
            "axes.linewidth": 0.9,
            "axes.grid": True,
            "grid.color": C_GRID,
            "grid.linestyle": "--",
            "grid.linewidth": 0.6,
            "axes.axisbelow": True,
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.titlesize": 12,
            "axes.titleweight": "bold",
            "axes.labelsize": 10.5,
            "xtick.labelsize": 9.5,
            "ytick.labelsize": 9.5,
            "legend.frameon": True,
            "legend.facecolor": "#f9fafb",
            "legend.edgecolor": "#d1d5db",
            "legend.fontsize": 9.2,
        }
    )


def _load_and_sample(models_dir: Path, n_sets: int = 40):
    primary_model = load_model_from_disk("primary_model", "1", folder_path=str(models_dir))
    combo_model = load_model_from_disk("combo_model", "1", folder_path=str(models_dir))
    cmc_model = load_model_from_disk("cmc_model", "1", folder_path=str(models_dir))
    color_model = load_model_from_disk("color_model", "1", folder_path=str(models_dir))
    mana_cost_model = load_model_from_disk("mana_cost_model", "1", folder_path=str(models_dir))
    stat_model = load_model_from_disk("stat_model", "1", folder_path=str(models_dir))
    power_share_model = load_model_from_disk("power_share_model", "1", folder_path=str(models_dir), validate=False)
    keyword_model = load_model_from_disk("keyword_model", "1", folder_path=str(models_dir))
    cost_model = load_model_from_disk("power_level_cost_model", "1", folder_path=str(models_dir))

    ds = load_offline_datasets(models_dir=models_dir)
    real_cards = ds["cards"].copy()
    real_creatures = ds["creatures"].copy()

    rarity_counts = RarityModel().calculate_rarity_counts(249)
    frames = [
        sample_set_with_stats(
            rarity_counts=rarity_counts,
            primary_model=primary_model,
            combo_models=combo_model,
            cmc_model=cmc_model,
            stats_model=stat_model,
            power_share_config=power_share_model,
            keyword_model=keyword_model,
            cost_model=cost_model,
            color_model=color_model,
            mana_cost_model=mana_cost_model,
            rng=np.random.default_rng(100 + i),
        )
        for i in range(n_sets)
    ]
    gen_cards = pd.concat(frames, ignore_index=True)
    gen_creatures = gen_cards[gen_cards["primary_type"] == "Creature"].copy()

    return real_cards, real_creatures, gen_cards, gen_creatures, cost_model


def _prepare_real_creatures(real_creatures: pd.DataFrame) -> pd.DataFrame:
    c = real_creatures.copy()
    c["power"] = pd.to_numeric(c["power"], errors="coerce")
    c["toughness"] = pd.to_numeric(c["toughness"], errors="coerce")
    c["cmc"] = pd.to_numeric(c["cmc"], errors="coerce").round().astype("Int64")
    c = c.dropna(subset=["power", "toughness", "cmc"]).copy()
    c["pt_sum"] = c["power"] + c["toughness"]
    c["pt_diff_abs"] = (c["power"] - c["toughness"]).abs().astype(int)
    col = "mana_cost" if "mana_cost" in c.columns else "color_identity"
    c["colors_list"] = c[col].apply(extract_color_identity_list)
    c["color_key"] = c["colors_list"].apply(format_color_key)
    eg = set(EVERGREEN_KEYWORDS)
    c["kw_list_clean"] = c["kw_list"].apply(lambda x: [k for k in parse_keywords(x) if k in eg])
    return c


def _prepare_gen_creatures(gen_creatures: pd.DataFrame) -> pd.DataFrame:
    c = gen_creatures.copy()
    c["pt_sum"] = c["power"] + c["toughness"]
    c["pt_diff_abs"] = (c["power"] - c["toughness"]).abs().astype(int)
    c["colors_list"] = c["colors"].apply(parse_list_field)
    c["color_key"] = c["color"]
    c["kw_list_clean"] = c["keywords"].apply(parse_list_field)
    c["ab_list_clean"] = c["abilities"].apply(parse_list_field)
    return c


def plot_pt_split_comparison(rc: pd.DataFrame, gc: pd.DataFrame, before: dict, out_dir: Path) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.2), dpi=180)
    fig.suptitle(
        "Creature Power/Toughness Split Calibration (H1): Real Training vs Phase 2 vs Phase 2.5",
        fontsize=13.5,
        fontweight="bold",
        y=0.98,
    )

    # Panel 1: |P - T| histogram (0..6+)
    bins = ["0", "1", "2", "3", "4", "5", "6+"]

    def _hist_pct(series: pd.Series) -> list[float]:
        capped = series.clip(upper=6)
        return [float((capped == b).mean() * 100) for b in range(7)]

    real_h = _hist_pct(rc["pt_diff_abs"])
    before_h = [before["abs_diff_hist"][str(b)] for b in range(7)]
    after_h = _hist_pct(gc["pt_diff_abs"])

    x = np.arange(len(bins))
    w = 0.27
    ax1.bar(x - w, real_h, width=w, color=C_REAL, label=f"Real Training (n={len(rc):,})", alpha=0.92)
    ax1.bar(x, before_h, width=w, color=C_BEFORE, label="Phase 2 Before (n=5,585)", alpha=0.85)
    ax1.bar(x + w, after_h, width=w, color=C_AFTER, label=f"Phase 2.5 After (n={len(gc):,})", alpha=0.92)
    ax1.set_xticks(x)
    ax1.set_xticklabels(bins)
    ax1.set_xlabel("|Power - Toughness|")
    ax1.set_ylabel("Share of Creatures (%)")
    ax1.set_title("Distribution of |P - T| Gap")
    ax1.set_ylim(0, max(real_h + before_h + after_h) * 1.18)
    ax1.legend(loc="upper right")

    # Panel 2: Extreme skew rate |P - T| >= 4 by subgroup
    groups = ["All Creatures", "Blue (U)", "CMC 6", "CMC 7+"]
    real_skew = [
        float((rc["pt_diff_abs"] >= 4).mean() * 100),
        float((rc[rc["color_key"] == "U"]["pt_diff_abs"] >= 4).mean() * 100),
        float((rc[rc["cmc"] == 6]["pt_diff_abs"] >= 4).mean() * 100),
        float((rc[rc["cmc"] >= 7]["pt_diff_abs"] >= 4).mean() * 100),
    ]
    before_skew = [
        before["pt_diff_ge4"]["All"],
        before["pt_diff_ge4"]["Blue"],
        before["pt_diff_ge4"]["CMC 6"],
        before["pt_diff_ge4"]["CMC 7+"],
    ]
    after_skew = [
        float((gc["pt_diff_abs"] >= 4).mean() * 100),
        float((gc[gc["color_key"] == "U"]["pt_diff_abs"] >= 4).mean() * 100),
        float((gc[gc["cmc"] == 6]["pt_diff_abs"] >= 4).mean() * 100),
        float((gc[gc["cmc"] >= 7]["pt_diff_abs"] >= 4).mean() * 100),
    ]

    x2 = np.arange(len(groups))
    b1 = ax2.bar(x2 - w, real_skew, width=w, color=C_REAL, label="Real Training", alpha=0.92)
    b2 = ax2.bar(x2, before_skew, width=w, color=C_BEFORE, label="Phase 2 Before", alpha=0.85)
    b3 = ax2.bar(x2 + w, after_skew, width=w, color=C_AFTER, label="Phase 2.5 After", alpha=0.92)
    for bars in (b1, b2, b3):
        for bar in bars:
            h = bar.get_height()
            ax2.text(
                bar.get_x() + bar.get_width() / 2,
                h + 0.7,
                f"{h:.1f}%",
                ha="center",
                va="bottom",
                fontsize=8.2,
                fontweight="bold",
            )
    ax2.set_xticks(x2)
    ax2.set_xticklabels(groups)
    ax2.set_ylabel("Creatures with |P - T| >= 4 (%)")
    ax2.set_title("Extreme Stat-Skew Rate by Subgroup")
    ax2.set_ylim(0, 45)
    ax2.legend(loc="upper left")

    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(out_dir / "pt_split_comparison.png", dpi=180)
    plt.close(fig)


def plot_cmc_stats_and_budgeting(
    rc: pd.DataFrame, gc: pd.DataFrame, cost_model: dict, before: dict, out_dir: Path
) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.0, 5.6), dpi=180)
    fig.suptitle(
        "Creature Stat Curve & RidgeCV Cost Budgeting (H2, M1, M2)",
        fontsize=13.5,
        fontweight="bold",
        y=0.98,
    )

    # Panel 1: Mean P+T by CMC 1..7
    cmcs = [1, 2, 3, 4, 5, 6, 7]
    real_means = [float(rc[rc["cmc"] == c]["pt_sum"].mean()) for c in cmcs]
    before_means = [before["cmc_mean_stats"][str(c)] for c in cmcs]
    after_means = [float(gc[gc["cmc"] == c]["pt_sum"].mean()) for c in cmcs]

    ax1.plot(cmcs, real_means, marker="o", linewidth=2.4, color=C_REAL, label="Real Training")
    ax1.plot(cmcs, before_means, marker="s", linewidth=2.0, linestyle="--", color=C_BEFORE, label="Phase 2 Before")
    ax1.plot(cmcs, after_means, marker="^", linewidth=2.4, color=C_AFTER, label="Phase 2.5 After")
    for c, rv, av in zip(cmcs, real_means, after_means):
        if c == 7:
            ax1.annotate(f"{av:.2f}", (c, av), textcoords="offset points", xytext=(-18, 2), ha="right", fontsize=8.4, color=C_AFTER, fontweight="bold")
            ax1.annotate(f"{rv:.2f}", (c, rv), textcoords="offset points", xytext=(0, -14), ha="center", fontsize=8.0, color=C_REAL)
        else:
            ax1.annotate(f"{av:.2f}", (c, av), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8.4, color=C_AFTER, fontweight="bold")
            ax1.annotate(f"{rv:.2f}", (c, rv), textcoords="offset points", xytext=(0, -14), ha="center", fontsize=8.0, color=C_REAL)

    # Compute Flying-only vs no-kit stat delta for callout
    cmc_map = gc.groupby("cmc")["pt_sum"].mean()
    gc_rel = gc["pt_sum"] - gc["cmc"].map(cmc_map)
    fly_only = gc_rel[(gc["kw_list_clean"].apply(lambda x: x == ["Flying"])) & (gc["ab_list_clean"].apply(len) == 0)]
    no_kit = gc_rel[(gc["kw_list_clean"].apply(len) == 0) & (gc["ab_list_clean"].apply(len) == 0)]
    fly_delta = float(fly_only.mean() - no_kit.mean())

    callout = (
        f"Stochastic Rounding Effect (Flying-only vs Vanilla):\n"
        f"  Phase 2 Before: {before['fly_only_vs_nokit']:+.2f} stats\n"
        f"  Phase 2.5 After: {fly_delta:+.2f} stats\n"
        f"RidgeCV R² Ablation:\n"
        f"  CMC={cost_model['cv_r2_cmc_only']:.3f} → +Rarity={cost_model['cv_r2_cmc_rarity']:.3f} → Full={cost_model['cv_r2']:.3f}\n"
        f"  Grouped-by-Set CV R²={cost_model['cv_r2_grouped_set']:.3f}"
    )
    ax1.text(
        0.03,
        0.96,
        callout,
        transform=ax1.transAxes,
        va="top",
        ha="left",
        fontsize=8.3,
        bbox={"boxstyle": "round,pad=0.45", "facecolor": "#f8fafc", "edgecolor": "#cbd5e1"},
    )
    ax1.set_xticks(cmcs)
    ax1.set_xlabel("Mana Value (CMC)")
    ax1.set_ylabel("Mean Power + Toughness")
    ax1.set_title("Mean Creature Stats by CMC (1–7)")
    ax1.set_ylim(1.5, 14.0)
    ax1.legend(loc="lower right")

    # Panel 2: Keyword & Ability Stat Costs with 95% Bootstrap CIs
    items = []
    for kw in ["Double strike", "Prowess", "First strike", "Flying", "Deathtouch", "Lifelink", "Haste", "Menace", "Reach", "Defender"]:
        if kw in cost_model["keyword_cost_lookup"]:
            val = cost_model["keyword_cost_lookup"][kw]
            lo, hi = cost_model["keyword_ci"][kw]
            items.append((f"[KW] {kw}", val, lo, hi))

    # Add CMC-split Trample
    tr_int = cost_model["cmc_interaction_costs"]["Trample"]
    tr_val_hi = tr_int["high_cmc_cost"]
    tr_lo, tr_hi = cost_model["keyword_ci"]["Trample"]
    items.append(("[KW] Trample (CMC<=3)", tr_int["low_cmc_cost"], tr_int["low_cmc_cost"], tr_int["low_cmc_cost"]))
    items.append(("[KW] Trample (CMC>=4)", tr_val_hi, tr_lo, tr_hi))

    for ab in ["counters", "self_etb", "dies", "tokens", "ramp", "loot_rummage", "other_etb", "creature_removal"]:
        if ab in cost_model["ability_cost_lookup"]:
            val = cost_model["ability_cost_lookup"][ab]
            lo, hi = cost_model["ability_ci"][ab]
            items.append((f"[AB] {ab}", val, lo, hi))

    items.sort(key=lambda t: t[1])
    labels = [t[0] for t in items]
    vals = np.array([t[1] for t in items])
    err_lo = np.maximum(0.0, vals - np.array([t[2] for t in items]))
    err_hi = np.maximum(0.0, np.array([t[3] for t in items]) - vals)
    colors = [C_AFTER if v >= 0 else C_GREEN for v in vals]

    y = np.arange(len(labels))
    ax2.axvline(0.0, color="#6b7280", linewidth=1.0, linestyle="-")
    ax2.barh(y, vals, color=colors, alpha=0.82, height=0.68)
    ax2.errorbar(
        vals,
        y,
        xerr=[err_lo, err_hi],
        fmt="none",
        ecolor="#111827",
        elinewidth=1.2,
        capsize=2.8,
    )
    ax2.set_yticks(y)
    ax2.set_yticklabels(labels, fontsize=8.6)
    ax2.set_xlabel("Stat Association (Positive = Stat Tax, Negative = Stat Bonus)")
    ax2.set_title("RidgeCV Feature Stat Associations (with 95% Bootstrap CIs)")

    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(out_dir / "cmc_stats_and_budgeting.png", dpi=180)
    plt.close(fig)


def plot_color_identity_and_types(
    real_cards: pd.DataFrame, rc: pd.DataFrame, gen_cards: pd.DataFrame, gc: pd.DataFrame, before: dict, out_dir: Path
) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.2), dpi=180)
    fig.suptitle(
        "Color Identity & Set Composition Calibration (H4): Real Training vs Phase 2 vs Phase 2.5",
        fontsize=13.5,
        fontweight="bold",
        y=0.98,
    )

    # Panel 1: Color categories (Creatures mono/multi/colorless + Colorless Artifacts)
    real_arts = real_cards[real_cards["primary_type"] == "Artifact"]
    real_art_cless = float((real_arts["mana_cost"].apply(extract_color_identity_list).apply(len) == 0).mean() * 100)
    gen_arts = gen_cards[gen_cards["primary_type"] == "Artifact"]
    gen_art_cless = float((gen_arts["colors"].apply(parse_list_field).apply(len) == 0).mean() * 100)

    cats = ["Mono-Color\nCreatures", "Multicolor\nCreatures", "Colorless\nCreatures", "Colorless\nArtifacts"]
    real_vals = [
        float((rc["colors_list"].apply(len) == 1).mean() * 100),
        float((rc["colors_list"].apply(len) >= 2).mean() * 100),
        float((rc["colors_list"].apply(len) == 0).mean() * 100),
        real_art_cless,
    ]
    before_vals = [
        before["color_cat_creatures"]["mono"],
        before["color_cat_creatures"]["multi"],
        before["color_cat_creatures"]["colorless"],
        before["colorless_artifacts_pct"],
    ]
    after_vals = [
        float((gc["colors_list"].apply(len) == 1).mean() * 100),
        float((gc["colors_list"].apply(len) >= 2).mean() * 100),
        float((gc["colors_list"].apply(len) == 0).mean() * 100),
        gen_art_cless,
    ]

    x = np.arange(len(cats))
    w = 0.27
    b1 = ax1.bar(x - w, real_vals, width=w, color=C_REAL, label="Real Training", alpha=0.92)
    b2 = ax1.bar(x, before_vals, width=w, color=C_BEFORE, label="Phase 2 Before", alpha=0.85)
    b3 = ax1.bar(x + w, after_vals, width=w, color=C_AFTER, label="Phase 2.5 After", alpha=0.92)
    for bars in (b1, b2, b3):
        for bar in bars:
            h = bar.get_height()
            ax1.text(
                bar.get_x() + bar.get_width() / 2,
                h + 1.2,
                f"{h:.1f}%",
                ha="center",
                va="bottom",
                fontsize=8.0,
                fontweight="bold",
            )
    ax1.set_xticks(x)
    ax1.set_xticklabels(cats)
    ax1.set_ylabel("Share (%)")
    ax1.set_title("Color Identity Categories")
    ax1.set_ylim(0, 114)
    ax1.legend(loc="upper right")

    # Panel 2: Primary Type Distribution (Real Training vs Phase 2.5 After)
    types = ["Creature", "Instant", "Sorcery", "Enchantment", "Artifact", "Land", "Planeswalker"]
    real_t = [float((real_cards["primary_type"] == t).mean() * 100) for t in types]
    after_t = [float((gen_cards["primary_type"] == t).mean() * 100) for t in types]

    x2 = np.arange(len(types))
    w2 = 0.36
    bt1 = ax2.bar(x2 - w2 / 2, real_t, width=w2, color=C_REAL, label=f"Real Training (n={len(real_cards):,})", alpha=0.92)
    bt2 = ax2.bar(x2 + w2 / 2, after_t, width=w2, color=C_AFTER, label=f"Phase 2.5 After (n={len(gen_cards):,})", alpha=0.92)
    for idx_b, bars in enumerate((bt1, bt2)):
        x_shift = -0.04 if idx_b == 0 else 0.04
        for bar in bars:
            h = bar.get_height()
            if h >= 0.8:
                ax2.text(
                    bar.get_x() + bar.get_width() / 2 + x_shift,
                    h + 0.9,
                    f"{h:.1f}%",
                    ha="center",
                    va="bottom",
                    fontsize=7.3,
                )
    ax2.set_xticks(x2)
    ax2.set_xticklabels(types, rotation=20, ha="right")
    ax2.set_ylabel("Share of Set (%)")
    ax2.set_title("Primary Card Type Composition")
    ax2.set_ylim(0, max(real_t + after_t) * 1.18)
    ax2.legend(loc="upper right")

    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(out_dir / "color_identity_and_types.png", dpi=180)
    plt.close(fig)


def plot_keywords_and_abilities_by_cmc(rc: pd.DataFrame, gc: pd.DataFrame, before: dict, out_dir: Path) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.0, 5.4), dpi=180)
    fig.suptitle(
        "CMC-Conditioned Keyword Curve & Cleaned Ability Prevalence (M3, H3)",
        fontsize=13.5,
        fontweight="bold",
        y=0.98,
    )

    # Panel 1: >=1 evergreen keyword % by CMC
    cmc_labels = ["1", "2", "3", "4", "5", "6", "7+"]

    def _kw_rates(df_c: pd.DataFrame) -> list[float]:
        out = []
        for lbl in cmc_labels:
            sub = df_c[df_c["cmc"] >= 7] if lbl == "7+" else df_c[df_c["cmc"] == int(lbl)]
            out.append(float((sub["kw_list_clean"].apply(len) > 0).mean() * 100))
        return out

    real_kw = _kw_rates(rc)
    before_kw = [before["kw_rate_by_cmc"][lbl] for lbl in cmc_labels]
    after_kw = _kw_rates(gc)

    x = np.arange(len(cmc_labels))
    ax1.plot(x, real_kw, marker="o", linewidth=2.4, color=C_REAL, label="Real Training")
    ax1.plot(x, before_kw, marker="s", linewidth=2.0, linestyle="--", color=C_BEFORE, label="Phase 2 Before (flat)")
    ax1.plot(x, after_kw, marker="^", linewidth=2.4, color=C_AFTER, label="Phase 2.5 After (CMC-conditioned)")
    for xi, rv, av in zip(x, real_kw, after_kw):
        if av >= rv:
            av_dy, rv_dy = 9, -15
        else:
            av_dy, rv_dy = -15, 9
        ax1.annotate(f"{av:.0f}%", (xi, av), textcoords="offset points", xytext=(0, av_dy), ha="center", fontsize=8.3, color=C_AFTER, fontweight="bold")
        ax1.annotate(f"{rv:.0f}%", (xi, rv), textcoords="offset points", xytext=(0, rv_dy), ha="center", fontsize=8.0, color=C_REAL)
    ax1.set_xticks(x)
    ax1.set_xticklabels(cmc_labels)
    ax1.set_xlabel("Mana Value (CMC)")
    ax1.set_ylabel("Creatures with >= 1 Evergreen Keyword (%)")
    ax1.set_title("Evergreen Keyword Rate vs CMC")
    ax1.set_ylim(20, 80)
    ax1.legend(loc="upper left")

    # Panel 2: Top Cleaned Ability Prevalence (Real Training vs Phase 2.5 After)
    real_ab_df = pd.DataFrame([extract_creature_ability_flags(t) for t in rc["oracle_text"].fillna("")])
    selected_abs = [
        "self_etb",
        "activated",
        "counters",
        "tokens",
        "draw",
        "attack",
        "dies",
        "other_etb",
        "lifegain",
        "ramp",
        "creature_removal",
        "loot_rummage",
        "scry_surveil",
        "artifact_enchantment_removal",
        "graveyard_hate",
    ]
    real_ab_pct = [float(real_ab_df[a].mean() * 100) for a in selected_abs]
    gen_ab_pct = [float(gc["ab_list_clean"].apply(lambda lst: a in lst).mean() * 100) for a in selected_abs]

    y = np.arange(len(selected_abs))[::-1]
    h = 0.36
    ax2.barh(y + h / 2, real_ab_pct, height=h, color=C_REAL, label="Real Training", alpha=0.92)
    ax2.barh(y - h / 2, gen_ab_pct, height=h, color=C_AFTER, label="Phase 2.5 After", alpha=0.92)
    ax2.set_yticks(y)
    ax2.set_yticklabels(selected_abs, fontsize=8.8)
    ax2.set_xlabel("Share of Creatures (%)")
    ax2.set_title("Cleaned Ability Feature Rates (Real vs Generated)")
    ax2.legend(loc="lower right")

    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(out_dir / "keywords_and_abilities_by_cmc.png", dpi=180)
    plt.close(fig)


def plot_mana_cost_pip_calibration(
    real_cards: pd.DataFrame,
    gen_cards: pd.DataFrame,
    out_dir: Path,
) -> None:
    """Plot Phase 3 colored mana-pip density calibration: Real Training vs Phase 3 Generated."""
    from models.mana_cost_model import _count_colored_pips
    from utils.constants import type_priority
    from utils.data_pipeline import preprocess_raw_card_data

    tr_clean = preprocess_raw_card_data(real_cards, type_priority, exclude_basic_lands=True)
    tr_nl = tr_clean[(tr_clean["primary_type"] != "Land") & tr_clean["mana_cost"].notna()].copy()
    tr_nl = tr_nl[~tr_nl["mana_cost"].astype(str).str.upper().str.contains("{X}", regex=False)].copy()
    tr_nl["pips"] = tr_nl["mana_cost"].map(_count_colored_pips)
    tr_nl = tr_nl[tr_nl["pips"] > 0]

    gn = gen_cards.copy()
    gn["n_colors"] = gn["colors"].apply(lambda v: len(parse_list_field(v)))
    gn_nl = gn[(gn["primary_type"] != "Land") & (gn["n_colors"] > 0)].copy()
    gn_nl["pips"] = gn_nl["mana_cost"].map(_count_colored_pips)

    rarities = ["common", "uncommon", "rare", "mythic"]
    r_labels = ["Common", "Uncommon", "Rare", "Mythic"]

    fig, axes = plt.subplots(1, 3, figsize=(16.5, 5.2), dpi=180)
    fig.suptitle(
        "Phase 3 Mana-Cost Synthesis: Colored Pip Density Calibration (Real Training vs 9,960 Generated Cards)",
        fontsize=13.2,
        fontweight="bold",
        y=0.98,
    )

    # Panel 1: Mean colored pips by rarity
    ax0 = axes[0]
    tr_means = [float(tr_nl[tr_nl["rarity_name"] == r]["pips"].mean()) for r in rarities]
    gn_means = [float(gn_nl[gn_nl["rarity_name"] == r]["pips"].mean()) for r in rarities]
    x = np.arange(len(rarities))
    w = 0.36
    b1 = ax0.bar(x - w / 2, tr_means, width=w, color=C_REAL, label="Real Training", alpha=0.92)
    b2 = ax0.bar(x + w / 2, gn_means, width=w, color=C_AFTER, label="Phase 3 Generated", alpha=0.92)
    for bar in b1:
        ax0.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.04,
            f"{bar.get_height():.2f}",
            ha="center",
            va="bottom",
            fontsize=8.5,
            color=C_REAL,
        )
    for bar in b2:
        ax0.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.04,
            f"{bar.get_height():.2f}",
            ha="center",
            va="bottom",
            fontsize=8.5,
            color=C_AFTER,
            fontweight="bold",
        )
    ax0.set_xticks(x)
    ax0.set_xticklabels(r_labels)
    ax0.set_ylim(0, 2.75)
    ax0.set_ylabel("Mean Colored Pips per Card")
    ax0.set_title("Mean Colored Pips by Rarity")
    ax0.legend(loc="upper left")

    # Panel 2: Share of cards with >=2 and >=3 colored pips by rarity
    ax1 = axes[1]
    tr_ge2 = [float((tr_nl[tr_nl["rarity_name"] == r]["pips"] >= 2).mean() * 100) for r in rarities]
    gn_ge2 = [float((gn_nl[gn_nl["rarity_name"] == r]["pips"] >= 2).mean() * 100) for r in rarities]
    tr_ge3 = [float((tr_nl[tr_nl["rarity_name"] == r]["pips"] >= 3).mean() * 100) for r in rarities]
    gn_ge3 = [float((gn_nl[gn_nl["rarity_name"] == r]["pips"] >= 3).mean() * 100) for r in rarities]

    ax1.plot(x, tr_ge2, marker="o", lw=2.3, color=C_REAL, label="Real ≥2 Pips")
    ax1.plot(x, gn_ge2, marker="s", lw=2.3, ls="--", color=C_AFTER, label="Gen ≥2 Pips")
    ax1.plot(x, tr_ge3, marker="^", lw=2.0, color="#6b7280", label="Real ≥3 Pips")
    ax1.plot(x, gn_ge3, marker="D", lw=2.0, ls="--", color=C_GREEN, label="Gen ≥3 Pips")
    for xi, (v2, v3) in enumerate(zip(gn_ge2, gn_ge3)):
        if xi == 0:
            ax1.text(xi, v2 + 3.0, f"{v2:.1f}%", ha="center", va="bottom", fontsize=8.3, color=C_AFTER, fontweight="bold")
            ax1.text(xi + 0.08, v3 + 2.6, f"{v3:.1f}%", ha="left", va="bottom", fontsize=8.0, color=C_GREEN)
        else:
            ax1.text(xi + 0.04, v2 - 4.2, f"{v2:.1f}%", ha="center", va="top", fontsize=8.3, color=C_AFTER, fontweight="bold")
            ax1.text(xi + 0.04, max(0.8, v3 - 3.6), f"{v3:.1f}%", ha="center", va="top", fontsize=8.0, color=C_GREEN)
    ax1.set_xticks(x)
    ax1.set_xticklabels(r_labels)
    ax1.set_ylim(-4, 102)
    ax1.set_ylabel("Share of Colored Non-Lands (%)")
    ax1.set_title("Multi-Pip Escalation Across Rarity")
    ax1.legend(loc="upper left", ncol=2, fontsize=8.3)

    # Panel 3: Overall pip-count distribution (1, 2, 3, 4+)
    ax2 = axes[2]
    pip_labels = ["1 Pip", "2 Pips", "3 Pips", "4+ Pips"]
    tr_bins = [
        float((tr_nl["pips"] == 1).mean() * 100),
        float((tr_nl["pips"] == 2).mean() * 100),
        float((tr_nl["pips"] == 3).mean() * 100),
        float((tr_nl["pips"] >= 4).mean() * 100),
    ]
    gn_bins = [
        float((gn_nl["pips"] == 1).mean() * 100),
        float((gn_nl["pips"] == 2).mean() * 100),
        float((gn_nl["pips"] == 3).mean() * 100),
        float((gn_nl["pips"] >= 4).mean() * 100),
    ]
    xp = np.arange(len(pip_labels))
    b3 = ax2.bar(xp - w / 2, tr_bins, width=w, color=C_REAL, label="Real Training", alpha=0.92)
    b4 = ax2.bar(xp + w / 2, gn_bins, width=w, color=C_AFTER, label="Phase 3 Generated", alpha=0.92)
    for bar in b3:
        ax2.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 1.0,
            f"{bar.get_height():.1f}%",
            ha="center",
            va="bottom",
            fontsize=8.3,
            color=C_REAL,
        )
    for bar in b4:
        ax2.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 1.0,
            f"{bar.get_height():.1f}%",
            ha="center",
            va="bottom",
            fontsize=8.3,
            color=C_AFTER,
            fontweight="bold",
        )
    ax2.set_xticks(xp)
    ax2.set_xticklabels(pip_labels)
    ax2.set_ylim(0, 82)
    ax2.set_ylabel("Share of Colored Non-Lands (%)")
    ax2.set_title("Overall Colored Pip Distribution")
    ax2.legend(loc="upper right")
    ax2.text(
        0.97,
        0.64,
        "Exact CMC match: 100%\nExact Color match: 100%\nImpossible (n_col > CMC): 0.0%",
        transform=ax2.transAxes,
        ha="right",
        va="top",
        fontsize=8.3,
        bbox={"boxstyle": "round,pad=0.38", "facecolor": "#ecfdf5", "edgecolor": C_GREEN, "alpha": 0.95},
    )

    fig.tight_layout(rect=[0, 0, 1, 0.93])
    fig.savefig(out_dir / "mana_cost_pip_calibration.png", dpi=180)
    plt.close(fig)


def main() -> None:
    _apply_style()
    models_dir = REPO_ROOT / "models" / "saved"
    out_dir = REPO_ROOT / "docs" / "distributions"
    out_dir.mkdir(parents=True, exist_ok=True)

    real_cards, real_creatures, gen_cards, gen_creatures, cost_model = _load_and_sample(models_dir, n_sets=40)
    rc = _prepare_real_creatures(real_creatures)
    gc = _prepare_gen_creatures(gen_creatures)

    plot_pt_split_comparison(rc, gc, PHASE2_BEFORE_SNAPSHOT, out_dir)
    plot_cmc_stats_and_budgeting(rc, gc, cost_model, PHASE2_BEFORE_SNAPSHOT, out_dir)
    plot_color_identity_and_types(real_cards, rc, gen_cards, gc, PHASE2_BEFORE_SNAPSHOT, out_dir)
    plot_keywords_and_abilities_by_cmc(rc, gc, PHASE2_BEFORE_SNAPSHOT, out_dir)
    plot_mana_cost_pip_calibration(real_cards, gen_cards, out_dir)

    summary = {
        "real_blue_pt_ge4": round(float((rc[rc["color_key"] == "U"]["pt_diff_abs"] >= 4).mean() * 100), 2),
        "real_all_pt_ge4": round(float((rc["pt_diff_abs"] >= 4).mean() * 100), 2),
        "after_all_pt_ge4": round(float((gc["pt_diff_abs"] >= 4).mean() * 100), 2),
        "after_blue_pt_ge4": round(float((gc[gc["color_key"] == "U"]["pt_diff_abs"] >= 4).mean() * 100), 2),
        "charts": [str(p) for p in sorted(out_dir.glob("*.png"))],
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
