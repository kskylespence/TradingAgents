"""Yahoo's percent-valued fields say they are percentages (#1414).

``Ticker.info`` gives ``dividendYield`` and ``debtToEquity`` in percent (0.41 is
0.41%; 78.4 is 78.4%, a ratio of 0.78) but margins and returns as fractions
(0.27 is 27%). Printed side by side without a unit, one scale reads as the other.
"""

from unittest import mock

import pytest

from tradingagents.dataflows import date_window
from tradingagents.dataflows.vendors.yahoo import fundamentals

TODAY = "2026-09-26"


def _fundamentals(info):
    with mock.patch.object(date_window, "get_current_date", return_value=TODAY), \
         mock.patch.object(fundamentals, "_free_cash_flow", return_value=None), \
         mock.patch.object(fundamentals, "yf_retry", lambda fn: info):
        return fundamentals.get_fundamentals("AAPL", TODAY)


@pytest.mark.unit
def test_percent_fields_carry_their_unit_and_fractions_are_unchanged():
    out = _fundamentals({"longName": "Apple Inc.", "dividendYield": 0.32, "debtToEquity": 78.445,
                         "profitMargins": 0.27619, "returnOnEquity": 1.4875101})

    assert "Dividend Yield: 0.32%" in out
    assert "Debt to Equity: 78.445% (0.78x)" in out
    assert "Profit Margin: 0.27619" in out
    assert "Return on Equity: 1.4875101" in out


@pytest.mark.unit
def test_an_absent_percent_field_is_left_out():
    out = _fundamentals({"longName": "JPMorgan Chase & Co.", "profitMargins": 0.35})

    assert "Dividend Yield" not in out and "Debt to Equity" not in out


@pytest.mark.unit
def test_each_money_figure_carries_the_currency_it_is_in():
    """Yahoo quotes London in pence but states EPS and market cap in pounds, and
    the income figures in the reporting currency (#1456)."""
    out = _fundamentals({"longName": "Shell plc", "currency": "GBp", "financialCurrency": "USD",
                         "marketCap": 203440193536, "trailingEps": 3.42, "bookValue": 29.1,
                         "fiftyTwoWeekHigh": 3800.0, "fiftyDayAverage": 3500.5,
                         "totalRevenue": 296600993792, "netIncomeToCommon": 25970999296})

    assert "Market Cap: 203440193536 GBP" in out
    assert "EPS (TTM): 3.42 GBP" in out and "Book Value: 29.1 GBP" in out
    assert "52 Week High: 3800.0 GBp" in out and "50 Day Average: 3500.5 GBp" in out
    assert "Revenue (TTM): 296600993792 USD" in out and "Net Income: 25970999296 USD" in out


@pytest.mark.unit
def test_an_adr_quotes_in_dollars_and_reports_in_its_home_currency():
    out = _fundamentals({"longName": "TSMC", "currency": "USD", "financialCurrency": "TWD",
                         "marketCap": 2365000000000, "trailingEps": 13.21, "totalRevenue": 4440492343296})

    assert "Market Cap: 2365000000000 USD" in out and "EPS (TTM): 13.21 USD" in out
    assert "Revenue (TTM): 4440492343296 TWD" in out


@pytest.mark.unit
def test_a_figure_with_no_stated_currency_is_printed_bare():
    out = _fundamentals({"longName": "X", "marketCap": 1000, "totalRevenue": 50})

    assert "Market Cap: 1000\n" in out + "\n" and "Revenue (TTM): 50" in out and "None" not in out


@pytest.mark.unit
def test_income_figures_without_a_stated_reporting_currency_are_printed_bare():
    """The quote currency is not evidence of the reporting currency (an ADR quotes
    in USD and reports in TWD), so an unknown one is not guessed."""
    out = _fundamentals({"longName": "X", "currency": "USD", "marketCap": 1000, "totalRevenue": 50})

    assert "Market Cap: 1000 USD" in out and "Revenue (TTM): 50\n" in out + "\n"


