# Milk Collection Reconciliation (November 2026)

Reconciliation of village collection centre summaries (`Centre_Summaries`) against plant dock receipts (`Plant_Receipts`) for November 2026 in Google Sheets.

## Methodology
1. **Deduplication:** Removed 9 duplicate rows in `Centre_Summaries` using `(centre_code, collection_date, shift)`, keeping **840 unique records** (841 rows including header).
2. **Aggregation:** Pivoted `litres` by `centre_code` in `Reconciliation` (**1,979,093.7 L** total).
3. **Mass Conversion:** Applied a **1.03** density factor (`Centre_kg = SUM of litres * 1.03`).
4. **Variance Analysis:** Mapped `Plant_Receipts` `weight_kg` by `centre_code` via `SUMIF`, then calculated `Diff_kg` and `Diff_%`.

## Summary Results
- **Centre_kg (Total):** 2,038,466.511 kg
- **Plant_kg (Total):** 2,030,484.5 kg
- **Net Variance:** -7,982.011 kg (**-0.39%**)
- **Largest Shortfall:** `C07` (-2,678.221 kg / -2.61%)
- **Positive Variances:** `C12` (+1.33%), `C13` (+1.19%), `C14` (+1.15%)

## Deliverables
- Google Sheets reconciliation workbook (`Task 2: Milk Collection Reconciliation`)
- Summary export: `reports/reconciliation_summary_nov2026.csv`

## Verification Summary (Nov 2026)
- Total Centre Mass: 4,076,933.02 kg
- Total Plant Mass: 4,060,969.00 kg
- Net Variance: -15,964.02 kg (-0.39%)
- Notable outlier: Centre C07 (-2,678.221 kg, -2.61%)
