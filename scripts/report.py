"""Generate the decision chart and print paired summaries from a study CSV."""

import csv
from argparse import ArgumentParser
from collections import Counter
from math import ceil
from pathlib import Path
from statistics import median

from scripts.study import PENALTIES


def total(rows, key):
    return sum(int(r[key]) for r in rows)


def summary(rows):
    times = sorted(float(r["policy_ms"]) for r in rows)
    gaps = [float(r["gap_pct"]) for r in rows if r["gap_pct"]]
    return {
        **{
            k: total(rows, k)
            for k in (
                "size",
                "late_jobs",
                "tardiness",
                "weighted",
                "changes",
                "shifts",
                "switches",
                "sim_late",
                "sim_tardiness",
            )
        },
        "mae": round(total(rows, "abs_error") / total(rows, "duration_n"), 3),
        "median_ms": round(median(times), 3),
        "p95_ms": round(times[ceil(0.95 * len(times)) - 1], 3),
        "status": dict(Counter(r["status"] for r in rows)),
        "max_gap_pct": max(gaps, default=None),
    }


def chart(data):
    series = []
    for n in PENALTIES:
        rows = [r for r in data if r["policy"] == "cost" and int(r["penalty"]) == n]
        series.append((n, total(rows, "changes"), total(rows, "weighted")))
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 440" role="img" aria-label="Tổng thay đổi và trễ có trọng số theo mức phạt">',
        '<rect width="960" height="440" rx="18" fill="#f4f7fc"/>',
        '<g font-family="Arial,sans-serif" font-size="16" fill="#152036">',
        '<text x="36" y="48" font-size="24" font-weight="bold">Độ ổn định và mức trễ theo phí thay đổi</text>',
        '<text x="36" y="85">Phạt</text><text x="157" y="85" fill="#3056dc">Công đoạn đổi máy hoặc giờ</text>',
        '<text x="555" y="85" fill="#067766">Phút trễ có trọng số</text>',
    ]
    for i, (penalty, changes, weighted) in enumerate(series):
        y = 130 + 54 * i
        svg.append(f'<text x="36" y="{y}">{penalty}</text>')
        for index, x, value, color in [(1, 157, changes, "#4465ec"), (2, 555, weighted, "#088976")]:
            width = 286 * value / max(1, max(point[index] for point in series))
            svg.append(
                f'<rect x="{x}" y="{y - 17}" width="{width:.2f}" height="22" rx="4" fill="{color}"/>'
            )
            svg.append(f'<text x="{x + width + 10:.2f}" y="{y}">{value}</text>')
    svg.append(
        '<text x="36" y="404" fill="#59667c">Mỗi cột có thang riêng, tính từ 0. Dữ liệu mô phỏng, cùng lịch gốc cho mọi mức phạt.</text></g></svg>'
    )
    return "\n".join(svg) + "\n"


def main():
    parser = ArgumentParser()
    parser.add_argument("csv", type=Path)
    parser.add_argument("--chart", type=Path, default=Path("tradeoff.svg"))
    args = parser.parse_args()
    with args.csv.open(encoding="utf8") as fp:
        data = list(csv.DictReader(fp))
    for name in ("edd", "spt", "repair", "cost", "late_jobs"):
        rows = [r for r in data if r["policy"] == name and r["penalty"] == "15"]
        print(name, summary(rows))
    args.chart.write_text(chart(data), encoding="utf8")


if __name__ == "__main__":
    main()
