# SPDX-License-Identifier: MIT
# Author: Abu Samet Ibna Haque
"""Offline poultry batch audit: FCR, mortality, cost and record-quality checks.

This tool only does arithmetic on the farmer's own CSV records. It gives no
veterinary advice, names no medicine or dose, and ships no vaccination
schedule: medicine withdrawal days and next-vaccine dates are read from the
farmer's own rows (as given by their vet or hatchery) and only compared
against the recorded sale date. All warning thresholds are operator
settings, not industry or veterinary standards.
"""
from __future__ import annotations

import csv
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path


def _num(value: str | None, default: float = 0.0) -> float:
    if value is None or str(value).strip() == "":
        return default
    return float(str(value).strip().replace(",", ""))


def _int(value: str | None, default: int = 0) -> int:
    return int(round(_num(value, float(default))))


def _date(value: str | None) -> date | None:
    if value is None or str(value).strip() == "":
        return None
    return date.fromisoformat(str(value).strip())


@dataclass
class Batch:
    batch_id: str
    bird_type: str
    placed_date: date | None
    placed_count: int
    chick_cost_total: float = 0.0
    other_cost_total: float = 0.0
    feed_stock_kg: float = 0.0
    closing_count: int | None = None
    sale_date: date | None = None
    sale_count: int = 0
    sale_weight_kg: float = 0.0
    sale_price_per_kg: float = 0.0
    egg_price_each: float = 0.0


@dataclass
class DayRow:
    batch_id: str
    day: date
    feed_kg: float = 0.0
    feed_cost: float = 0.0
    dead: int = 0
    culled: int = 0
    eggs_collected: int = 0
    eggs_broken: int = 0
    avg_weight_kg: float | None = None
    medicine_name: str = ""
    medicine_last_dose: date | None = None
    withdrawal_days: int | None = None
    next_vaccine_due: date | None = None


@dataclass
class BatchResult:
    batch: Batch
    days_recorded: int = 0
    missing_dates: list[str] = field(default_factory=list)
    duplicate_dates: list[str] = field(default_factory=list)
    rows_before_placement: int = 0
    total_feed_kg: float = 0.0
    total_feed_cost: float = 0.0
    dead: int = 0
    culled: int = 0
    eggs_collected: int = 0
    eggs_broken: int = 0
    spike_days: list[str] = field(default_factory=list)
    last_avg_weight_kg: float | None = None
    flags: list[str] = field(default_factory=list)

    @property
    def mortality_pct(self) -> float:
        if not self.batch.placed_count:
            return 0.0
        return 100.0 * (self.dead + self.culled) / self.batch.placed_count

    @property
    def expected_closing(self) -> int:
        return self.batch.placed_count - self.dead - self.culled - self.batch.sale_count

    @property
    def total_cost(self) -> float:
        return self.batch.chick_cost_total + self.batch.other_cost_total + self.total_feed_cost

    @property
    def fcr(self) -> float | None:
        if self.batch.sale_weight_kg > 0:
            return self.total_feed_kg / self.batch.sale_weight_kg
        return None

    @property
    def cost_per_kg(self) -> float | None:
        if self.batch.sale_weight_kg > 0:
            return self.total_cost / self.batch.sale_weight_kg
        return None

    @property
    def saleable_eggs(self) -> int:
        return max(0, self.eggs_collected - self.eggs_broken)

    @property
    def cost_per_egg(self) -> float | None:
        if self.saleable_eggs > 0:
            return self.total_cost / self.saleable_eggs
        return None

    @property
    def profit(self) -> float | None:
        revenue = 0.0
        seen = False
        if self.batch.sale_weight_kg > 0 and self.batch.sale_price_per_kg > 0:
            revenue += self.batch.sale_weight_kg * self.batch.sale_price_per_kg
            seen = True
        if self.saleable_eggs > 0 and self.batch.egg_price_each > 0:
            revenue += self.saleable_eggs * self.batch.egg_price_each
            seen = True
        return revenue - self.total_cost if seen else None

    @property
    def verdict(self) -> str:
        critical = {"SALE_BEFORE_WITHDRAWAL_END", "BIRDS_BALANCE_MISMATCH",
                    "NEGATIVE_BIRDS_BALANCE", "MORTALITY_OVER_LIMIT"}
        if critical & set(self.flags):
            return "CRITICAL"
        return "WATCH" if self.flags else "OK"


def load_batches(path: str | Path) -> list[Batch]:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    batches = []
    for r in rows:
        closing = str(r.get("closing_count") or "").strip()
        batches.append(Batch(
            batch_id=str(r["batch_id"]).strip(),
            bird_type=str(r.get("bird_type") or "other").strip().lower(),
            placed_date=_date(r.get("placed_date")),
            placed_count=_int(r.get("placed_count")),
            chick_cost_total=_num(r.get("chick_cost_total")),
            other_cost_total=_num(r.get("other_cost_total")),
            feed_stock_kg=_num(r.get("feed_stock_kg")),
            closing_count=int(float(closing)) if closing else None,
            sale_date=_date(r.get("sale_date")),
            sale_count=_int(r.get("sale_count")),
            sale_weight_kg=_num(r.get("sale_weight_kg")),
            sale_price_per_kg=_num(r.get("sale_price_per_kg")),
            egg_price_each=_num(r.get("egg_price_each")),
        ))
    return batches


