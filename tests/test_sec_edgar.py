"""SEC EDGAR fundamentals: statements as they were filed, not as they read today.

Every other fundamentals vendor serves the current value of a past period and
cuts on the fiscal period end, so a run sees figures the company had not yet
filed, and later restatements replace what was actually published. EDGAR carries
the filing date of every fact, so a run can be limited to what was on file by its
own date.
"""

from __future__ import annotations

from unittest import mock

import pytest

from tradingagents.dataflows.errors import NoMarketDataError
from tradingagents.dataflows.vendors import sec_edgar

_REAL_FETCH = sec_edgar._fetch_json

TICKER_MAP = {"0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."}}


def _fact(end, val, filed, form="10-K", fp="FY", start=None):
    fact = {"end": end, "val": val, "filed": filed, "form": form, "fy": int(end[:4]), "fp": fp}
    if start:
        fact["start"] = start
    return fact


FACTS = {
    "cik": 320193,
    "entityName": "Apple Inc.",
    "facts": {"us-gaap": {
        "Assets": {"units": {"USD": [
            _fact("2008-09-27", 39_572_000_000, "2008-11-05"),
            _fact("2008-09-27", 36_171_000_000, "2010-01-25", form="10-K/A"),
            _fact("2022-03-26", 350_662_000_000, "2022-04-29", form="10-Q", fp="Q2"),
            _fact("2024-09-28", 364_980_000_000, "2024-11-01"),
        ]}},
        "Liabilities": {"units": {"USD": [_fact("2024-09-28", 308_030_000_000, "2024-11-01")]}},
        "EarningsPerShareDiluted": {"units": {"USD/shares": [
            _fact("2024-09-28", 6.08, "2024-11-01", start="2023-09-30"),
        ]}},
        "RevenueFromContractWithCustomerExcludingAssessedTax": {"units": {"USD": [
            # One filing reports the quarter and the year to date under one end date.
            _fact("2025-12-31", 81_300_000_000, "2026-01-29", form="10-Q", fp="Q2", start="2025-10-01"),
            _fact("2025-12-31", 158_900_000_000, "2026-01-29", form="10-Q", fp="Q2", start="2025-07-01"),
            _fact("2024-09-28", 391_035_000_000, "2024-11-01", start="2023-09-30"),
        ]}},
    }},
}


@pytest.fixture(autouse=True)
def _no_network_or_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(sec_edgar, "get_config", lambda: {"data_cache_dir": str(tmp_path)})
    monkeypatch.setattr(sec_edgar, "_fetch_json", lambda url: TICKER_MAP if "company_tickers" in url else FACTS)


@pytest.mark.unit
def test_a_us_filer_resolves_to_its_cik():
    assert sec_edgar.cik_for("AAPL") == "0000320193"
    assert sec_edgar.cik_for("aapl") == "0000320193"


@pytest.mark.unit
def test_a_non_filer_is_reported_as_such_not_as_missing_data():
    with pytest.raises(NoMarketDataError, match="not a US SEC filer"):
        sec_edgar.get_balance_sheet("0700.HK", "annual", "2026-01-01")


@pytest.mark.unit
def test_a_restated_figure_reads_as_it_did_at_the_time():
    """The value published then, not the correction filed later."""
    as_filed = sec_edgar.get_balance_sheet("AAPL", "annual", "2009-06-30")
    restated = sec_edgar.get_balance_sheet("AAPL", "annual", "2011-01-01")
    assert "39572" in as_filed and "36171" not in as_filed
    assert "36171" in restated


@pytest.mark.unit
def test_a_period_that_ended_but_was_not_filed_yet_is_not_served():
    """The fiscal year ended 2024-09-28; it reached the public on 2024-11-01."""
    before = sec_edgar.get_balance_sheet("AAPL", "annual", "2024-10-15")
    after = sec_edgar.get_balance_sheet("AAPL", "annual", "2024-11-15")
    assert "2024-09-28" not in before
    assert "2024-09-28" in after and "364980" in after


@pytest.mark.unit
def test_the_quarter_is_not_confused_with_the_year_to_date():
    """One filing carries both spans under the same end date (#MSFT-shaped)."""
    out = sec_edgar.get_income_statement("AAPL", "quarterly", "2026-06-01")
    assert "81300" in out
    assert "158900" not in out


