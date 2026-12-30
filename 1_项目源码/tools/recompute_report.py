"""独立复算：不调用Agent，不导入评分实现，只依照JSON公开规则。"""
import json
import sys
import unicodedata
from pathlib import Path


def main(path):
    report = json.loads(Path(path).read_text(encoding="utf-8"))
    norm = lambda s: unicodedata.normalize("NFKC", s).casefold()
    text = norm(report["evaluated_text"])
    hits = sum(any(norm(alias) in text for alias in row["aliases"]) for row in report["keyword_results"])
    total = len(report["keyword_results"])
    rate = hits / total if total else 0
    if (hits, total, rate) != (report["hit_count"], report["total_count"], report["rate"]):
        raise SystemExit("FAIL: report does not match independently recomputed score")
    print(json.dumps({"hit_count": hits, "total_count": total, "rate": rate, "verified": True}, indent=2))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python tools/recompute_report.py outputs/RUN_ID/ats_report.json")
    main(sys.argv[1])