INFO = {"longName": "NVIDIA", "financialCurrency": "USD", "freeCashflow": 77337624576}


def _with_cash_flow(monkeypatch, info, answer):
    """The report over a profile and Yahoo's own answer for the last twelve months."""
    from types import SimpleNamespace

    asked = []

    def get(self, url, params=None, timeout=None):
        asked.append((url, params))
        if isinstance(answer, Exception):
            raise answer
        return SimpleNamespace(status_code=200, json=lambda: answer)

    monkeypatch.setattr(date_window, "get_current_date", lambda: TODAY)
    monkeypatch.setattr(fundamentals.yf, "Ticker", lambda symbol: SimpleNamespace(info=info))
    monkeypatch.setattr(fundamentals.YfData, "get", get)
    return fundamentals.get_fundamentals("NVDA", TODAY), asked


def _flows(operating=None, spent=None, currencies=("USD", "USD"), days=("2026-07-31", "2026-07-31")):
    def series(name, value, currency, day):
        entry = {"meta": {"symbol": ["NVDA"], "type": [name]}}
        if value is not None:
            entry[name] = [{"asOfDate": day, "periodType": "TTM", "currencyCode": currency,
                            "reportedValue": {"raw": value}}]
        return entry
    return {"timeseries": {"error": None, "result": [
        series("trailingCapitalExpenditure", spent, currencies[1], days[1]),
        series("trailingOperatingCashFlow", operating, currencies[0], days[0])]}}


@pytest.mark.unit
def test_yahoos_free_cash_flow_is_named_for_what_it_is(monkeypatch):
    """Yahoo's profile figure is after debt payments; the usual one is operating
    cash flow minus capital spending, and the two can differ by half."""
    out, _ = _with_cash_flow(monkeypatch, INFO, _flows(158863000000.0, -10140000000.0))
    assert "Levered Free Cash Flow (TTM, Yahoo's own estimate): 77337624576 USD" in out
    assert ("Free Cash Flow (TTM to 2026-07-31, operating cash flow minus capital expenditure): "
            "148723000000 USD") in out.splitlines()


@pytest.mark.unit
def test_free_cash_flow_carries_its_statements_currency_not_the_profiles(monkeypatch):
    """YPF's profile is in pesos and its cash flow statement in dollars: read as
    pesos, the figure was some 1,470 times too small."""
    info = {"longName": "YPF", "financialCurrency": "ARS", "totalRevenue": 32736312033280}
    out, _ = _with_cash_flow(monkeypatch, info, _flows(8838000000.0, -5232000000.0))
    assert "Revenue (TTM): 32736312033280 ARS" in out
    assert "capital expenditure): 3606000000 USD" in out


@pytest.mark.unit
def test_only_the_last_year_is_asked_for(monkeypatch):
    """Yahoo's last twelve months can be years old, and would read as current."""
    from datetime import UTC, datetime

    _, [(_, params)] = _with_cash_flow(monkeypatch, INFO, _flows())
    age = datetime.now(UTC) - datetime.fromtimestamp(params["period1"], UTC)
    assert 360 <= age.days <= 370


@pytest.mark.unit
@pytest.mark.parametrize("answer", [
    pytest.param(_flows(operating=-84159000000.0), id="no_capital_expenditure"),
    pytest.param(_flows(), id="nothing_recent"),
    pytest.param(_flows(2.0, -1.0, currencies=("USD", "ARS")), id="two_currencies"),
    pytest.param(_flows(2.0, -1.0, days=("2026-07-31", "2026-04-30")), id="two_periods"),
    pytest.param({"finance": {"error": "x"}}, id="an_error_answer"),
    pytest.param({"timeseries": {"result": None, "error": {}}}, id="no_result"),
    pytest.param(ConnectionError("down"), id="failed"),
])
def test_free_cash_flow_is_left_out_when_a_part_is_missing(monkeypatch, answer):
    out, _ = _with_cash_flow(monkeypatch, INFO, answer)
    assert "Name: NVIDIA" in out and "operating cash flow minus" not in out
