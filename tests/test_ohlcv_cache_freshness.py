"""The OHLCV cache: one file per symbol, fresh only on the day it was written.

A current-day request also refetches past a TTL, so a run started before the
day's bar was final is not served that snapshot all day (#1150). Keying the file
by symbol rather than by day keeps the cache from growing a file per symbol per
day (#1330).
"""
from __future__ import annotations

import os
from types import SimpleNamespace

import pandas as pd
import pytest

from tradingagents.dataflows.vendors.yahoo import ohlcv

NOW = pd.Timestamp("2026-07-18 12:00")
STALE = ohlcv.OHLCV_CACHE_TTL_SECONDS + 60


def _stamp(path, ts):
    """Set ``path``'s mtime to the wall-clock ``ts``, read back in local time as
    the cache does. A naive ``pd.Timestamp.timestamp()`` would be taken as UTC."""
    t = ts.to_pydatetime().timestamp()
    os.utime(path, (t, t))


def _write(tmp_path, name="AAPL-YFin-data.csv", age_seconds=0.0, last_date="2026-07-17"):
    f = tmp_path / name
    pd.DataFrame({"Date": [last_date], "Close": [100.0]}).to_csv(f, index=False)
    _stamp(f, NOW - pd.Timedelta(seconds=age_seconds))
    return f


def _load(tmp_path, monkeypatch, curr_date, download):
    monkeypatch.setattr(ohlcv, "get_config", lambda: {"data_cache_dir": str(tmp_path)})
    monkeypatch.setattr(ohlcv.pd.Timestamp, "today", staticmethod(lambda: NOW))
    monkeypatch.setattr(ohlcv.yf, "Ticker", lambda symbol: SimpleNamespace(history=download))
    return ohlcv.load_ohlcv("AAPL", curr_date)


def _fail_download(*a, **k):
    raise AssertionError("fresh cache must not refetch")


@pytest.mark.unit
def test_current_day_cache_past_ttl_is_not_fresh(tmp_path):
    # Today's bar missing or still in progress: row inspection can't tell, so the TTL governs.
    assert ohlcv._cache_is_fresh(_write(tmp_path, age_seconds=STALE), NOW.normalize(), NOW) is False
    f = _write(tmp_path, age_seconds=STALE, last_date="2026-07-18")
    assert ohlcv._cache_is_fresh(f, NOW.normalize(), NOW) is False


@pytest.mark.unit
def test_recent_cache_is_fresh(tmp_path):
    # Written moments ago: don't hammer the vendor (weekend/holiday guard).
    assert ohlcv._cache_is_fresh(_write(tmp_path), NOW.normalize(), NOW) is True


@pytest.mark.unit
def test_historical_request_uses_todays_cache_past_the_ttl(tmp_path):
    f = _write(tmp_path, age_seconds=STALE, last_date="2026-04-30")
    assert ohlcv._cache_is_fresh(f, pd.Timestamp("2026-05-01"), NOW) is True


@pytest.mark.unit
def test_a_download_from_an_earlier_day_is_not_fresh(tmp_path):
    f = _write(tmp_path, age_seconds=13 * 3600)  # yesterday 23:00
    assert ohlcv._cache_is_fresh(f, pd.Timestamp("2026-05-01"), NOW) is False


@pytest.mark.unit
def test_load_ohlcv_refetches_stale_same_day_cache(tmp_path, monkeypatch):
    """End-to-end: the freshness check is wired into load_ohlcv's cache branch."""
    _write(tmp_path, age_seconds=STALE)
    calls = []

    def _fake_download(*a, **k):
        calls.append(1)
        return pd.DataFrame(
            {"Date": pd.to_datetime(["2026-07-17", "2026-07-18"]), "Close": [100.0, 222.0]}
        ).set_index("Date")

    out = _load(tmp_path, monkeypatch, "2026-07-18", _fake_download)
    assert calls, "stale same-day cache must trigger a refetch"
    assert 222.0 in out["Close"].values, "refreshed close must reach the caller"


@pytest.mark.unit
def test_load_ohlcv_reuses_fresh_same_day_cache(tmp_path, monkeypatch):
    _write(tmp_path, last_date="2026-07-18")
    _load(tmp_path, monkeypatch, "2026-07-18", _fail_download)


