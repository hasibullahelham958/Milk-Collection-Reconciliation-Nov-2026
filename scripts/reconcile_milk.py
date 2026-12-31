from __future__ import annotations

import argparse
from pathlib import Path
import pandas as pd

DENSITY_FACTOR = 1.03
THRESHOLD_PCT = 1.0  # +/-1% threshold for flagging outliers


def load_and_reconcile(
    centres_path: Path,
    plants_path: Path,
    density: float = DENSITY_FACTOR,
    threshold_pct: float = THRESHOLD_PCT,
) -> pd.DataFrame:
    centres = pd.read_csv(centres_path)
    plants = pd.read_csv(plants_path)

    # Deduplicate centre summaries on composite key
    dedup_keys = ["centre_code", "collection_date", "shift"]
    missing_keys = [k for k in dedup_keys if k not in centres.columns]
    if missing_keys:
        raise ValueError(f"Missing deduplication columns in centre summaries: {missing_keys}")

    raw_count = len(centres)
    centres_unique = centres.drop_duplicates(subset=dedup_keys, keep="first").copy()
    removed_dupes = raw_count - len(centres_unique)

    # Aggregate litres by centre_code and convert to mass
    centre_agg = (
        centres_unique.groupby("centre_code", as_index=False)["litres"]
        .sum()
        .rename(columns={"litres": "sum_of_litres"})
    )
    centre_agg["centre_kg"] = centre_agg["sum_of_litres"] * density

    # Aggregate plant receipts weight_kg by centre_code
    plant_col = "weight_kg" if "weight_kg" in plants.columns else "net_weight_kg"
    if plant_col not in plants.columns:
        raise ValueError("Could not find weight_kg column in plant receipts.")

    plant_agg = (
        plants.groupby("centre_code", as_index=False)[plant_col]
        .sum()
        .rename(columns={plant_col: "plant_kg"})
    )

    # Merge and compute variances
    recon = pd.merge(centre_agg, plant_agg, on="centre_code", how="outer").fillna(0.0)
    recon = recon.sort_values("centre_code").reset_index(drop=True)

    recon["diff_kg"] = recon["plant_kg"] - recon["centre_kg"]
    recon["diff_pct"] = recon.apply(
        lambda r: (r["diff_kg"] / r["centre_kg"]) * 100.0 if r["centre_kg"] != 0 else 0.0,
        axis=1,
    )

    def flag_status(pct: float) -> str:
        if pct < -threshold_pct:
            return "OUTLIER_SHORTFALL"
        if pct > threshold_pct:
            return "OUTLIER_SURPLUS"
        return "WITHIN_TOLERANCE"

    recon["status"] = recon["diff_pct"].apply(flag_status)

    # Append Grand Total row
    total_litres = recon["sum_of_litres"].sum()
    total_centre_kg = recon["centre_kg"].sum()
    total_plant_kg = recon["plant_kg"].sum()
    total_diff_kg = total_plant_kg - total_centre_kg
    total_diff_pct = (total_diff_kg / total_centre_kg) * 100.0 if total_centre_kg != 0 else 0.0

    grand_total = pd.DataFrame(
        [
            {
                "centre_code": "Grand Total",
                "sum_of_litres": round(total_litres, 3),
                "centre_kg": round(total_centre_kg, 3),
                "plant_kg": round(total_plant_kg, 3),
                "diff_kg": round(total_diff_kg, 3),
                "diff_pct": round(total_diff_pct, 2),
                "status": "SUMMARY",
            }
        ]
    )

    print(f"Centre rows: {raw_count} -> {len(centres_unique)} (removed {removed_dupes} duplicates)")
    return pd.concat([recon, grand_total], ignore_index=True)


def verify_against_existing_summary(computed: pd.DataFrame, summary_path: Path, tol: float = 0.05) -> None:
    existing = pd.read_csv(summary_path)
    # Normalize column names if exported directly from Google Sheets
    rename_map = {
        "SUM of litres": "sum_of_litres",
        "Centre_kg": "centre_kg",
        "Plant_kg": "plant_kg",
        "Diff_kg": "diff_kg",
    }
    existing = existing.rename(columns=rename_map)

    if "centre_code" not in existing.columns or "plant_kg" not in existing.columns:
        print("Skipping CSV comparison: expected columns not found in summary CSV.")
        return

    merged = pd.merge(
        computed[["centre_code", "centre_kg", "plant_kg", "diff_kg"]],
        existing[["centre_code", "centre_kg", "plant_kg", "diff_kg"]],
        on="centre_code",
        suffixes=("_py", "_sheet"),
        how="inner",
    )

    max_diff = 0.0
    for col in ("centre_kg", "plant_kg", "diff_kg"):
        delta = (merged[f"{col}_py"] - merged[f"{col}_sheet"]).abs().max()
        max_diff = max(max_diff, float(delta))
        print(f"Max |{col} diff| vs existing CSV: {delta:.4f}")

    if max_diff > tol:
        raise AssertionError(f"Discrepancy exceeds tolerance ({tol}): {max_diff}")
    print("Verification PASSED within tolerance.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Reconcile Nov 2026 milk collection data.")
    parser.add_argument("--centres", type=Path, default=Path("data/raw/centre_shift_summaries_nov2026.csv"))
    parser.add_argument("--plants", type=Path, default=Path("data/raw/plant_dock_receipts_nov2026.csv"))
    parser.add_argument("--output", type=Path, default=Path("reports/reconciliation_verified_nov2026.csv"))
    parser.add_argument("--verify-csv", type=Path, default=Path("reconciliation_summary_nov2026.csv"))
    parser.add_argument("--density", type=float, default=DENSITY_FACTOR)
    parser.add_argument("--threshold-pct", type=float, default=THRESHOLD_PCT)
    args = parser.parse_args()

    result = load_and_reconcile(args.centres, args.plants, args.density, args.threshold_pct)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(args.output, index=False)
    print(f"Saved reconciliation output to: {args.output}")

    if args.verify_csv.exists():
        verify_against_existing_summary(result, args.verify_csv)


if __name__ == "__main__":
    main()
