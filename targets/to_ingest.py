"""Convert targets/targets.csv into the ingest input format (ingredient, dose_form, ob_ingredient, ob_df_route)."""
import csv
import sys

rows = list(csv.DictReader(open(sys.argv[1])))
w = csv.writer(open(sys.argv[2], "w", newline=""))
w.writerow(["target_id", "ingredient", "dose_form", "ob_ingredient", "ob_df_route"])
for r in rows:
    ing = r["rxnorm_in_name"].strip()
    if ";" in ing:  # combinations: RxNorm MIN-style name, e.g. "amoxicillin / clavulanate"
        ing = " / ".join(p.strip() for p in ing.split(";"))
    scdf = r["rxnorm_scdf_name"].strip()
    df = scdf[len(ing):].strip() if scdf.lower().startswith(ing.lower()) else scdf
    w.writerow([r["target_id"], ing, df, r["ob_ingredient"], r["ob_df_route"]])
