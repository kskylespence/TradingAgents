"""A symbol Yahoo does not know is reported as that, and an outage as an outage.

yfinance raises the same error, a missing time zone, for a mistyped ticker, a
delisted one, and a real one whose lookup failed. These tests fake Yahoo's HTTP
answers, below yfinance, because what matters is what yfinance makes of them.
"""

import itertools
import json

import pandas as pd
import pytest
import yfinance as yf
from curl_cffi.requests import Response
from yfinance import cache
from yfinance.data import YfData
from yfinance.exceptions import YFRateLimitError

from tradingagents.dataflows import router
from tradingagents.dataflows.config import set_config
from tradingagents.dataflows.errors import NoMarketDataError, VendorUnavailableError
from tradingagents.dataflows.vendors.yahoo import common, fundamentals, market, ohlcv
from tradingagents.memory import settlement
from tradingagents.memory.log import TradingMemoryLog

START, DAY = "2026-09-10", "2026-09-18"

# yfinance keeps a symbol's first chart answer for the life of the process, so
# each test asks about a symbol of its own.
_numbers = itertools.count()

NOT_FOUND = (404, {"chart": {"result": None, "error": {
    "code": "Not Found", "description": "No data found, symbol may be delisted"}}})
BROKEN = (500, {"chart": {"result": None, "error": {
    "code": "Internal Server Error", "description": "Service temporarily unavailable"}}})
# An error in the shape Yahoo's other endpoints use, with no "chart" in it.
REFUSED = (503, {"finance": {"result": None, "error": {"code": "Service Unavailable"}}})
NO_PRICES = (200, {"chart": {"result": [{"meta": {"exchangeTimezoneName": "America/New_York"},
                                         "indicators": {"quote": [{}]}}], "error": None}})
_BAR = int(pd.Timestamp("2026-09-17 09:30", tz="America/New_York").timestamp())
PRICES = (200, {"chart": {"error": None, "result": [{
    "meta": {"currency": "USD", "exchangeTimezoneName": "America/New_York", "instrumentType": "EQUITY",
             "dataGranularity": "1d", "validRanges": ["1d", "max"], "priceHint": 2, "gmtoffset": -14400,
             "regularMarketTime": _BAR},
    "timestamp": [_BAR],
    "indicators": {"quote": [{"open": [9.0], "high": [11.0], "low": [8.0], "close": [10.0], "volume": [100]}],
                   "adjclose": [{"adjclose": [10.0]}]}}]}})

# What Yahoo's quote and profile answer: nothing for a symbol that never was, and
# for a delisted one a stub without a time zone.
NEVER_LISTED = ([], (404, {"quoteSummary": {"result": None, "error": {"code": "Not Found"}}}))
DELISTED = ([{"symbol": "X", "quoteType": "EQUITY"}],
            (200, {"quoteSummary": {"result": [{"quoteType": {"symbol": "X"}}], "error": None}}))


def _response(url, status, body):
    response = Response()
    response.url, response.status_code = url, status
    response.content = (body if isinstance(body, str) else json.dumps(body)).encode()
    return response


