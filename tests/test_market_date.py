"""One "today" for the whole app: the US market's date.

The server runs on UTC, so from 7 pm in New York its own date is already
tomorrow. A run started in a US evening for that day then read as a past run,
and live-only data (profile, statements, insider trades, prediction markets) was
withheld from it.
"""

from datetime import UTC, datetime, timedelta

import pytest

from tradingagents.dataflows import date_window
from tradingagents.graph import trading_graph


@pytest.fixture
def at(monkeypatch):
    def _at(text):
        now = datetime.fromisoformat(text).replace(tzinfo=UTC)
        monkeypatch.setattr(date_window, "_now", lambda: now)
        return now
    return _at


@pytest.mark.unit
@pytest.mark.parametrize("utc, market_day", [
    ("2026-12-30T00:30", "2026-12-29"),   # 7:30 pm in New York
    ("2026-12-30T04:59", "2026-12-29"),
    ("2026-12-30T05:00", "2026-12-30"),   # midnight in New York, winter time
    ("2026-07-02T03:59", "2026-07-01"),
    ("2026-07-02T04:00", "2026-07-02"),   # midnight in New York, summer time
])
def test_today_is_the_market_date(at, utc, market_day):
    at(utc)
    assert date_window.get_current_date() == market_day


@pytest.mark.unit
def test_an_evening_run_for_the_same_day_keeps_its_live_data(at):
    at("2026-12-30T00:30")
    assert not date_window.is_historical("2026-12-29")
    assert date_window.withhold_live_profile("2026-12-29", "NVDA") is None
    assert date_window.withhold_undated_statements("2026-12-29", "NVDA", "Cash Flow") is None
    assert date_window.withhold_undisclosed_trades("2026-12-29", "NVDA") is None


@pytest.mark.unit
def test_the_day_before_is_still_a_past_run(at):
    at("2026-12-30T00:30")
    assert date_window.is_historical("2026-12-28")
    at("2026-12-30T05:00")
    assert date_window.is_historical("2026-12-29")


@pytest.mark.unit
def test_an_evening_run_reads_the_evenings_news_and_undated_items(at):
    now = at("2026-12-30T00:30")
    day = datetime(2026, 12, 29)
    assert date_window.in_window(None, day, day)
    assert date_window.in_window(now - timedelta(minutes=5), day, day)
    assert not date_window.in_window(now + timedelta(hours=1), day, day)


@pytest.mark.unit
def test_a_past_window_still_ends_at_its_own_midnight(at):
    now = at("2026-12-30T00:30")
    day = datetime(2026, 12, 28)
    assert not date_window.in_window(None, day, day)
    assert not date_window.in_window(now - timedelta(minutes=5), day, day)
    assert not date_window.in_window(datetime(2026, 12, 29, tzinfo=UTC), day, day)


@pytest.mark.unit
def test_a_run_may_be_dated_today_where_it_runs(at, monkeypatch):
    """A machine ahead of New York reaches its own today first."""
    at("2026-12-30T00:30")
    monkeypatch.setattr(date_window, "_local_date", lambda: "2026-12-30")
    assert trading_graph._validate_trade_date("2026-12-30") == "2026-12-30"
    assert date_window.coverage_gap([], "2026-12-30", "2026-12-30", "Feed", "items") is None
    with pytest.raises(ValueError, match="future"):
        trading_graph._validate_trade_date("2026-12-31")


@pytest.mark.unit
def test_a_run_may_be_dated_the_market_day_when_the_machine_is_behind_it(at, monkeypatch):
    at("2026-12-30T05:30")
    monkeypatch.setattr(date_window, "_local_date", lambda: "2026-12-29")   # Los Angeles
    assert trading_graph._validate_trade_date("2026-12-30") == "2026-12-30"


@pytest.mark.unit
def test_the_command_line_offers_and_accepts_the_market_date(at, monkeypatch):
    from cli import prompts, selections

    at("2026-12-30T00:30")
    monkeypatch.setattr(date_window, "_local_date", lambda: "2026-12-29")
    offered = []
    monkeypatch.setattr(selections.typer, "prompt", lambda text, default: offered.append(default) or default)
    assert selections.get_analysis_date() == "2026-12-29"
    assert offered == ["2026-12-29"]
    with pytest.raises(ValueError, match="future"):
        prompts.parse_analysis_date("2026-12-30")