def load_daily(path: str | Path) -> list[DayRow]:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    out = []
    for r in rows:
        weight = str(r.get("avg_weight_kg") or "").strip()
        withdrawal = str(r.get("withdrawal_days") or "").strip()
        out.append(DayRow(
            batch_id=str(r["batch_id"]).strip(),
            day=_date(r.get("date")),  # type: ignore[arg-type]
            feed_kg=_num(r.get("feed_kg")),
            feed_cost=_num(r.get("feed_cost")),
            dead=_int(r.get("dead")),
            culled=_int(r.get("culled")),
            eggs_collected=_int(r.get("eggs_collected")),
            eggs_broken=_int(r.get("eggs_broken")),
            avg_weight_kg=float(weight) if weight else None,
            medicine_name=str(r.get("medicine_name") or "").strip(),
            medicine_last_dose=_date(r.get("medicine_last_dose_date")),
            withdrawal_days=int(float(withdrawal)) if withdrawal else None,
            next_vaccine_due=_date(r.get("next_vaccine_due")),
        ))
    return [r for r in out if r.day is not None]


def audit(batches: list[Batch], daily: list[DayRow], as_of: date,
          mortality_warn_pct: float = 5.0, mortality_limit_pct: float = 10.0,
          spike_min_birds: int = 5, spike_pct: float = 1.0,
          feed_stock_warn_days: float = 3.0) -> list[BatchResult]:
    by_batch: dict[str, list[DayRow]] = defaultdict(list)
    for row in daily:
        by_batch[row.batch_id].append(row)

    results = []
    for batch in batches:
        rows = sorted(by_batch.get(batch.batch_id, []), key=lambda r: r.day)
        res = BatchResult(batch=batch, days_recorded=len(rows))
        seen: dict[date, int] = defaultdict(int)
        for r in rows:
            seen[r.day] += 1
        res.duplicate_dates = sorted(d.isoformat() for d, n in seen.items() if n > 1)
        if rows:
            present = set(seen)
            cursor, last = min(present), max(present)
            while cursor <= last:
                if cursor not in present:
                    res.missing_dates.append(cursor.isoformat())
                cursor += timedelta(days=1)
        spike_floor = max(spike_min_birds, spike_pct / 100.0 * batch.placed_count)
        for r in rows:
            if batch.placed_date and r.day < batch.placed_date:
                res.rows_before_placement += 1
            res.total_feed_kg += r.feed_kg
            res.total_feed_cost += r.feed_cost
            res.dead += r.dead
            res.culled += r.culled
            res.eggs_collected += r.eggs_collected
            res.eggs_broken += r.eggs_broken
            if r.dead + r.culled >= spike_floor and (r.dead + r.culled) > 0:
                res.spike_days.append(r.day.isoformat())
            if r.avg_weight_kg is not None:
                res.last_avg_weight_kg = r.avg_weight_kg
            if r.medicine_last_dose and r.withdrawal_days is not None:
                end = r.medicine_last_dose + timedelta(days=r.withdrawal_days)
                if batch.sale_date and batch.sale_date < end:
                    res.flags.append("SALE_BEFORE_WITHDRAWAL_END")
                elif not batch.sale_date and end > as_of:
                    res.flags.append("WITHDRAWAL_ACTIVE")
            if r.next_vaccine_due and r.next_vaccine_due < as_of and not batch.sale_date:
                res.flags.append("VACCINE_DUE_PASSED")
        if res.missing_dates:
            res.flags.append("MISSING_DAILY_ROWS")
        if res.duplicate_dates:
            res.flags.append("DUPLICATE_DAILY_ROWS")
        if res.rows_before_placement:
            res.flags.append("ROWS_BEFORE_PLACEMENT")
        if res.spike_days:
            res.flags.append("MORTALITY_SPIKE_DAY")
        if res.mortality_pct > mortality_limit_pct:
            res.flags.append("MORTALITY_OVER_LIMIT")
        elif res.mortality_pct > mortality_warn_pct:
            res.flags.append("MORTALITY_OVER_WARN")
        if res.expected_closing < 0:
            res.flags.append("NEGATIVE_BIRDS_BALANCE")
        elif batch.closing_count is not None and batch.closing_count != res.expected_closing:
            res.flags.append("BIRDS_BALANCE_MISMATCH")
        if res.eggs_broken > res.eggs_collected:
            res.flags.append("BROKEN_EXCEEDS_COLLECTED")
        if batch.feed_stock_kg > 0 and rows and not batch.sale_date:
            recent = rows[-7:]
            avg_daily = sum(r.feed_kg for r in recent) / len(recent)
            if avg_daily > 0 and batch.feed_stock_kg / avg_daily < feed_stock_warn_days:
                res.flags.append("FEED_STOCK_LOW")
        if batch.sale_count and not batch.sale_weight_kg:
            res.flags.append("SALE_WEIGHT_MISSING")
        res.flags = sorted(set(res.flags))
        results.append(res)
    return results



def feed_stock_days(res: BatchResult, daily: list[DayRow]) -> float | None:
    rows = sorted((r for r in daily if r.batch_id == res.batch.batch_id),
                  key=lambda r: r.day)[-7:]
    if not rows or res.batch.feed_stock_kg <= 0:
        return None
    avg = sum(r.feed_kg for r in rows) / len(rows)
    return res.batch.feed_stock_kg / avg if avg > 0 else None


def hen_day_pct(res: BatchResult, daily: list[DayRow]) -> float | None:
    rows = sorted((r for r in daily if r.batch_id == res.batch.batch_id),
                  key=lambda r: r.day)
    alive = res.batch.placed_count
    bird_days = eggs = 0
    for r in rows:
        if alive > 0:
            bird_days += alive
            eggs += r.eggs_collected
        alive -= r.dead + r.culled
    if bird_days == 0 or eggs == 0:
        return None
    return 100.0 * eggs / bird_days
