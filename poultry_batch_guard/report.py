# SPDX-License-Identifier: MIT
# Author: Abu Samet Ibna Haque
"""Text / JSON / CSV rendering for poultry-batch-guard results."""
from __future__ import annotations

import csv
import io
import json

from .core import BatchResult, DayRow, feed_stock_days, hen_day_pct

LABELS = {
    "en": {"title": "Poultry batch audit", "verdict": "verdict", "mortality": "mortality",
           "feed": "feed kg", "cost": "total cost Tk", "flags": "flags", "none": "none"},
    "bn": {"title": "পোল্ট্রি ব্যাচ অডিট", "verdict": "রায়", "mortality": "মৃত্যুহার",
           "feed": "খাবার কেজি", "cost": "মোট খরচ টাকা", "flags": "সতর্কতা", "none": "নেই"},
}


def _round(value, digits=2):
    return None if value is None else round(value, digits)


def to_dict(res: BatchResult, daily: list[DayRow]) -> dict:
    b = res.batch
    return {
        "batch_id": b.batch_id, "bird_type": b.bird_type, "verdict": res.verdict,
        "placed_count": b.placed_count, "days_recorded": res.days_recorded,
        "missing_dates": res.missing_dates, "duplicate_dates": res.duplicate_dates,
        "dead": res.dead, "culled": res.culled,
        "mortality_pct": _round(res.mortality_pct),
        "spike_days": res.spike_days,
        "expected_closing": res.expected_closing, "closing_count": b.closing_count,
        "total_feed_kg": _round(res.total_feed_kg),
        "feed_cost_tk": _round(res.total_feed_cost),
        "total_cost_tk": _round(res.total_cost),
        "fcr": _round(res.fcr, 3), "cost_per_kg_tk": _round(res.cost_per_kg),
        "break_even_price_per_kg_tk": _round(res.cost_per_kg),
        "eggs_collected": res.eggs_collected, "eggs_broken": res.eggs_broken,
        "saleable_eggs": res.saleable_eggs, "cost_per_egg_tk": _round(res.cost_per_egg),
        "hen_day_pct": _round(hen_day_pct(res, daily)),
        "feed_stock_days": _round(feed_stock_days(res, daily), 1),
        "last_avg_weight_kg": res.last_avg_weight_kg,
        "profit_tk": _round(res.profit), "flags": res.flags,
    }


def render_text(results: list[BatchResult], daily: list[DayRow], lang: str = "en") -> str:
    lab = LABELS.get(lang, LABELS["en"])
    lines = [lab["title"]]
    for res in results:
        d = to_dict(res, daily)
        lines.append(
            f"{d['batch_id']} ({d['bird_type']}) {lab['verdict']}={d['verdict']} "
            f"{lab['mortality']}={d['mortality_pct']}% {lab['feed']}={d['total_feed_kg']} "
            f"FCR={d['fcr']} cost/kg Tk={d['cost_per_kg_tk']} "
            f"cost/egg Tk={d['cost_per_egg_tk']} hen-day%={d['hen_day_pct']} "
            f"{lab['cost']}={d['total_cost_tk']} profit Tk={d['profit_tk']} "
            f"{lab['flags']}={','.join(d['flags']) or lab['none']}")
    return "\n".join(lines)


def render_json(results: list[BatchResult], daily: list[DayRow]) -> str:
    return json.dumps([to_dict(r, daily) for r in results], indent=2, ensure_ascii=False)


def render_csv(results: list[BatchResult], daily: list[DayRow]) -> str:
    rows = [to_dict(r, daily) for r in results]
    if not rows:
        return ""
    flat = [{k: (",".join(v) if isinstance(v, list) else v) for k, v in r.items()}
            for r in rows]
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(flat[0].keys()))
    writer.writeheader()
    writer.writerows(flat)
    return buf.getvalue().strip()