@pytest.fixture
def yahoo(monkeypatch, tmp_path):
    """Serve Yahoo's answers: ``yahoo(charts, listing)`` returns a fresh symbol.

    ``charts`` are the chart endpoint's answers in turn, the last one repeating;
    an exception in it is raised. ``yahoo.answers`` is what is left of them, and
    ``yahoo.asked`` lists the symbols charted.
    """
    set_config({"data_cache_dir": str(tmp_path)})
    monkeypatch.setattr(common.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(common, "vendor_reachable", lambda url: True)

    def serve(charts, listing=NEVER_LISTED):
        serve.answers = charts = list(charts)
        quotes, profile = listing

        def request(self, url, *args, **kwargs):
            if "/v8/finance/chart/" in url:
                serve.asked.append(url.rsplit("/", 1)[1])
                answer = charts.pop(0) if len(charts) > 1 else charts[0]
                if isinstance(answer, Exception):
                    raise answer
                return _response(url, *answer)
            if "/v7/finance/quote" in url:
                return _response(url, 200, {"quoteResponse": {"result": quotes, "error": None}})
            if "/quoteSummary/" in url:
                return _response(url, *profile)
            raise AssertionError(f"unexpected request: {url}")

        monkeypatch.setattr(YfData, "_make_request", request)
        return f"ZZQ{next(_numbers)}"

    serve.asked = []
    return serve


PRICE_TOOLS = [
    pytest.param(lambda s: market.get_YFin_data_online(s, START, DAY), id="stock_data"),
    pytest.param(lambda s: ohlcv.load_ohlcv(s, DAY), id="indicators"),
    pytest.param(lambda s: market.get_closes(s, START, DAY), id="closes"),
]


@pytest.mark.unit
@pytest.mark.parametrize("listing", [pytest.param(NEVER_LISTED, id="never_listed"),
                                     pytest.param(DELISTED, id="delisted")])
@pytest.mark.parametrize("prices", PRICE_TOOLS)
def test_a_symbol_yahoo_has_no_chart_for_is_no_data(yahoo, prices, listing):
    # Four in one process: yfinance looks a missing time zone up elsewhere only twice.
    for _ in range(4):
        symbol = yahoo([NOT_FOUND], listing)
        with pytest.raises(NoMarketDataError, match=symbol):
            prices(symbol)


@pytest.mark.unit
@pytest.mark.parametrize("prices", PRICE_TOOLS)
@pytest.mark.parametrize("chart, error", [
    pytest.param(NOT_FOUND, NoMarketDataError, id="delisted_since"),
    pytest.param(BROKEN, VendorUnavailableError, id="outage"),
    pytest.param(REFUSED, VendorUnavailableError, id="outage_without_a_reason"),
])
def test_a_symbol_priced_before_is_judged_the_same_way(yahoo, prices, chart, error):
    """yfinance keeps a symbol's time zone on disk, and then fails differently."""
    symbol = yahoo([chart], DELISTED)
    cache.get_tz_cache().store(symbol, "America/New_York")

    with pytest.raises(error):
        prices(symbol)


@pytest.mark.unit
@pytest.mark.parametrize("zone_known, charts", [
    pytest.param(True, [REFUSED, PRICES], id="the_price_request_failed"),
    pytest.param(True, [REFUSED, REFUSED, PRICES], id="so_did_the_check"),
    pytest.param(False, [BROKEN, PRICES], id="the_time_zone_lookup_failed"),
])
@pytest.mark.parametrize("prices", PRICE_TOOLS)
def test_prices_are_had_once_yahoo_recovers(yahoo, prices, zone_known, charts):
    """yfinance keeps a failed answer in memory, and would give it again."""
    symbol = yahoo(charts)
    if zone_known:
        cache.get_tz_cache().store(symbol, "America/New_York")
    if charts[1] is REFUSED:
        with pytest.raises(VendorUnavailableError):
            prices(symbol)

    assert "10.0" in str(prices(symbol))


@pytest.mark.unit
@pytest.mark.parametrize("zone_known", [True, False])
@pytest.mark.parametrize("failure", [
    pytest.param((502, "<html>Bad Gateway</html>"), id="a_gateway_page"),
    pytest.param((200, "Will be right back"), id="yahoo_down_for_maintenance"),
    pytest.param(REFUSED, id="no_chart_in_the_answer"),
])
@pytest.mark.parametrize("prices", PRICE_TOOLS)
def test_no_failed_answer_outlives_the_outage(yahoo, prices, failure, zone_known):
    symbol = yahoo([failure])
    if zone_known:
        cache.get_tz_cache().store(symbol, "America/New_York")
    with pytest.raises(VendorUnavailableError):
        prices(symbol)

    yahoo.answers[:] = [PRICES]

    assert "10.0" in str(prices(symbol))


@pytest.mark.unit
def test_a_reason_from_yahoo_is_taken_without_asking_again(yahoo):
    symbol = yahoo([(400, {"chart": {"result": None, "error": {
        "code": "Bad Request", "description": "Data doesn't exist for startDate = 1, endDate = 2"}}})])
    cache.get_tz_cache().store(symbol, "America/New_York")

    assert market.get_closes(symbol, START, DAY).empty
    assert yahoo.asked == [symbol]


@pytest.mark.unit
def test_a_window_without_prices_is_empty_not_an_error(yahoo):
    """A decision whose window has not traded yet waits; it has not failed."""
    symbol = yahoo([NO_PRICES])
    cache.get_tz_cache().store(symbol, "America/New_York")

    assert market.get_closes(symbol, START, DAY).empty
    with pytest.raises(NoMarketDataError, match="no rows between"):
        market.get_YFin_data_online(symbol, START, DAY)


@pytest.mark.unit
@pytest.mark.parametrize("prices", PRICE_TOOLS)
def test_a_chart_request_that_yahoo_fails_is_an_outage(yahoo, prices):
    with pytest.raises(VendorUnavailableError):
        prices(yahoo([BROKEN]))


@pytest.mark.unit
@pytest.mark.parametrize("second", [
    pytest.param(BROKEN, id="yahoo_still_failing"),
    pytest.param(TimeoutError("read timed out"), id="the_second_request_fails"),
    pytest.param((404, "<html>Not Found</html>"), id="a_404_that_is_not_yahoos"),
    pytest.param((404, {"message": "no Route matched"}), id="a_json_404_that_is_not_yahoos"),
    pytest.param((404, BROKEN[1]), id="a_404_with_another_code"),
    pytest.param((500, NOT_FOUND[1]), id="not_found_without_the_404"),
])
def test_only_not_found_makes_a_symbol_unknown(yahoo, second):
    """The first answer had no time zone; the second did not say the symbol is unknown."""
    with pytest.raises(VendorUnavailableError):
        ohlcv.load_ohlcv(yahoo([BROKEN, second]), DAY)


@pytest.mark.unit
def test_a_rate_limit_on_the_second_request_is_retried(yahoo):
    with pytest.raises(NoMarketDataError):
        ohlcv.load_ohlcv(yahoo([NOT_FOUND, YFRateLimitError(), NOT_FOUND]), DAY)


@pytest.mark.unit
def test_a_rate_limit_that_lasts_is_reported_as_one(yahoo):
    with pytest.raises(VendorUnavailableError, match="rate limited"):
        ohlcv.load_ohlcv(yahoo([NOT_FOUND, YFRateLimitError()]), DAY)


@pytest.mark.unit
def test_the_agent_is_told_the_symbol_may_be_wrong(yahoo):
    symbol = yahoo([NOT_FOUND])

    out = router.route_to_vendor("get_stock_data", symbol, START, DAY)

    assert out.startswith("NO_DATA_AVAILABLE") and symbol in out, out


@pytest.mark.unit
def test_the_symbol_the_user_typed_is_named_with_the_one_yahoo_was_asked_for(yahoo, monkeypatch):
    canonical = yahoo([NOT_FOUND])
    for module in (market, ohlcv):
        monkeypatch.setattr(module, "normalize_symbol", lambda symbol: canonical)

    for prices in (PRICE_TOOLS[0].values[0], PRICE_TOOLS[1].values[0]):
        with pytest.raises(NoMarketDataError) as raised:
            prices("TYPED")
        assert (raised.value.symbol, raised.value.canonical) == ("TYPED", canonical)
    assert set(yahoo.asked) == {canonical}


@pytest.mark.unit
def test_an_isin_is_asked_for_by_its_ticker(yahoo, monkeypatch):
    """Yahoo has no chart under any ISIN, so asking by one would call every
    company entered that way unknown."""
    ticker = yahoo([BROKEN])
    monkeypatch.setattr(yf.utils, "get_ticker_by_isin", lambda *args, **kwargs: ticker)

    with pytest.raises(VendorUnavailableError):
        market.get_YFin_data_online("US0378331005", START, DAY)
    assert set(yahoo.asked) == {ticker}


@pytest.mark.unit
def test_a_decision_on_a_delisted_symbol_is_reported_not_left_waiting(yahoo, tmp_path):
    """An empty answer would read as "not traded yet", and wait for good."""
    symbol = yahoo([NOT_FOUND], DELISTED)
    log = TradingMemoryLog({"memory_log_path": str(tmp_path / "log.md")})
    log.store_decision(symbol, "2026-01-05", "Rating: Buy\nEnter.")

    result = settlement.settle_pending(symbol, log, object(), {"holding_period_days": 5})

    assert result.settled == [] and len(result.failed) == 1
    assert "No market data" in result.failed[0][2]


@pytest.mark.unit
def test_yahoos_dividends_per_share_are_left_out(yahoo, monkeypatch):
    """Yahoo mixes units, and half-year with full-year figures, in that row."""
    quarters = pd.to_datetime(["2026-03-31", "2025-06-30", "2025-03-31"])
    statement = pd.DataFrame({"Net Income": [5.0, 4.0, None], "Diluted EPS": [0.5, None, None],
                              "Dividend Per Share": [50.0, None, 95.0]}, index=quarters).T
    monkeypatch.setattr(yf.Ticker, "quarterly_income_stmt", property(lambda self: statement))

    out = fundamentals.get_income_statement("7203.T", "quarterly")

    assert "Net Income,5.0,4.0" in out and "Dividend" not in out
    assert "2025-03-31" not in out      # a column that held nothing else


@pytest.mark.unit
def test_a_statement_yahoo_does_not_have_is_no_data(yahoo, monkeypatch):
    monkeypatch.setattr(fundamentals, "yf_retry", lambda func: None)
    monkeypatch.setattr(common, "vendor_reachable", lambda url: True)

    with pytest.raises(NoMarketDataError, match="no income statement data"):
        fundamentals.get_income_statement("ZZQ.L", "quarterly")