@pytest.mark.unit
def test_a_line_the_filer_does_not_tag_is_named_as_such():
    out = sec_edgar.get_balance_sheet("AAPL", "annual", "2024-11-15")
    untagged = [line for line in out.splitlines() if line.startswith("# Not tagged by this filer:")]
    assert len(untagged) == 1 and "Stockholders Equity" in untagged[0]
    assert "364980" in out  # the rest of the statement still returns


@pytest.mark.unit
def test_the_report_states_the_vintage_rule():
    out = sec_edgar.get_balance_sheet("AAPL", "annual", "2024-11-15")
    assert "filed on or before 2024-11-15" in out


@pytest.mark.unit
def test_a_filer_with_no_usable_facts_reads_differently_from_a_non_filer(monkeypatch):
    monkeypatch.setattr(sec_edgar, "_fetch_json",
                        lambda url: TICKER_MAP if "company_tickers" in url else {"facts": {}})
    with pytest.raises(NoMarketDataError, match="no us-gaap facts"):
        sec_edgar.get_balance_sheet("AAPL", "annual", "2026-01-01")


@pytest.mark.unit
def test_company_facts_are_fetched_once_per_company_not_once_per_date(tmp_path, monkeypatch):
    """A sweep asks for many dates; the filing history is the same file."""
    calls = []
    monkeypatch.setattr(sec_edgar, "_fetch_json",
                        lambda url: calls.append(url) or (TICKER_MAP if "company_tickers" in url else FACTS))
    for date in ("2024-11-15", "2025-01-15", "2025-06-15"):
        sec_edgar.get_balance_sheet("AAPL", "annual", date)
    assert len([u for u in calls if "companyfacts" in u]) == 1


@pytest.mark.unit
def test_it_works_unconfigured_and_takes_the_caller_s_own_contact(monkeypatch):
    """SEC returns 403 for a User-Agent with no contact address, so the default
    carries one; a caller who sets their own replaces it."""
    monkeypatch.delenv("SEC_EDGAR_USER_AGENT", raising=False)
    assert "@" in sec_edgar._user_agent()

    monkeypatch.setenv("SEC_EDGAR_USER_AGENT", "MyDesk research@example.com")
    assert sec_edgar._user_agent() == "MyDesk research@example.com"


@pytest.mark.unit
def test_a_throttle_lets_the_next_vendor_try(monkeypatch):
    """SEC throttles by refusing the request; the router then tries yfinance."""
    import requests

    from tradingagents.dataflows.errors import VendorUnavailableError

    def _throttled(*a, **k):
        raise requests.HTTPError(response=mock.Mock(status_code=429))

    monkeypatch.setattr(sec_edgar.requests, "get", _throttled)
    with pytest.raises(VendorUnavailableError):
        _REAL_FETCH("https://data.sec.gov/api/xbrl/companyfacts/CIK0000320193.json")


@pytest.mark.unit
def test_values_do_not_break_the_columns():
    """Figures run to the billions; a thousands separator would split the field."""
    out = sec_edgar.get_balance_sheet("AAPL", "annual", "2024-11-15")
    assert _table(out)[1]["Total Assets"][-1] == "364980"


@pytest.mark.unit
def test_a_per_share_figure_keeps_its_own_unit():
    """Statements are reported in millions, but EPS is dollars per share: scaling
    it the same way prints a real figure as zero."""
    out = sec_edgar.get_income_statement("AAPL", "annual", "2024-11-15")
    assert _table(out)[1]["Diluted EPS (USD/shares)"] == ["6.08"]


@pytest.mark.unit
def test_every_row_has_one_cell_per_column():
    """Every period's row lines up with the header, or the table is misread by position."""
    out = sec_edgar.get_balance_sheet("AAPL", "annual", "2024-11-15")
    table = [r for r in out.splitlines() if r and not r.startswith("#")]
    widths = {row.count(",") for row in table}
    assert len(widths) == 1, table


@pytest.mark.unit
def test_a_server_error_lets_the_next_vendor_try(monkeypatch):
    import requests

    from tradingagents.dataflows.errors import VendorError

    def _server_error(*a, **k):
        raise requests.HTTPError(response=mock.Mock(status_code=503))

    monkeypatch.setattr(sec_edgar.requests, "get", _server_error)
    with pytest.raises(VendorError):  # not a bare HTTPError
        _REAL_FETCH("https://data.sec.gov/api/xbrl/companyfacts/CIK0000320193.json")


