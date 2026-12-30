"""A failed Yahoo answer is reported as an outage, and ends with the outage.

yfinance keeps Yahoo's answers in memory, failed ones and old news included, and
takes a search error it can parse for a search that found nothing. These tests fake Yahoo's HTTP
answers, below yfinance, because what matters is what yfinance makes of them.
Prices are covered in ``test_yahoo_unknown_symbol.py``.
"""

import itertools
import json
from datetime import UTC, datetime

import pytest
from curl_cffi.requests import Response
from yfinance.data import YfData

from tradingagents.dataflows.errors import VendorUnavailableError
from tradingagents.dataflows.vendors.yahoo import common, fundamentals, news

_midnight = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
TODAY = f"{_midnight:%Y-%m-%d}"

FAILURES = [
    pytest.param((502, "<html>Bad Gateway</html>"), id="a_gateway_page"),
    pytest.param((200, "Will be right back"), id="yahoo_down_for_maintenance"),
    pytest.param((503, {"finance": {"result": None, "error": {"code": "Service Unavailable"}}}),
                 id="an_error_yfinance_can_parse"),
]

_numbers = itertools.count()


def _series(name):
    return {"meta": {"type": [name]}, "timestamp": [1767139200],
            name: [{"asOfDate": "2025-12-31", "reportedValue": {"raw": 42.0}}]}


def _answer(url, symbol):
    """What a working Yahoo answers."""
    if "/fundamentals-timeseries/" in url:
        return {"timeseries": {"error": None, "result": [
            _series(f"quarterly{row}") for row in ("NetIncome", "TotalAssets", "FreeCashFlow")]}}
    if "/v1/finance/search" in url:
        return {"quotes": [{"symbol": symbol}], "news": [{
            "title": "Markets rise", "publisher": "P", "link": "l",
            "providerPublishTime": int(_midnight.timestamp()), "relatedTickers": [symbol]}]}
    if "/quoteSummary/" in url:
        return {"quoteSummary": {"error": None, "result": [{"price": {"symbol": symbol, "longName": "Acme"}}]}}
    if "/v7/finance/quote" in url:
        return {"quoteResponse": {"error": None, "result": [{"symbol": symbol, "longName": "Acme"}]}}
    return {"data": {}}     # the quote's news feed, which has nothing


@pytest.fixture
def yahoo(monkeypatch):
    """A symbol of its own for each test, and ``yahoo.failure``: what the endpoints
    yfinance keeps answers from give instead of their answer, while it is set.
    ``yahoo.searches`` are answers to the next searches, before any of that; None
    is the usual one."""
    monkeypatch.setattr(common.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(common, "vendor_reachable", lambda url: True)
    YfData.cache_get.cache_clear()

    class Yahoo:
        symbol = f"ZZF{next(_numbers)}"
        failure = None
        searches = []

    def request(self, url, *args, **kwargs):
        kept = "/fundamentals-timeseries/" in url or "/v1/finance/search" in url
        answer = Yahoo.searches.pop(0) if "/v1/finance/search" in url and Yahoo.searches else None
        status, body = answer or (kept and Yahoo.failure) or (200, _answer(url, Yahoo.symbol))
        response = Response()
        response.url, response.status_code = url, status
        response.content = (body if isinstance(body, str) else json.dumps(body)).encode()
        return response

    monkeypatch.setattr(YfData, "_make_request", request)
    yield Yahoo
    YfData.cache_get.cache_clear()


TOOLS = [
    pytest.param(lambda s: fundamentals.get_income_statement(s, "quarterly"), "42.0", id="income_statement"),
    pytest.param(lambda s: fundamentals.get_balance_sheet(s, "quarterly"), "42.0", id="balance_sheet"),
    pytest.param(lambda s: fundamentals.get_cashflow(s, "quarterly"), "42.0", id="cash_flow"),
    pytest.param(lambda s: fundamentals.get_fundamentals(s), "Acme", id="fundamentals"),
    pytest.param(lambda s: news.get_news_yfinance(s, TODAY, TODAY), "Markets rise", id="company_news"),
    pytest.param(lambda s: news.get_global_news_yfinance(TODAY), "Markets rise", id="global_news"),
]


@pytest.mark.unit
@pytest.mark.parametrize("failure", FAILURES)
@pytest.mark.parametrize("tool, expected", TOOLS)
def test_a_failed_answer_is_an_outage_and_does_not_outlive_it(yahoo, tool, expected, failure):
    yahoo.failure = failure
    with pytest.raises(VendorUnavailableError):
        tool(yahoo.symbol)

    yahoo.failure = None

    assert expected in tool(yahoo.symbol)


NOTHING_FOUND = (200, {"quotes": [], "news": [], "count": 0})


@pytest.mark.unit
@pytest.mark.parametrize("failure", FAILURES)
def test_one_failed_search_does_not_cost_the_news_the_others_found(yahoo, failure):
    yahoo.searches = [failure]

    assert "Markets rise" in news.get_global_news_yfinance(TODAY)


@pytest.mark.unit
def test_searches_that_found_nothing_do_not_hide_one_that_failed(yahoo):
    yahoo.failure = NOTHING_FOUND
    yahoo.searches = [FAILURES[0].values[0]]

    with pytest.raises(VendorUnavailableError):
        news.get_global_news_yfinance(TODAY)


@pytest.mark.unit
def test_yahoo_is_not_searched_on_once_two_searches_have_failed(yahoo):
    """A search that is rate limited or times out takes long to fail."""
    yahoo.searches = [FAILURES[0].values[0]] * 2 + [None]

    with pytest.raises(VendorUnavailableError):
        news.get_global_news_yfinance(TODAY)
    assert yahoo.searches == [None]


@pytest.mark.unit
@pytest.mark.parametrize("tool", [
    pytest.param(lambda s: news.get_news_yfinance(s, TODAY, TODAY), id="company_news"),
    pytest.param(lambda s: news.get_global_news_yfinance(TODAY), id="global_news"),
])
def test_news_is_searched_for_anew_each_time(yahoo, tool):
    """The app's server runs for weeks, and would serve its first day's news."""
    old = _answer("/v1/finance/search", yahoo.symbol)
    old["news"][0]["title"] = "Old story"
    yahoo.failure = (200, old)
    assert "Old story" in tool(yahoo.symbol)

    yahoo.failure = None

    assert "Markets rise" in tool(yahoo.symbol)


@pytest.mark.unit
def test_a_search_that_found_nothing_is_not_an_outage(yahoo):
    yahoo.failure = NOTHING_FOUND

    assert "Global Market News" not in news.get_global_news_yfinance(TODAY)


@pytest.mark.unit
def test_a_failed_quote_feed_is_covered_by_the_search(yahoo, monkeypatch):
    """The search used when the feed is empty also answers when the feed is down."""
    def down(self, count=10, tab="news", proxy=None):
        raise ConnectionError("feed down")

    monkeypatch.setattr(news.yf.Ticker, "get_news", down)
    assert "Markets rise" in news.get_news_yfinance(yahoo.symbol, TODAY, TODAY)


@pytest.mark.unit
def test_a_failed_feed_and_a_failed_search_are_an_outage(yahoo, monkeypatch):
    def down(self, count=10, tab="news", proxy=None):
        raise ConnectionError("feed down")

    monkeypatch.setattr(news.yf.Ticker, "get_news", down)
    yahoo.failure = (502, "<html>Bad Gateway</html>")
    with pytest.raises(VendorUnavailableError):
        news.get_news_yfinance(yahoo.symbol, TODAY, TODAY)
