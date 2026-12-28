# SPDX-License-Identifier: MIT
from datetime import date

from poultry_batch_guard.cli import main
from poultry_batch_guard.core import Batch, DayRow, audit, hen_day_pct
from poultry_batch_guard.report import render_csv, render_json, render_text

AS_OF = date(2026, 12, 28)


def broiler(**kw):
    base = dict(batch_id="B1", bird_type="broiler", placed_date=date(2026, 11, 20),
                placed_count=500, chick_cost_total=30000, other_cost_total=8000,
                closing_count=0, sale_date=date(2026, 12, 24), sale_count=480,
                sale_weight_kg=816, sale_price_per_kg=175)
    base.update(kw)
    return Batch(**base)


def day(d, **kw):
    return DayRow(batch_id="B1", day=d, **kw)


def test_fcr_and_cost_per_kg():
    rows = [day(date(2026, 12, 1), feed_kg=1400, feed_cost=100800, dead=18, culled=2)]
    r = audit([broiler()], rows, AS_OF)[0]
    assert round(r.fcr, 3) == 1.716
    assert r.mortality_pct == 4.0
    assert round(r.cost_per_kg, 2) == round((30000 + 8000 + 100800) / 816, 2)
    assert r.profit > 0


def test_missing_and_duplicate_dates():
    rows = [day(date(2026, 12, 1)), day(date(2026, 12, 1)), day(date(2026, 12, 3))]
    r = audit([broiler()], rows, AS_OF)[0]
    assert r.missing_dates == ["2026-12-02"]
    assert r.duplicate_dates == ["2026-12-01"]
    assert "MISSING_DAILY_ROWS" in r.flags


def test_balance_mismatch_is_critical():
    rows = [day(date(2026, 12, 1), dead=5)]
    r = audit([broiler(closing_count=10)], rows, AS_OF)[0]
    assert "BIRDS_BALANCE_MISMATCH" in r.flags and r.verdict == "CRITICAL"


def test_negative_balance():
    rows = [day(date(2026, 12, 1), dead=30)]
    r = audit([broiler()], rows, AS_OF)[0]
    assert "NEGATIVE_BIRDS_BALANCE" in r.flags


def test_sale_before_withdrawal_end():
    rows = [day(date(2026, 12, 20), medicine_name="vet-prescribed item",
                medicine_last_dose=date(2026, 12, 20), withdrawal_days=7)]
    r = audit([broiler()], rows, AS_OF)[0]
    assert "SALE_BEFORE_WITHDRAWAL_END" in r.flags and r.verdict == "CRITICAL"


def test_withdrawal_active_when_unsold():
    rows = [day(date(2026, 12, 26), medicine_last_dose=date(2026, 12, 26),
                withdrawal_days=5)]
    r = audit([broiler(sale_date=None, sale_count=0, closing_count=None)], rows, AS_OF)[0]
    assert "WITHDRAWAL_ACTIVE" in r.flags


def test_mortality_spike_and_limit():
    rows = [day(date(2026, 12, 1), dead=60)]
    r = audit([broiler()], rows, AS_OF)[0]
    assert "MORTALITY_SPIKE_DAY" in r.flags
    assert "MORTALITY_OVER_LIMIT" in r.flags


def test_vaccine_due_passed_uses_farmer_date_only():
    rows = [day(date(2026, 12, 1), next_vaccine_due=date(2026, 12, 10))]
    r = audit([broiler(sale_date=None, sale_count=0, closing_count=None)], rows, AS_OF)[0]
    assert "VACCINE_DUE_PASSED" in r.flags


def test_feed_stock_low():
    rows = [day(date(2026, 12, 20 + i), feed_kg=40) for i in range(7)]
    r = audit([broiler(sale_date=None, sale_count=0, closing_count=None,
                       feed_stock_kg=50)], rows, AS_OF)[0]
    assert "FEED_STOCK_LOW" in r.flags


def test_layer_hen_day_and_cost_per_egg():
    batch = Batch(batch_id="L1", bird_type="layer", placed_date=date(2026, 9, 1),
                  placed_count=100, chick_cost_total=1000, egg_price_each=13)
    rows = [DayRow(batch_id="L1", day=date(2026, 12, 20 + i), feed_kg=11,
                   feed_cost=770, eggs_collected=80, eggs_broken=2) for i in range(7)]
    r = audit([batch], rows, AS_OF)[0]
    assert hen_day_pct(r, rows) == 80.0
    assert r.saleable_eggs == 546
    assert r.cost_per_egg is not None and r.profit is not None


def test_broken_exceeds_collected():
    rows = [day(date(2026, 12, 1), eggs_collected=5, eggs_broken=9)]
    r = audit([broiler()], rows, AS_OF)[0]
    assert "BROKEN_EXCEEDS_COLLECTED" in r.flags


def test_rows_before_placement():
    r = audit([broiler()], [day(date(2026, 11, 1))], AS_OF)[0]
    assert "ROWS_BEFORE_PLACEMENT" in r.flags


def test_reports_and_cli(tmp_path, capsys):
    batches = tmp_path / "b.csv"
    daily = tmp_path / "d.csv"
    batches.write_text("batch_id,bird_type,placed_date,placed_count\nB1,broiler,2026-11-20,10\n")
    daily.write_text("batch_id,date,feed_kg,feed_cost,dead\nB1,2026-12-01,5,360,0\n")
    assert main(["audit", "--batches", str(batches), "--daily", str(daily),
                 "--as-of", "2026-12-28"]) == 0
    assert "B1" in capsys.readouterr().out
    results = audit([broiler()], [day(date(2026, 12, 1), feed_kg=10)], AS_OF)
    assert "B1" in render_text(results, [])
    assert "পোল্ট্রি" in render_text(results, [], "bn")
    assert '"batch_id": "B1"' in render_json(results, [])
    assert render_csv(results, []).splitlines()[0].startswith("batch_id")