@pytest.mark.unit
def test_older_periods_fall_back_to_the_tag_the_filer_used_then():
    """Filers renamed lines when the revenue standard changed, so one tag covers
    only recent years. Each period takes one tag, never a sum of two."""
    facts = {"Revenues": {"units": {"USD": [_fact("2015-09-26", 233_715_000_000, "2015-10-28",
                                                 start="2014-09-28")]}},
             "RevenueFromContractWithCustomerExcludingAssessedTax": {"units": {"USD": [
                 _fact("2024-09-28", 391_035_000_000, "2024-11-01", start="2023-09-30")]}}}
    values, unit = sec_edgar._as_of(facts, ("RevenueFromContractWithCustomerExcludingAssessedTax",
                                            "Revenues"), "2026-01-01", ((300, 400),))
    assert values == {("2015-09-26", 0): 233_715_000_000, ("2024-09-28", 0): 391_035_000_000}
    assert unit == "USD"


@pytest.mark.unit
def test_a_period_reported_under_two_tags_takes_the_preferred_one_not_both():
    facts = {"Revenues": {"units": {"USD": [_fact("2024-09-28", 111, "2024-11-01", start="2023-09-30")]}},
             "RevenueFromContractWithCustomerExcludingAssessedTax": {"units": {"USD": [
                 _fact("2024-09-28", 999, "2024-11-01", start="2023-09-30")]}}}
    values, _ = sec_edgar._as_of(facts, ("RevenueFromContractWithCustomerExcludingAssessedTax",
                                         "Revenues"), "2026-01-01", ((300, 400),))
    assert values == {("2024-09-28", 0): 999}


@pytest.mark.unit
def test_the_default_identification_names_the_package_version(monkeypatch):
    """SEC asks automated clients to identify themselves; a release names its own version."""
    import tradingagents

    monkeypatch.delenv("SEC_EDGAR_USER_AGENT", raising=False)
    assert sec_edgar._user_agent() == f"TradingAgents/{tradingagents.__version__} (contact@example.com)"


@pytest.mark.unit
def test_capital_expenditure_is_found_under_either_tag_filers_use(monkeypatch):
    """NVIDIA and Amazon report purchases of productive assets, not of property and equipment."""
    facts = {"facts": {"us-gaap": {"PaymentsToAcquireProductiveAssets": {"units": {"USD": [
        _fact("2024-12-31", 70_000_000, "2025-02-10", start="2024-01-01")]}}}}}
    monkeypatch.setattr(sec_edgar, "_fetch_json",
                        lambda url: TICKER_MAP if "company_tickers" in url else facts)
    out = sec_edgar.get_cashflow("AAPL", "annual", "2025-03-01")
    assert _table(out)[1]["Capital Expenditure"] == ["70"]


def _table(out):
    """(periods, {column: cells by period}) of a statement, one row per period."""
    lines = [line for line in out.splitlines() if line and not line.startswith("#")]
    header, rows = lines[0].split(","), [line.split(",") for line in lines[1:]]
    return [row[0] for row in rows], {name: [row[i] for row in rows] for i, name in enumerate(header) if i}


def _columns(out):
    return _table(out)[0]


@pytest.mark.unit
def test_an_annual_balance_sheet_has_no_quarter_end_columns():
    """A balance has no span, so a 10-Q's quarter-end balance passed as annual."""
    annual = _columns(sec_edgar.get_balance_sheet("AAPL", "annual", "2024-11-15"))
    quarterly = _columns(sec_edgar.get_balance_sheet("AAPL", "quarterly", "2024-11-15"))
    assert "2022-03-26" not in annual and "2024-09-28" in annual
    assert "2022-03-26" in quarterly


@pytest.mark.unit
def test_a_twelve_month_total_from_a_quarterly_report_is_not_a_fiscal_year(monkeypatch):
    """Amazon's 10-Qs report trailing twelve months, which passed the annual span
    check and read as fiscal years overlapping the real ones."""
    facts = {"facts": {"us-gaap": {"NetCashProvidedByUsedInOperatingActivities": {"units": {"USD": [
        _fact("2024-12-31", 115_000_000_000, "2025-02-07", start="2024-01-01"),
        _fact("2025-03-31", 113_000_000_000, "2025-05-02", form="10-Q", fp="Q1", start="2024-04-01"),
    ]}}}}}
    monkeypatch.setattr(sec_edgar, "_fetch_json",
                        lambda url: TICKER_MAP if "company_tickers" in url else facts)
    assert _columns(sec_edgar.get_cashflow("AAPL", "annual", "2025-06-01")) == ["2024-12-31"]