@pytest.mark.unit
def test_one_cache_file_per_symbol_across_days(tmp_path, monkeypatch):
    """A later day's download replaces the symbol's file instead of adding one (#1330)."""
    monkeypatch.setattr(ohlcv, "get_config", lambda: {"data_cache_dir": str(tmp_path)})
    frame = pd.DataFrame({"Date": pd.to_datetime(["2026-07-16", "2026-07-17"]), "Close": [1.0, 2.0]})
    downloads = []
    monkeypatch.setattr(ohlcv.yf, "Ticker", lambda symbol: SimpleNamespace(
        history=lambda *a, **k: downloads.append(1) or frame.set_index("Date")))

    for day in ("2026-07-18 10:00", "2026-07-19 10:00", "2026-07-20 10:00"):
        now = pd.Timestamp(day)
        monkeypatch.setattr(ohlcv.pd.Timestamp, "today", staticmethod(lambda now=now: now))
        ohlcv.load_ohlcv("AAPL", "2026-07-17")
        written = list(tmp_path.glob("AAPL-*.csv"))
        _stamp(written[0], now)

    assert len(downloads) == 3, "each new day refetches"
    assert [p.name for p in tmp_path.iterdir()] == ["AAPL-YFin-data.csv"]


@pytest.mark.unit
def test_an_old_analysis_date_gets_the_years_before_it(tmp_path, monkeypatch):
    """The download reached back five years from today, so a run dated near that
    edge had almost no history behind it, and one beyond it had none."""
    asked = []

    def history(start, end, **kwargs):
        asked.append(start)
        days = pd.bdate_range(start, "2020-06-30")
        return pd.DataFrame({"Close": 1.0}, index=pd.DatetimeIndex(days, name="Date"))

    out = _load(tmp_path, monkeypatch, "2020-06-30", history)
    assert asked == ["2015-01-01"]
    assert len(out) > 1000 and out["Date"].max() == pd.Timestamp("2020-06-30")
    _stamp(tmp_path / "AAPL-YFin-data-from-2015.csv", NOW)
    ohlcv.load_ohlcv("AAPL", "2020-06-15")
    assert len(asked) == 1, "dates of one year share a download"


@pytest.mark.unit
def test_a_recent_date_does_not_read_an_old_dates_file_or_replace_it(tmp_path, monkeypatch):
    _write(tmp_path, last_date="2026-07-18")
    _write(tmp_path, name="AAPL-YFin-data-from-2015.csv", last_date="2020-06-30")
    assert _load(tmp_path, monkeypatch, "2026-07-18", _fail_download)["Date"].max() == pd.Timestamp("2026-07-18")
    assert ohlcv.load_ohlcv("AAPL", "2020-06-30")["Date"].max() == pd.Timestamp("2020-06-30")


@pytest.mark.unit
@pytest.mark.parametrize("zone", ["UTC", "Asia/Tokyo", "America/New_York", "America/Los_Angeles"])
@pytest.mark.parametrize("written, asked, reused", [
    ("2026-12-29T15:30", "2026-12-29T21:30", False),    # written in the session, asked after it
    ("2026-12-30T00:05", "2026-12-30T02:30", False),    # the evening in New York, a row still missing
    ("2026-12-30T06:00", "2026-12-30T06:30", True),     # written once New York's day was over
])
def test_a_download_made_before_the_market_day_ended_expires(tmp_path, monkeypatch, zone, written, asked, reused):
    """Wherever the host's own midnight falls: a server ahead of New York kept the
    unfinished day's prices until its next one."""
    import time

    monkeypatch.setenv("TZ", zone)
    time.tzset()
    try:
        f = tmp_path / "f.csv"
        f.write_text("x")
        stamp = pd.Timestamp(written, tz="UTC").timestamp()
        os.utime(f, (stamp, stamp))
        now = pd.Timestamp.fromtimestamp(pd.Timestamp(asked, tz="UTC").timestamp())
        same_host_day = pd.Timestamp.fromtimestamp(stamp).date() == now.date()
        assert ohlcv._cache_is_fresh(f, pd.Timestamp("2026-12-29"), now) is (reused and same_host_day)
    finally:
        monkeypatch.undo()
        time.tzset()


@pytest.mark.unit
def test_a_run_dated_ahead_of_the_host_gets_its_own_days_prices(tmp_path, monkeypatch):
    """Late in the evening west of New York the market's date is already tomorrow."""
    asked = []

    def history(start, end, **kwargs):
        asked.append(end)
        return pd.DataFrame({"Close": [1.0]}, index=pd.DatetimeIndex(["2026-07-19"], name="Date"))

    _load(tmp_path, monkeypatch, "2026-07-19", history)     # NOW is the 18th
    assert asked == ["2026-07-20"]


@pytest.mark.unit
def test_two_years_of_prices_stand_behind_any_date(tmp_path, monkeypatch):
    starts = []

    def history(start, end, **kwargs):
        starts.append(start)
        return pd.DataFrame({"Close": 1.0}, index=pd.DatetimeIndex(pd.bdate_range(start, "2026-07-17"), name="Date"))

    for day in ("2022-07-18", "2023-07-17", "2023-07-19"):
        _load(tmp_path, monkeypatch, day, history)
        assert (pd.Timestamp(day) - pd.Timestamp(starts[-1])).days >= 730
