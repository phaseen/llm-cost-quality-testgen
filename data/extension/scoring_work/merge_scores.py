"""Merge per-file JSON scores into each folder's score_sheet.csv and write a summary.

Reads only scoring_work/results/*.json and the score_sheet.csv files. Never reads KEY files.
Medium BRD: the gold file lists 12 requirement areas although it says "denominator = 11";
coverage is computed over the 12 listed areas so it cannot exceed 100%.
"""
import csv
import json
import shutil
from pathlib import Path

EXT = Path(__file__).resolve().parent.parent
RESULTS = EXT / "scoring_work" / "results"
FOLDERS = {
    "scoring_original_hard": RESULTS,
    "scoring_uncapped": RESULTS,
    "scoring_open": RESULTS,
    "scoring_original_easy_medium_web": EXT / "scoring_work" / "results_web",
}
AREA_TOTAL = {"easy_contact_form": 8, "medium_password_reset": 12, "hard_checkout": 16}
EDGE_TOTAL = {"easy_contact_form": 4, "medium_password_reset": 7, "hard_checkout": 13}


def pct(num, den):
    return round(100.0 * num / den, 1) if den else 0.0


def main():
    summary = []
    for folder, results_dir in FOLDERS.items():
        sheet = EXT / folder / "score_sheet.csv"
        backup = sheet.with_name("score_sheet.blank_backup.csv")
        if not backup.exists():
            shutil.copy(sheet, backup)
        with sheet.open(newline="") as f:
            reader = csv.DictReader(f)
            fields = reader.fieldnames
            rows = list(reader)
        for row in rows:
            res_path = results_dir / f"{row['blind_id']}.json"
            if not res_path.exists():
                print(f"missing result: {row['blind_id']}")
                continue
            r = json.loads(res_path.read_text())
            brd = row["brd"]
            assert r["brd"] == brd, f"brd mismatch for {row['blind_id']}"
            areas_total = AREA_TOTAL[brd]
            edges_total = EDGE_TOTAL[brd]
            covered = sum(1 for a in r["areas"].values() if a["covered"])
            edge_ids = [k for k, v in r["edges"].items() if v["found"]]
            notes = []
            if r.get("title_only"):
                notes.append("title-only output (no numbered steps)")
            if r.get("truncated"):
                notes.append("output truncated")
            missed = [k for k, a in r["areas"].items() if not a["covered"]]
            if missed:
                notes.append("areas missed: " + ",".join(missed))
            for bad in r.get("incorrect_cases", []):
                notes.append(f"incorrect {bad['id']}: {bad['reason']}")
            if r.get("notes"):
                notes.append(r["notes"])
            row.update({
                "req_areas_total": areas_total,
                "req_areas_covered": covered,
                "mapped_cases": r["mapped_cases"],
                "correct_cases": r["correct_cases"],
                "edge_cases_total": edges_total,
                "edge_cases_found": len(edge_ids),
                "edge_ids_found": ";".join(edge_ids),
                "notes": " | ".join(notes),
            })
            cov = pct(covered, areas_total)
            cor = pct(r["correct_cases"], r["mapped_cases"])
            edg = pct(len(edge_ids), edges_total)
            summary.append({
                "folder": folder, "blind_id": row["blind_id"], "brd": brd,
                "coverage_pct": cov, "correctness_pct": cor, "edge_pct": edg,
                "composite_pct": round((cov + cor + edg) / 3, 1),
                "truncated": r.get("truncated", False),
                "title_only": r.get("title_only", False),
                "candidate_gold_additions": " | ".join(r.get("candidate_gold_additions", [])),
            })
        with sheet.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
    out = EXT / "scoring_work" / "scores_summary.csv"
    with out.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary[0].keys()))
        writer.writeheader()
        writer.writerows(summary)
    print(f"wrote {len(summary)} rows to {out}")


if __name__ == "__main__":
    main()