@pytest.mark.unit
def test_a_recast_outside_the_annual_report_still_counts_from_its_filing(monkeypatch):
    """Filers recast past years in an 8-K after a split or spin-off. The annual
    report decides the columns; the value is the latest filing of any form."""
    facts = {"facts": {"us-gaap": {"EarningsPerShareDiluted": {"units": {"USD/shares": [
        _fact("2017-03-31", 16.97, "2017-06-15", form="20-F", start="2016-04-01"),
        _fact("2017-03-31", 2.12, "2019-09-30", form="6-K", start="2016-04-01"),
    ]}}}}}
    monkeypatch.setattr(sec_edgar, "_fetch_json",
                        lambda url: TICKER_MAP if "company_tickers" in url else facts)

    def eps(date):
        out = sec_edgar.get_income_statement("AAPL", "annual", date)
        return _table(out)[1]["Diluted EPS (USD/shares)"][0]

    assert eps("2019-01-01") == "16.97"
    assert eps("2020-01-01") == "2.12"


@pytest.mark.unit
def test_a_cash_flow_filed_year_to_date_is_served_with_its_span(monkeypatch):
    """Many filers tag a 10-Q's cash flows only year to date (3, 6, then 9 months):
    a quarterly table of discrete quarters alone would stop at each first quarter."""
    ytd = [
        _fact("2025-12-27", 30_000_000_000, "2026-01-30", form="10-Q", fp="Q1", start="2025-09-28"),
        _fact("2026-03-28", 53_000_000_000, "2026-05-01", form="10-Q", fp="Q2", start="2025-09-28"),
        _fact("2026-06-27", 81_000_000_000, "2026-08-01", form="10-Q", fp="Q3", start="2025-09-28"),
    ]
    facts = {"facts": {"us-gaap": {"NetCashProvidedByUsedInOperatingActivities": {"units": {"USD": ytd}}}}}
    monkeypatch.setattr(sec_edgar, "_fetch_json",
                        lambda url: TICKER_MAP if "company_tickers" in url else facts)

    out = sec_edgar.get_cashflow("AAPL", "quarterly", "2026-09-28")

    assert _columns(out) == ["2025-12-27", "2026-03-28 (6 months)", "2026-06-27 (9 months)"]
    assert _table(out)[1]["Operating Cash Flow"] == ["30000", "53000", "81000"]


@pytest.mark.unit
def test_a_row_filed_only_year_to_date_keeps_its_figure_beside_a_row_filed_by_quarter(monkeypatch):
    facts = {"facts": {"us-gaap": {
        "NetCashProvidedByUsedInOperatingActivities": {"units": {"USD": [
            _fact("2026-06-30", 120_000_000, "2026-08-01", form="10-Q", fp="Q2", start="2026-01-01")]}},
        "PaymentsToAcquirePropertyPlantAndEquipment": {"units": {"USD": [
            _fact("2026-06-30", 10_000_000, "2026-08-01", form="10-Q", fp="Q2", start="2026-04-01")]}},
    }}}
    monkeypatch.setattr(sec_edgar, "_fetch_json",
                        lambda url: TICKER_MAP if "company_tickers" in url else facts)

    out = sec_edgar.get_cashflow("AAPL", "quarterly", "2026-09-28")

    assert _columns(out) == ["2026-06-30", "2026-06-30 (6 months)"]
    columns = _table(out)[1]
    assert columns["Operating Cash Flow"] == ["", "120"]
    assert columns["Capital Expenditure"] == ["10", ""]


