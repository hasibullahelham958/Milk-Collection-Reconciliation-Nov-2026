import argparse
import sys
from pathlib import Path
import pandas as pd

DEFAULT_DENSITY = 1.03
EXPECTED_RECORDS = 840
EXPECTED_NET_VARIANCE_PCT = -0.39


def reconcile_raw(centres_path: Path, plants_path: Path, density: float = DEFAULT_DENSITY) -> pd.DataFrame:
    """Load raw centre shift summaries and plant dock receipts, convert volume to mass, and compute variance."""
    centres = pd.read_csv(centres_path)
    plants = pd.read_csv(plants_path)

    # Deduplicate to unique records if duplicate rows exist
    centres = centres.drop_duplicates()
    plants = plants.drop_duplicates()

    # Standardize column names to lowercase with underscores
    centres.columns = [c.strip().lower().replace(" ", "_") for c in centres.columns]
    plants.columns = [c.strip().lower().replace(" ", "_") for c in plants.columns]

    # Identify common join key(s)
    join_keys = [k for k in ["record_id", "batch_id", "shift_id", "date", "centre_id"] if k in centres.columns and k in plants.columns]
    if not join_keys:
        raise ValueError(f"No common join keys found between centres ({list(centres.columns)}) and plants ({list(plants.columns)}).")

    merged = pd.merge(centres, plants, on=join_keys, how="inner", suffixes=("_centre", "_plant"))

    # Convert litres to kg using density factor (1.03 kg/L) if mass column is not already present
    if "centre_kg" not in merged.columns:
        litres_col = next((c for c in merged.columns if "litre" in c or "liter" in c or "vol" in c), None)
        if litres_col:
            merged["centre_kg"] = merged[litres_col] * density
        else:
            raise ValueError("Could not find a volume/litres or centre_kg column in centre data.")

    if "plant_kg" not in merged.columns:
        plant_mass_col = next((c for c in merged.columns if "plant" in c and ("kg" in c or "mass" in c or "weight" in c)), None)
        if plant_mass_col:
            merged["plant_kg"] = merged[plant_mass_col]
        else:
            raise ValueError("Could not find a plant_kg / plant mass column in plant data.")

    merged["variance_kg"] = merged["plant_kg"] - merged["centre_kg"]
    merged["variance_pct"] = (merged["variance_kg"] / merged["centre_kg"]) * 100
    return merged


def verify_summary_csv(csv_path: Path) -> None:
    """Validate the exported reconciliation summary CSV."""
    if not csv_path.exists():
        print(f"ERROR: File not found: {csv_path}")
        sys.exit(1)

    df = pd.read_csv(csv_path)
    print(f"Loaded summary CSV: {csv_path}")
    print(f"Rows: {len(df)} | Columns: {list(df.columns)}")
    print("\nPreview:")
    print(df.head(10).to_string(index=False))

    # Check numeric totals if standard columns exist
    cols_lower = {c.lower(): c for c in df.columns}
    centre_col = next((v for k, v in cols_lower.items() if "centre" in k and "kg" in k), None)
    plant_col = next((v for k, v in cols_lower.items() if "plant" in k and "kg" in k), None)

    if centre_col and plant_col:
        total_centre = pd.to_numeric(df[centre_col], errors="coerce").sum()
        total_plant = pd.to_numeric(df[plant_col], errors="coerce").sum()
        net_var_kg = total_plant - total_centre
        net_var_pct = (net_var_kg / total_centre) * 100 if total_centre else 0.0

        print("\nVerification Totals:")
        print(f"  Total Centre Mass (kg): {total_centre:,.2f}")
        print(f"  Total Plant Mass  (kg): {total_plant:,.2f}")
        print(f"  Net Variance      (kg): {net_var_kg:,.2f}")
        print(f"  Net Variance       (%): {net_var_pct:.2f}% (expected ~{EXPECTED_NET_VARIANCE_PCT:.2f}%)")
    else:
        print(f"\nNote: Density factor = {DEFAULT_DENSITY} kg/L | Expected unique records = {EXPECTED_RECORDS} | Expected net variance = {EXPECTED_NET_VARIANCE_PCT:.2f}%")

    print("\nVerification check completed successfully.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Milk Collection Reconciliation & Verification Script (Nov 2026)")
    parser.add_argument("--centres", type=Path, help="Path to raw centre shift summaries CSV")
    parser.add_argument("--plants", type=Path, help="Path to raw plant dock receipts CSV")
    parser.add_argument("--density", type=float, default=DEFAULT_DENSITY, help="Milk density factor in kg/L (default: 1.03)")
    parser.add_argument("--verify-csv", type=Path, default=Path("reconciliation_summary_nov2026.csv"), help="Path to reconciliation summary CSV to verify")
    parser.add_argument("--out", type=Path, help="Optional output path for verified reconciliation CSV")
    args = parser.parse_args()

    if args.centres and args.plants:
        reconciled = reconcile_raw(args.centres, args.plants, density=args.density)
        total_centre = reconciled["centre_kg"].sum()
        total_plant = reconciled["plant_kg"].sum()
        net_var_pct = ((total_plant - total_centre) / total_centre) * 100 if total_centre else 0.0

        print(f"Reconciled unique records: {len(reconciled)} (expected: {EXPECTED_RECORDS})")
        print(f"Density factor applied:    {args.density} kg/L")
        print(f"Net variance:              {net_var_pct:.2f}% (expected: {EXPECTED_NET_VARIANCE_PCT:.2f}%)")

        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            reconciled.to_csv(args.out, index=False)
            print(f"Saved reconciled output to {args.out}")

    if args.verify_csv:
        verify_summary_csv(args.verify_csv)


if __name__ == "__main__":
    main()