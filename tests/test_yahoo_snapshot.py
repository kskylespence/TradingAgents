"""Tests for the deterministic market-data verification snapshot (#830/#881)."""

from __future__ import annotations

import pandas as pd
import pytest

import tradingagents.dataflows.vendors.yahoo.snapshot as validator
from tradingagents.dataflows.errors import NoMarketDataError


def _sample_ohlcv() -> pd.DataFrame:
    dates = pd.bdate_range("2026-04-01", "2026-05-20")
    closes = [100 + i for i in range(len(dates))]
    return pd.DataFrame({
        "Date": dates,
        "Open": [c - 0.5 for c in closes],
        "High": [c + 1.0 for c in closes],
        "Low": [c - 1.0 for c in closes],
        "Close": closes,
        "Volume": [1_000_000 + i for i in range(len(dates))],
    })


@pytest.mark.unit
class TestVerifiedSnapshot:
    def test_excludes_future_rows(self, monkeypatch):
        data = pd.concat([
            _sample_ohlcv(),
            pd.DataFrame({"Date": [pd.Timestamp("2026-06-01")], "Open": [999.0],
                          "High": [999.0], "Low": [999.0], "Close": [999.0], "Volume": [999]}),
        ], ignore_index=True)
        monkeypatch.setattr(validator, "load_ohlcv", lambda s, d, fill_gaps=True: data)

        snap = validator.build_verified_market_snapshot("COF", "2026-05-13")
        assert "Verified market data snapshot for COF" in snap
        assert "Requested analysis date: 2026-05-13" in snap
        assert "Latest trading row used: 2026-05-13" in snap
        assert "999.00" not in snap          # future row excluded
        assert "boll_lb" in snap             # indicators present

    def test_uses_previous_trading_day_when_date_is_weekend(self, monkeypatch):
        monkeypatch.setattr(validator, "load_ohlcv", lambda s, d, fill_gaps=True: _sample_ohlcv())
        # 2026-05-16 is a Saturday; latest row should be Fri 2026-05-15
        snap = validator.build_verified_market_snapshot("COF", "2026-05-16")
        assert "Latest trading row used: 2026-05-15" in snap
        assert "Recent verified closes" in snap

    def test_raises_when_no_rows_on_or_before_date(self, monkeypatch):
        monkeypatch.setattr(validator, "load_ohlcv", lambda s, d, fill_gaps=True: _sample_ohlcv())
        with pytest.raises(NoMarketDataError):
            validator.build_verified_market_snapshot("COF", "2020-01-01")

    def test_raises_on_empty_data(self, monkeypatch):
        monkeypatch.setattr(validator, "load_ohlcv", lambda s, d, fill_gaps=True: pd.DataFrame())
        with pytest.raises(NoMarketDataError):
            validator.build_verified_market_snapshot("COF", "2026-05-13")

    def test_look_back_window_capped_at_30(self, monkeypatch):
        monkeypatch.setattr(validator, "load_ohlcv", lambda s, d, fill_gaps=True: _sample_ohlcv())
        snap = validator.build_verified_market_snapshot("COF", "2026-05-20", look_back_days=999)
        # last-N closes table has at most 30 data rows
        close_rows = [ln for ln in snap.splitlines() if ln.startswith("| 2026-")]
        assert 0 < len(close_rows) <= 30


@pytest.mark.unit
class TestTool:
    def test_tool_delegates_to_builder(self, monkeypatch):
        from tradingagents.agents.tools import get_verified_market_snapshot
        monkeypatch.setattr(validator, "load_ohlcv", lambda s, d, fill_gaps=True: _sample_ohlcv())
        out = get_verified_market_snapshot.invoke(
            {"symbol": "COF", "curr_date": "2026-05-20"}
        )
        assert "Verified market data snapshot for COF" in out


@pytest.mark.unit
class TestPricesKeepTheirDigits:
    """A price prints with its significant digits: a sub-cent coin is not 0.00, a rate keeps its pips."""

    @pytest.mark.parametrize("value, text", [
        (0.00000503123456, "0.00000503123"),
        (1.123456, "1.12346"),
        (763.960022, "763.96"),
        (81074.1875, "81074.19"),
        (100.0, "100.00"),
        (-0.0012345678, "-0.00123457"),
        (0.0, "0.00"),
    ])
    def test_price_text(self, value, text):
        from tradingagents.dataflows.vendors.yahoo.common import price_text
        assert price_text(value) == text

    def test_the_snapshot_shows_a_sub_cent_close(self, monkeypatch):
        data = _sample_ohlcv()
        for col in ("Open", "High", "Low", "Close"):
            data[col] = data[col] * 0.0000001
        monkeypatch.setattr(validator, "load_ohlcv", lambda s, d, fill_gaps=True: data)
        text = validator.build_verified_market_snapshot("SHIB-USD", "2026-05-20")
        assert "| Close | 0.0000135 |" in text and "| Close | 0.00 |" not in text

    def test_the_price_table_shows_a_sub_cent_close(self, monkeypatch):
        from tradingagents.dataflows.vendors.yahoo import market

        days = pd.bdate_range("2026-05-11", "2026-05-15")
        frame = pd.DataFrame({"Open": 0.00000501, "High": 0.00000512, "Low": 0.00000499,
                              "Close": 0.00000503, "Volume": 10**9}, index=days)

        class _Ticker:
            def __init__(self, symbol):
                pass

            def history(self, **kwargs):
                return frame

        monkeypatch.setattr(market.yf, "Ticker", _Ticker)
        text = market.get_YFin_data_online("SHIB-USD", "2026-05-11", "2026-05-15")
        assert "0.00000503" in text and ",0.0," not in text