@pytest.mark.unit
def test_a_statement_serves_every_period_one_row_each(monkeypatch):
    """A filer's whole history in a row per line item ran to 67 columns and was read
    a column off (#1517); a row per period keeps each figure beside its date."""
    quarters = [
        _fact(f"{year}-{month:02d}-30", (year * 10 + month // 3) * 1_000_000, f"{year}-{month + 1:02d}-28",
              form="10-Q", fp=f"Q{month // 3}", start=f"{year}-{month - 2:02d}-01")
        for year in range(2015, 2026) for month in (3, 6, 9)
    ]
    facts = {"facts": {"us-gaap": {"Revenues": {"units": {"USD": quarters}}}}}
    monkeypatch.setattr(sec_edgar, "_fetch_json",
                        lambda url: TICKER_MAP if "company_tickers" in url else facts)

    periods, columns = _table(sec_edgar.get_income_statement("AAPL", "quarterly", "2026-01-15"))

    assert periods == [f"{y}-{m:02d}-30" for y in range(2015, 2026) for m in (3, 6, 9)]
    assert columns["Revenue"][0] == "20151" and columns["Revenue"][-1] == "20253"


@pytest.mark.unit
def test_a_figure_under_a_million_is_not_printed_as_zero(monkeypatch):
    facts = {"facts": {"us-gaap": {"Revenues": {"units": {"USD": [
        _fact("2025-12-31", 303_300, "2026-02-20", start="2025-01-01"),
        _fact("2024-12-31", -25_000, "2025-02-20", start="2024-01-01")]}}}}}
    monkeypatch.setattr(sec_edgar, "_fetch_json",
                        lambda url: TICKER_MAP if "company_tickers" in url else facts)

    assert _table(sec_edgar.get_income_statement("AAPL", "annual", "2026-03-01"))[1]["Revenue"] == ["-0.0250", "0.303"]


_NET = "RevenuesNetOfInterestExpense"
_CONTRACT = "RevenueFromContractWithCustomerExcludingAssessedTax"
_FILED = "2026-10-30"


def _income(monkeypatch, as_of="2026-12-01", **tags):
    """The income statement to 2026-09-30 from ``tag=(USD millions, filed)``: (header text, row)."""
    gaap = {tag: {"units": {"USD": [_fact("2026-09-30", value * 1e6, filed, form="10-Q", fp="Q3",
                                          start="2026-07-01")]}}
            for tag, (value, filed) in ({"NetIncomeLoss": (1, _FILED)} | tags).items()}
    monkeypatch.setattr(sec_edgar, "_cached_json", lambda url, name: TICKER_MAP if "company_tickers" in url
                        else {"facts": {"us-gaap": gaap}})
    text, _, table = sec_edgar.get_income_statement("AAPL", "quarterly", as_of).partition("\n\n")
    header, row = (line.split(",") for line in table.splitlines())
    return text, dict(zip(header, row, strict=True))


def _revenue(monkeypatch, **tags):
    return _income(monkeypatch, **tags)[1].get("Revenue")


@pytest.mark.unit
def test_a_banks_revenue_is_its_total(monkeypatch):
    """Banks and card companies tag fees as contract revenue, a small part of the total."""
    assert _revenue(monkeypatch, **{_CONTRACT: (163, _FILED), _NET: (1385, _FILED)}) == "1385"
    assert _revenue(monkeypatch, **{_CONTRACT: (2836, _FILED), "Revenues": (16344, _FILED)}) == "16344"
    assert _revenue(monkeypatch, **{_NET: (50172, _FILED)}) == "50172"


@pytest.mark.unit
@pytest.mark.parametrize("net", [557, 0.0621, -0.0548])
def test_a_net_figure_far_below_revenue_is_not_revenue(monkeypatch, net):
    """Lenders tag their margin after losses with it, and a chemicals maker its interest."""
    assert _revenue(monkeypatch, **{_NET: (net, _FILED), "Revenues": (1968, _FILED)}) == "1968"
    assert _revenue(monkeypatch, **{_NET: (net, _FILED), _CONTRACT: (1968, _FILED)}) == "1968"


@pytest.mark.unit
@pytest.mark.parametrize("contract, total, expected", [
    ((800, "2026-11-20"), (1000, "2026-10-30"), "800"),     # restated under the contract tag
    ((1000, "2026-10-30"), (800, "2026-11-20"), "800"),     # restated under the total
    ((150, "2026-11-20"), (960, "2026-10-30"), "960"),      # only the fee note was filed again
    ((960, "2026-10-30"), (150, "2026-11-20"), "960"),
    ((999, "2026-10-30"), (111, "2026-10-30"), "999"),
])
def test_a_restatement_counts_but_a_repeated_part_does_not(monkeypatch, contract, total, expected):
    assert _revenue(monkeypatch, **{_CONTRACT: contract, "Revenues": total}) == expected


@pytest.mark.unit
def test_fees_alone_are_not_printed_as_a_banks_revenue(monkeypatch):
    """M&T tags no total: its 1,657 of fees stood beside 2,851 of net income."""
    bank = {"InterestIncomeExpenseNet": (6948, _FILED), "NoninterestIncome": (2742, _FILED)}
    text, row = _income(monkeypatch, **bank, **{_CONTRACT: (1657, _FILED)})
    assert row.get("Revenue", "") == "" and row["Net Income"] == "1"
    assert "Revenue is left blank where this filer tags only its fees" in text
    assert "Not tagged by this filer: Revenue" not in text
    text, row = _income(monkeypatch, **bank, **{_CONTRACT: (1657, _FILED), "Revenues": (9690, _FILED)})
    assert row["Revenue"] == "9690" and "left blank" not in text


@pytest.mark.unit
def test_a_total_after_loan_losses_is_still_a_total(monkeypatch):
    """HDFC Bank's revenue is stated after its provisions, so it is well under the
    sum of its interest and other income before them."""
    _, row = _income(monkeypatch, InterestIncomeExpenseNet=(748839, _FILED), NoninterestIncome=(270574, _FILED),
                     InterestIncomeExpenseAfterProvisionForLoanLoss=(621860, _FILED), Revenues=(892434, _FILED))
    assert row["Revenue"] == "892434"


def _in_units(*facts):
    units = {}
    for unit, end, value in facts:
        units.setdefault(unit, []).append(
            _fact(end, value, f"{int(end[:4]) + 1}-04-20", form="20-F", start=f"{end[:4]}-01-01"))
    return {"units": units}


@pytest.mark.unit
def test_a_line_is_in_the_currency_of_its_newest_period(monkeypatch):
    """Vipshop once filed in dollars and now files in yuan: 105.9 billion yuan was
    printed as dollars, seven times too high."""
    gaap = {
        "Revenues": _in_units(("CNY", "2025-12-31", 105_919_546_000), ("CNY", "2024-12-31", 108_000_000_000),
                              ("USD", "2012-12-31", 692_000_000)),
        "NetIncomeLoss": _in_units(("USD", "2012-12-31", 9_000_000), ("CNY", "2025-12-31", 7_000_000_000)),
        "EarningsPerShareDiluted": _in_units(("CNY/shares", "2025-12-31", 70.74), ("USD/shares", "2012-12-31", 0.1)),
    }
    monkeypatch.setattr(sec_edgar, "_cached_json", lambda url, name: TICKER_MAP if "company_tickers" in url
                        else {"facts": {"us-gaap": gaap}})
    table = sec_edgar.get_income_statement("AAPL", "annual", "2026-12-01").partition("\n\n")[2].splitlines()
    assert table == ["Period,Revenue (CNY),Net Income (CNY),Diluted EPS (CNY/shares)",
                     "2024-12-31,108000000000.00,,",
                     "2025-12-31,105919546000.00,7000000000.00,70.74"]


@pytest.mark.unit
def test_a_filers_own_currency_counts_before_a_dollar_convenience_figure(monkeypatch):
    """Futu and Vipshop state their latest year in US dollars too. On one line those
    can be listed first or be the more numerous; across the report they are not."""
    gaap = {
        "Assets": _in_units(("HKD", "2025-12-31", 9.0), ("HKD", "2024-12-31", 8.0), ("USD", "2025-12-31", 1.0)),
        "Revenues": _in_units(("HKD", "2025-12-31", 7.0), ("HKD", "2024-12-31", 6.0), ("USD", "2025-12-31", 0.9)),
        "EarningsPerShareDiluted": _in_units(
            ("USD/shares", "2025-12-31", 1.29), ("USD/shares", "2023-12-31", 0.49), ("USD/shares", "2022-12-31", 0.33),
            ("HKD/shares", "2025-12-31", 10.03), ("HKD/shares", "2024-12-31", 4.91)),
    }
    values, unit = sec_edgar._as_of(gaap, ("EarningsPerShareDiluted",), "2026-12-01", ((300, 400),))
    assert list(values.values()) == [4.91, 10.03] and unit == "HKD/shares"


@pytest.mark.unit
def test_one_year_in_another_currency_does_not_empty_the_line(monkeypatch):
    """CNFinance tags its earnings per share as dollars from 2024 on, by mistake;
    the eight years before it are in yuan like the rest of its report."""
    gaap = {
        "NetIncomeLoss": _in_units(("CNY", "2025-12-31", 5.0), ("CNY", "2024-12-31", 4.0)),
        "EarningsPerShareDiluted": _in_units(("USD/shares", "2025-12-31", 0.03), ("CNY/shares", "2023-12-31", 0.09)),
    }
    values, unit = sec_edgar._as_of(gaap, ("EarningsPerShareDiluted",), "2026-12-01", ((300, 400),))
    assert list(values.values()) == [0.09] and unit == "CNY/shares"


@pytest.mark.unit
def test_the_next_tag_serves_a_period_the_first_has_only_in_another_currency(monkeypatch):
    gaap = {
        "StockholdersEquity": _in_units(("CNY", "2025-12-31", 90.0), ("CNY", "2024-12-31", 80.0),
                                        ("USD", "2013-12-31", 243.0)),
        "WithMinority": _in_units(("CNY", "2013-12-31", 1472.0)),
    }
    values, unit = sec_edgar._as_of(gaap, ("StockholdersEquity", "WithMinority"), "2026-12-01", ((300, 400),))
    assert list(values.values()) == [1472.0, 80.0, 90.0] and unit == "CNY"


@pytest.mark.unit
def test_a_figure_filed_again_later_in_another_currency_is_out_of_date(monkeypatch):
    """JOYY's 2018 profit became a loss when it restated in yuan; it files in dollars
    now, and the dollar figure from before the restatement was printed."""
    old = _in_units(("USD", "2018-12-31", 384.0), ("USD", "2025-12-31", 20.0), ("USD", "2024-12-31", 10.0))
    old["units"]["CNY"] = [_fact("2018-12-31", -1254.0, "2021-04-28", form="20-F", start="2018-01-01")]
    values, unit = sec_edgar._as_of({"OperatingIncomeLoss": old}, ("OperatingIncomeLoss",), "2026-12-01", ((300, 400),))
    assert list(values.values()) == [10.0, 20.0] and unit == "USD"


@pytest.mark.unit
def test_an_amount_filed_as_earnings_per_share_is_not_one(monkeypatch):
    """Fifth Third once tagged its net income as earnings per share too."""
    gaap = {"EarningsPerShareDiluted": _in_units(("USD", "2025-12-31", 955e6), ("USD/shares", "2025-12-31", 0.40))}
    values, _ = sec_edgar._as_of(gaap, ("EarningsPerShareDiluted",), "2026-12-01", ((300, 400),))
    assert list(values.values()) == [0.40]


@pytest.mark.unit
def test_an_odd_unit_is_not_taken_for_another_currency(monkeypatch):
    """Some US filers tagged early earnings per share as "shares" or "segment"."""
    gaap = {"EarningsPerShareDiluted": _in_units(("shares", "2025-12-31", 3.0), ("USD/shares", "2024-12-31", 2.0),
                                                 ("shares/USD", "2023-12-31", 1.0))}
    values, unit = sec_edgar._as_of(gaap, ("EarningsPerShareDiluted",), "2026-12-01", ((300, 400),))
    assert list(values.values()) == [1.0, 2.0, 3.0] and unit == "USD/shares"


@pytest.mark.unit
def test_a_second_figure_for_the_same_revenue_is_named(monkeypatch):
    """Williams' contract note is before eliminations; its statement says 11,950."""
    text, row = _income(monkeypatch, **{_CONTRACT: (14899, _FILED), "Revenues": (11950, _FILED)})
    assert row["Revenue"] == "14899"
    assert "# The same filing also gives Revenue as 11950 for 2026-09-30: it may be" in text
    assert "also gives" not in _income(monkeypatch, **{_CONTRACT: (100, _FILED), "Revenues": (100, _FILED)})[0]


@pytest.mark.unit
def test_a_class_share_is_found_however_it_is_written(monkeypatch):
    table = {"0": {"cik_str": 1067983, "ticker": "BRK-B", "title": "Berkshire"}}
    monkeypatch.setattr(sec_edgar, "_fetch_json", lambda url: table)
    assert sec_edgar.cik_for("BRK.B") == sec_edgar.cik_for("brk-b") == "0001067983"


def _filed_until(monkeypatch, filed, form="10-Q", fp="Q3", today="2026-12-29", extra=()):
    from tradingagents.dataflows import date_window

    gaap = {"Assets": {"units": {"USD": [_fact("2025-09-30", 5e9, filed, form=form, fp=fp), *extra]}}}
    monkeypatch.setattr(sec_edgar, "_cached_json", lambda url, name: TICKER_MAP if "company_tickers" in url
                        else {"facts": {"us-gaap": gaap}})
    monkeypatch.setattr(date_window, "get_current_date", lambda: today)


@pytest.mark.unit
@pytest.mark.parametrize("filed, form, fp", [
    ("2026-02-20", "10-K", "FY"),
    ("2026-08-03", "10-Q", "Q2"),       # the third quarter's was due by mid-November
])
def test_a_feed_missing_recent_filings_leaves_a_run_for_today_to_the_next_vendor(monkeypatch, filed, form, fp):
    """SEC's data feed stopped at February for Citigroup, which has filed three
    quarters since; the old quarter would have read as the newest."""
    _filed_until(monkeypatch, filed, form, fp)
    with pytest.raises(NoMarketDataError, match=f"nothing filed since {filed}"):
        sec_edgar.get_balance_sheet("AAPL", "quarterly", "2026-12-29")


@pytest.mark.unit
def test_a_past_run_reads_such_a_feed_with_a_warning(monkeypatch):
    """No other vendor serves a past run, so the figures stay, marked as old."""
    _filed_until(monkeypatch, "2026-02-20", "10-K", "FY")
    out = sec_edgar.get_balance_sheet("AAPL", "quarterly", "2026-12-01")
    assert "5000" in out and "nothing filed since 2026-02-20" in out


@pytest.mark.unit
def test_a_third_quarter_is_known_by_its_nine_months_too(monkeypatch):
    """Filers mislabel it: NXP's was filed as its second quarter."""
    nine_months = _fact("2026-06-30", 1.0, "2026-08-10", form="10-Q", fp="Q2", start="2025-10-01")
    _filed_until(monkeypatch, "2026-08-10", "10-Q", "Q2", extra=[nine_months])
    assert "nothing filed since" not in sec_edgar.get_balance_sheet("AAPL", "quarterly", "2026-12-29")


@pytest.mark.unit
def test_an_earlier_years_nine_months_do_not_make_a_third_quarter(monkeypatch):
    """Simmons First's first-quarter report carried one, and hid a missing report."""
    earlier = _fact("2025-12-31", 1.0, "2026-08-10", form="10-Q", fp="Q1", start="2025-04-01")
    _filed_until(monkeypatch, "2026-08-10", "10-Q", "Q1", extra=[earlier])
    assert "nothing filed since" in sec_edgar.get_balance_sheet("AAPL", "quarterly", "2026-12-15")


@pytest.mark.unit
def test_other_filings_do_not_hide_a_missing_report(monkeypatch):
    proxy = _fact("2025-12-31", 1.0, "2026-12-20", form="DEF 14A")
    _filed_until(monkeypatch, "2026-02-20", "10-K", "FY", extra=[proxy])
    with pytest.raises(NoMarketDataError, match="nothing filed since 2026-02-20"):
        sec_edgar.get_balance_sheet("AAPL", "quarterly", "2026-12-29")


@pytest.mark.unit
@pytest.mark.parametrize("filed, form, fp, extra", [
    ("2026-10-28", "10-Q", "Q3", ()),
    ("2026-08-10", "10-Q", "Q3", ()),       # the annual report is due later than a quarter's
    ("2026-02-20", "20-F", "FY", ()),       # a foreign filer reports once a year
    ("2026-03-20", "20-F", "FY", [_fact("2026-06-30", 1.0, "2026-07-25", form="6-K")]),
])
def test_a_feed_in_step_with_the_filers_calendar_is_served_as_is(monkeypatch, filed, form, fp, extra):
    _filed_until(monkeypatch, filed, form, fp, extra=extra)
    out = sec_edgar.get_balance_sheet("AAPL", "annual" if form == "20-F" else "quarterly", "2026-12-29")
    assert "nothing filed since" not in out