def _sessions(count, end="2026-05-20"):
    days = pd.bdate_range(end=end, periods=count)
    closes = [100.0 + i % 7 for i in range(count)]
    return pd.DataFrame({"Date": days, "Open": closes, "High": [c + 1 for c in closes],
                         "Low": [c - 1 for c in closes], "Close": closes, "Volume": 1_000_000})


@pytest.mark.unit
class TestAveragesNeedTheirFullWindow:
    """A 200-day average of 60 days is not a 200-day average, so it is not printed as one."""

    def test_the_snapshot_says_what_is_missing(self, monkeypatch):
        monkeypatch.setattr(validator, "load_ohlcv", lambda s, d, fill_gaps=True: _sessions(60))
        snap = validator.build_verified_market_snapshot("NEW", "2026-05-20")
        assert "| close_200_sma | N/A (needs 200 sessions, has 60) |" in snap
        assert "| close_50_sma | 10" in snap

    def test_the_snapshot_prints_a_full_window(self, monkeypatch):
        monkeypatch.setattr(validator, "load_ohlcv", lambda s, d, fill_gaps=True: _sessions(200))
        assert "| close_200_sma | 10" in validator.build_verified_market_snapshot("OLD", "2026-05-20")

    def test_the_indicator_table_starts_when_the_window_is_full(self, monkeypatch):
        from tradingagents.dataflows.vendors.yahoo import market

        monkeypatch.setattr(market, "load_ohlcv", lambda s, d, fill_gaps=True: _sessions(51))
        table = market.get_stock_stats_indicators_window("NEW", "close_50_sma", "2026-05-20", 5)
        assert "2026-05-20: 10" in table and "2026-05-19: 10" in table
        assert "2026-05-18: N/A (needs 50 sessions, has 49)" in table

    def test_the_day_by_day_reading_follows_the_same_rule(self, monkeypatch):
        from tradingagents.dataflows.vendors.yahoo import market

        monkeypatch.setattr(market, "load_ohlcv", lambda s, d, fill_gaps=True: _sessions(60))
        assert market.get_stockstats_indicator("NEW", "close_200_sma", "2026-05-20") == \
            "N/A (needs 200 sessions, has 60)"

    def test_every_indicator_offered_states_its_window(self):
        from tradingagents.dataflows.vendors.yahoo.ohlcv import SESSIONS_NEEDED

        assert set(validator.DEFAULT_SNAPSHOT_INDICATORS) <= set(SESSIONS_NEEDED)


@pytest.mark.unit
class TestARowWithoutAClose:
    """Yahoo lists a session before it has its prices; the empty row is not a price."""

    def _table(self, monkeypatch, closes):
        from tradingagents.dataflows.vendors.yahoo import common, market

        days = pd.bdate_range("2026-05-11", periods=len(closes))
        frame = pd.DataFrame({"Open": closes, "High": closes, "Low": closes, "Close": closes,
                              "Volume": 5}, index=days)

        class _Ticker:
            def __init__(self, symbol):
                pass

            def history(self, **kwargs):
                return frame

        monkeypatch.setattr(market.yf, "Ticker", _Ticker)
        monkeypatch.setattr(common, "vendor_reachable", lambda url: True)
        return market.get_YFin_data_online("AAPL", "2026-05-11", "2026-05-15")

    def test_it_is_left_out_and_named(self, monkeypatch):
        text = self._table(monkeypatch, [10.0, 11.0, None])
        assert "# Total records: 2" in text
        assert "# No closing price reported, row left out: 2026-05-13" in text
        assert not any(line.startswith("2026-05-13") for line in text.splitlines())

    def test_a_full_table_says_nothing_about_it(self, monkeypatch):
        assert "left out" not in self._table(monkeypatch, [10.0, 11.0])

    def test_only_empty_rows_are_no_data(self, monkeypatch):
        with pytest.raises(NoMarketDataError):
            self._table(monkeypatch, [None, None])


@pytest.mark.unit
class TestIndicatorText:
    def test_the_money_flow_index_is_on_the_scale_its_text_uses(self, monkeypatch):
        """The library gives 0 to 1, and the advice below it says over 80 is overbought."""
        from tradingagents.dataflows.vendors.yahoo import market

        rising = _sessions(30).assign(**{c: [100.0 + i for i in range(30)] for c in ("Open", "High", "Low", "Close")})
        monkeypatch.setattr(market, "load_ohlcv", lambda s, d, fill_gaps=True: rising)
        assert "2026-05-20: 100.0\n" in market.get_stock_stats_indicators_window("UP", "mfi", "2026-05-20", 3)
        assert market.get_stockstats_indicator("UP", "mfi", "2026-05-20") == "100.0"

    def test_a_date_without_a_price_is_not_called_a_holiday(self, monkeypatch):
        from tradingagents.dataflows.vendors.yahoo import market

        rows = _sessions(60)
        monkeypatch.setattr(market, "load_ohlcv", lambda s, d, fill_gaps=True: rows[rows["Date"] != "2026-05-19"])
        table = market.get_stock_stats_indicators_window("X", "rsi", "2026-05-20", 2)
        assert "2026-05-19: N/A: No closing price for this date (weekend, holiday or not reported)" in table
