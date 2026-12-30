"""Company statements as they were filed, from SEC EDGAR.

Every other fundamentals vendor serves a period's current value and cuts the
statement at the fiscal period end. That is two claims a run should not make: a
period that has ended is not public until the company files, weeks later, and a
figure that was later restated is not what investors saw at the time.

EDGAR reports every fact with the date it was filed, so a run dated ``as_of_date``
serves exactly what was on file by then, restatements included at the vintage
that was current: Apple's 2008 total assets read 39.6B until the 2010 amendment
restated them to 36.2B.

Access needs no key or account, only a User-Agent identifying the caller, which
SEC requires and refuses requests without. US filers only: anything absent from
EDGAR's ticker map falls through to the next configured vendor.
"""

from __future__ import annotations

import json
import logging
import math
import os
import time
from collections import Counter
from datetime import date, datetime
from pathlib import Path

import requests

from tradingagents import __version__
from tradingagents.dataflows.config import get_config
from tradingagents.dataflows.date_window import is_historical
from tradingagents.dataflows.errors import NoMarketDataError, VendorUnavailableError
from tradingagents.dataflows.files import replace_file
from tradingagents.dataflows.symbols import dash_share_class

logger = logging.getLogger(__name__)

_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
_FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"

# A filing history only changes when something new is filed, so one fetch per
# company per day serves every date a run asks about.
_CACHE_TTL_SECONDS = 24 * 60 * 60

# Line items, each with the tags filers use for it, best first. First match wins
# and values are never summed across tags: a company reporting revenue under two
# tags would otherwise be counted twice. Tags grouped in a tuple of their own
# report one line, some of them only a part of it; ``_better`` chooses.
_Tags = tuple[str | tuple[str, ...], ...]
_STATEMENTS: dict[str, list[tuple[str, _Tags]]] = {
    "balance_sheet": [
        ("Total Assets", ("Assets",)),
        ("Current Assets", ("AssetsCurrent",)),
        ("Cash and Equivalents", ("CashAndCashEquivalentsAtCarryingValue",)),
        ("Total Liabilities", ("Liabilities",)),
        ("Current Liabilities", ("LiabilitiesCurrent",)),
        ("Stockholders Equity", ("StockholdersEquity",
                                 "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest")),
    ],
    "income_statement": [
        # Most companies' total is one of these. For a bank or card company it is
        # often net of interest expense, and its contract revenue only its fees.
        ("Revenue", (("RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues",
                      "RevenuesNetOfInterestExpense"),
                     "SalesRevenueNet")),
        ("Cost of Revenue", ("CostOfRevenue", "CostOfGoodsAndServicesSold")),
        ("Gross Profit", ("GrossProfit",)),
        ("Operating Income", ("OperatingIncomeLoss",)),
        ("Net Income", ("NetIncomeLoss",)),
        ("Diluted EPS", ("EarningsPerShareDiluted",)),
    ],
    "cashflow": [
        ("Operating Cash Flow", ("NetCashProvidedByUsedInOperatingActivities",
                                 "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations")),
        ("Investing Cash Flow", ("NetCashProvidedByUsedInInvestingActivities",)),
        ("Financing Cash Flow", ("NetCashProvidedByUsedInFinancingActivities",)),
        ("Capital Expenditure", ("PaymentsToAcquirePropertyPlantAndEquipment",
                                 "PaymentsToAcquireProductiveAssets")),
    ],
}

# A statement's figures cover a span: a quarter is about 90 days, a year about
# 365. One filing reports both the quarter and the year to date under the same
# end date, so a match on the end date alone can report half a year as a quarter.
_SPANS = {"quarterly": (60, 115), "annual": (300, 400)}

# A 10-Q's cash flows are often filed only year to date. A quarterly table takes
# the quarter where filed, else the span to date, named in the column; it never
# subtracts one filing from another, which would give a figure no filing states.
_YEAR_TO_DATE = ((150, 200, 6), (240, 290, 9))

# A fiscal year is a period an annual report covers. A 10-Q balance has no span
# to reject, and some filers' 10-Qs report twelve-month totals that pass the span
# check, so either would read as a fiscal year. The value is still the latest
# filing of any form: a recast after a split or spin-off counts from its filing.
_ANNUAL_FORMS = ("10-K", "20-F", "40-F")

# The longest a filer's newest report can be behind a run before the next one is
# missing. A US filer reports each quarter, but its annual report comes up to four
# months after its third quarter's; a foreign one may report only once a year.
_REPORT_FORMS = ("10-Q", "10-K", "20-F", "40-F")
_MAX_REPORT_GAP_DAYS = 110
_MAX_GAP_BEFORE_ANNUAL_DAYS = 150
_MAX_FOREIGN_GAP_DAYS = 430


def _user_agent() -> str:
    """Who SEC sees. No account or key exists; callers identify themselves.

    www.sec.gov, which serves the ticker map, refuses a User-Agent carrying no
    contact address: a client name alone or with a project URL gets 403, one
    with an address gets 200. So the default carries a placeholder address and
    the package version. Set SEC_EDGAR_USER_AGENT to your own name and address
    so SEC can reach you about your traffic rather than the project.
    """
    configured = os.getenv("SEC_EDGAR_USER_AGENT", "").strip()
    return configured or f"TradingAgents/{__version__} (contact@example.com)"




def _fetch_json(url: str) -> dict:
    """Read a public EDGAR document, respecting SEC's identification rule."""
    try:
        response = requests.get(url, headers={"User-Agent": _user_agent()}, timeout=30)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as exc:
        status = getattr(getattr(exc, "response", None), "status_code", None)
        # Every failure here is "this vendor cannot serve it now", so the router
        # moves on instead of seeing a transport exception it has no rule for.
        raise VendorUnavailableError(f"SEC EDGAR request failed ({status or type(exc).__name__})") from exc
    except ValueError as exc:
        raise VendorUnavailableError("SEC EDGAR returned an unreadable response") from exc


def _cached_json(url: str, name: str) -> dict:
    path = Path(get_config()["data_cache_dir"]) / "sec_edgar" / name
    if path.exists() and time.time() - path.stat().st_mtime < _CACHE_TTL_SECONDS:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            pass  # a truncated file is a miss, not a failure
    data = _fetch_json(url)
    path.parent.mkdir(parents=True, exist_ok=True)
    replace_file(path, lambda temp: Path(temp).write_text(json.dumps(data), encoding="utf-8"))
    return data


def cik_for(ticker: str) -> str | None:
    """The filer's CIK, or None when the ticker is not a US filer."""
    table = _cached_json(_TICKERS_URL, "company_tickers.json")
    wanted = dash_share_class(ticker.strip().upper())
    for entry in table.values():
        if entry.get("ticker", "").upper() == wanted:
            return f"{int(entry['cik_str']):010d}"
    return None


def _span_index(fact: dict, spans: tuple[tuple[int, int], ...]) -> int | None:
    """Which of ``spans`` a duration fact covers (0 for an instant fact), or None."""
    if "start" not in fact:
        return 0
    days = (date.fromisoformat(fact["end"]) - date.fromisoformat(fact["start"])).days
    return next((i for i, (low, high) in enumerate(spans) if low <= days <= high), None)


def _as_of(facts: dict, tags: _Tags, as_of_date: str, spans: tuple[tuple[int, int], ...],
           forms: tuple[str, ...] = ()) -> tuple[dict, str]:
    """({(period end, span index): value}, unit) for the tags the filer reports, as known then.

    A period reported more than once takes its latest filing on or before the
    date, so an amendment counts from the day it was filed and not before. The
    unit comes from the filing: most lines are USD, earnings per share are
    USD/shares, and scaling those alike would print a real figure as zero. A
    duration fact (revenue, cash flow) must cover one of ``spans``; an instant
    fact (a balance) has no span and serves any.

    Within a group of tags ``_better`` chooses.
    """
    found, unit = _facts_as_of(facts, tags, as_of_date, spans, forms)
    return {key: candidates[0]["val"] for key, candidates in found.items()}, unit


def _better(fact: dict, held: dict) -> bool:
    """Whether ``fact`` states a period's line rather than ``held``, from another tag.

    One figure over twice the other is the whole and the other a part of it: a
    bank's fees, or a lender's margin after losses. Otherwise they are two
    statements of the whole, and the later filing's counts, since it can be a
    restatement; of one filing's, the larger.
    """
    low, high = sorted((fact["val"], held["val"]))
    if high <= 2 * low and fact["filed"] != held["filed"]:
        return fact["filed"] > held["filed"]
    return fact["val"] > held["val"]


def _currency(unit: str) -> str | None:
    """The currency of ``USD`` or ``USD/shares``; None for a unit that names none."""
    code = unit.partition("/")[0]
    return code if len(code) == 3 and code.isupper() else None


def _filing_currency(facts: dict, as_of_date: str) -> str | None:
    """The currency most figures of the newest report are in: the filer's own.

    Some add dollar figures for their latest year, as a convenience to readers.
    """
    newest, counts = "", Counter()
    for tag in facts.values():
        for unit, unit_values in tag["units"].items():
            for fact in unit_values:
                if newest <= fact["filed"] <= as_of_date and (fact.get("form") or "").startswith(_REPORT_FORMS):
                    if fact["filed"] > newest:
                        newest, counts = fact["filed"], Counter()
                    counts[_currency(unit)] += 1
    counts.pop(None, None)
    return counts.most_common(1)[0][0] if counts else None


def _line_currency(facts: dict, tags: list[str], as_of_date: str, spans: tuple[tuple[int, int], ...],
                   forms: tuple[str, ...]) -> str | None:
    """The currency to state a line in: the filer's own where the line has it,
    else its newest period's. None when no unit of the line names one."""
    newest: dict[str, str] = {}
    for tag in tags:
        for unit, unit_values in (facts.get(tag) or {}).get("units", {}).items():
            currency = _currency(unit)
            ends = [fact["end"] for fact in unit_values
                    if fact["filed"] <= as_of_date and _span_index(fact, spans) is not None
                    and (not forms or fact.get("form", "").startswith(forms))]
            if currency and ends:
                newest[currency] = max(ends + [newest.get(currency, "")])
    if len(newest) > 1 and (own := _filing_currency(facts, as_of_date)) in newest:
        return own
    return max(newest, key=newest.get, default=None)


def _facts_as_of(facts: dict, tags: _Tags, as_of_date: str, spans: tuple[tuple[int, int], ...],
                 forms: tuple[str, ...] = ()) -> tuple[dict[tuple[str, int], list[dict]], str]:
    """``_as_of``, with the facts themselves: the chosen one of each period, then
    those the rest of its group of tags reports.

    A line is in one currency. A period filed only in another one is left out
    rather than mislabelled, and so is a figure whose period was filed again
    later in another one, since that can be a restatement.
    """
    groups = [(entry,) if isinstance(entry, str) else entry for entry in tags]
    currency = _line_currency(facts, [tag for group in groups for tag in group], as_of_date, spans, forms)
    chosen: dict[tuple[str, int], list[dict]] = {}
    # Tags are tried in order and a period keeps the first one that reports it:
    # filers renamed lines over the years, so one tag covers only part of the
    # history. Values are never added across tags, which would double count.
    for group in groups:
        found: dict[tuple[str, int], list[dict]] = {}
        for tag in group:
            of_tag: dict[tuple[str, int], dict] = {}
            elsewhere: dict[tuple[str, int], str] = {}   # when a period was last filed in another currency
            # An amount per share before a bare one, and a unit that names no
            # currency last: a period keeps the first unit that reports it.
            by_unit = sorted((facts.get(tag) or {}).get("units", {}).items(),
                             key=lambda item: (_currency(item[0]) is None, "/" not in item[0]))
            for unit, unit_values in by_unit:
                latest: dict[tuple[str, int], dict] = {}
                covered: set[tuple[str, int]] = set()   # periods a filing of ``forms`` reports
                for fact in unit_values:
                    index = _span_index(fact, spans)
                    key = (fact["end"], index)
                    if fact["filed"] > as_of_date or index is None or key in chosen:
                        continue
                    if _currency(unit) not in (None, currency):
                        elsewhere[key] = max(fact["filed"], elsewhere.get(key, ""))
                        continue
                    if key in of_tag:
                        continue
                    if not forms or fact.get("form", "").startswith(forms):
                        covered.add(key)
                    seen = latest.get(key)
                    if seen is None or fact["filed"] >= seen["filed"]:
                        latest[key] = fact
                of_tag.update({key: fact | {"unit": unit} for key, fact in latest.items() if key in covered})
            for key, fact in of_tag.items():
                if elsewhere.get(key, "") > fact["filed"]:
                    continue
                others = found.setdefault(key, [])
                others.insert(0 if not others or _better(fact, others[0]) else len(others), fact)
        chosen.update(found)
    if not chosen:
        return {}, "USD"
    newest_first = [facts_of[0]["unit"] for _, facts_of in
                    sorted(chosen.items(), key=lambda item: (item[0][0], -item[0][1]), reverse=True)]
    return dict(sorted(chosen.items())), next((unit for unit in newest_first if _currency(unit)), newest_first[0])


def _check_revenue(us_gaap: dict, tags: _Tags, as_of_date: str, spans: tuple[tuple[int, int], ...],
                   forms: tuple[str, ...]) -> tuple[tuple[dict, str], list[str]]:
    """The revenue line as ``_as_of`` gives it, less what is no total, and notes on it.

    Some banks tag only their fees as revenue and no total. Beside the interest
    and other income they also tag, that shows, and the cell is left blank:
    printed, it stood below net income.
    """
    found, unit = _facts_as_of(us_gaap, tags, as_of_date, spans, forms)
    interest, _ = _as_of(us_gaap, ("InterestIncomeExpenseNet",), as_of_date, spans, forms)
    after_losses, _ = _as_of(
        us_gaap, ("InterestIncomeExpenseAfterProvisionForLoanLoss",), as_of_date, spans, forms)
    other, _ = _as_of(us_gaap, ("NoninterestIncome",), as_of_date, spans, forms)
    # A total can be stated before or after loan losses, so the smaller is the test.
    fees_only = {key for key, facts in found.items() if key in interest and key in other
                 and facts[0]["val"] < 0.9 * (min(interest[key], after_losses.get(key, interest[key])) + other[key])}
    values = {key: facts[0]["val"] for key, facts in found.items() if key not in fees_only}
    notes = []
    if values and unit == "USD":
        # No rule picks the statement's own line for every filer, so a close
        # second figure for the newest period, from the same filing, is named.
        newest = max(values, key=lambda key: (key[0], -key[1]))
        fact, *others = found[newest]
        notes += [f"The same filing also gives Revenue as {_millions(other['val'])} for {newest[0]}: "
                  "it may be a part of it, or before or after eliminations"
                  for other in others[:1] if other["filed"] == fact["filed"]
                  and fact["val"] <= 2 * other["val"] <= 1.99 * fact["val"]]
    if fees_only:
        notes.append("Revenue is left blank where this filer tags only its fees and no total")
    return (values, unit), notes


def _feed_gap(us_gaap: dict, as_of_date: str) -> str | None:
    """What is wrong when the feed lacks filings due by ``as_of_date``, else None.

    SEC's feed can stop for one company while it goes on filing, and its last
    quarter there would read as the newest.
    """
    # Other forms carry facts too, a proxy statement for one, and are no report.
    reported = [fact for tag in us_gaap.values() for unit in tag["units"].values() for fact in unit
                if fact["filed"] <= as_of_date and (fact.get("form") or "").startswith(_REPORT_FORMS)]
    if not reported:
        return None
    filed, form = max((fact["filed"], fact["form"]) for fact in reported)
    limit = _MAX_REPORT_GAP_DAYS
    if form.startswith(("20-F", "40-F")):
        limit = _MAX_FOREIGN_GAP_DAYS
    elif form.startswith("10-Q") and any(
        # Filers mislabel the quarter, so nine months that just ended count as well.
        fact.get("fp") == "Q3" or (fact.get("start") and _span_index(fact, ((240, 290),)) == 0
                                   and (date.fromisoformat(filed) - date.fromisoformat(fact["end"])).days <= 100)
        for fact in reported if fact["filed"] == filed
    ):
        limit = _MAX_GAP_BEFORE_ANNUAL_DAYS
    if (date.fromisoformat(as_of_date) - date.fromisoformat(filed)).days <= limit:
        return None
    return (f"SEC's data feed has nothing filed since {filed}: a later report is late or missing "
            f"from it, so these may not be the latest figures")


def _statement(kind: str, ticker: str, freq: str, as_of_date: str, title: str) -> str:
    as_of_date = as_of_date or datetime.now().strftime("%Y-%m-%d")
    cik = cik_for(ticker)
    if cik is None:
        raise NoMarketDataError(ticker, ticker, "not a US SEC filer")

    facts = _cached_json(_FACTS_URL.format(cik=cik), f"CIK{cik}.json")
    us_gaap = (facts.get("facts") or {}).get("us-gaap")
    if not us_gaap:
        raise NoMarketDataError(ticker, ticker, "US filer with no us-gaap facts")

    # A run for today can get current figures from the next vendor; a past run
    # cannot, so it keeps these, marked as old.
    gap = _feed_gap(us_gaap, as_of_date)
    if gap and not is_historical(as_of_date):
        raise NoMarketDataError(ticker, ticker, gap)

    quarterly = freq.lower() == "quarterly"
    if quarterly:
        spans = (_SPANS["quarterly"], *((low, high) for low, high, _ in _YEAR_TO_DATE))
        names = ["", *(f" ({months} months)" for _, _, months in _YEAR_TO_DATE)]
    else:
        spans, names = (_SPANS["annual"],), [""]
    forms = () if quarterly else _ANNUAL_FORMS
    lines = {label: _as_of(us_gaap, tags, as_of_date, spans, forms) for label, tags in _STATEMENTS[kind]}
    notes = []
    if kind == "income_statement":
        lines["Revenue"], notes = _check_revenue(
            us_gaap, dict(_STATEMENTS[kind])["Revenue"], as_of_date, spans, forms)
    # Each row takes the shortest span it reports for a period, and a column
    # holds one span of one period, so a row filed only to date keeps its figure
    # beside a row filed by quarter.
    chosen = {label: {} for label in lines}
    for label, (values, _) in lines.items():
        for end, index in values:
            chosen[label][end] = min(index, chosen[label].get(end, index))
    periods = sorted({(end, index) for spans_of in chosen.values() for end, index in spans_of.items()})
    if not periods:
        raise NoMarketDataError(ticker, ticker, f"no {freq} {title.lower()} filed by {as_of_date}")
    tagged = {label: line for label, line in lines.items() if line[0]}
    # A line with notes of its own is tagged, even where every cell is left blank.
    untagged = [label for label in lines if label not in tagged and not (label == "Revenue" and notes)]
    header = (
        f"# {title} for {ticker.upper()} ({freq}), USD in millions unless the column says otherwise\n"
        f"# SEC EDGAR facts filed on or before {as_of_date}, at the values filed then\n"
        + (f"# Warning: {gap}\n" if gap else "")
        + "".join(f"# {note}\n" for note in notes)
        + (f"# Not tagged by this filer: {', '.join(untagged)}\n" if untagged else "")
        + "\n"
    )
    # One row per period, so every figure sits beside its own date: across a
    # filer's whole history a row per line item ran to dozens of columns and was
    # read a column off (#1517).
    rows = [",".join(["Period"] + [label if unit == "USD" else f"{label} ({unit})"
                                   for label, (_, unit) in tagged.items()])]
    for end, index in periods:
        cells = []
        for label, (values, unit) in tagged.items():
            value = values.get((end, index)) if chosen[label].get(end) == index else None
            cells.append("" if value is None else _millions(value) if unit == "USD" else f"{value:.2f}")
        rows.append(",".join([end + names[index]] + cells))
    return header + "\n".join(rows) + "\n"


def _millions(value: float) -> str:
    """USD in millions; under a million, three significant digits, so it is not printed as 0.

    Plain numbers: a thousands separator would split the CSV field.
    """
    millions = value / 1e6
    if millions == 0 or abs(millions) >= 1:
        return f"{millions:.0f}"
    return f"{millions:.{2 - math.floor(math.log10(abs(millions)))}f}"


def get_balance_sheet(ticker: str, freq: str = "quarterly", as_of_date: str | None = None) -> str:
    """Balance sheet as filed on or before ``as_of_date``."""
    return _statement("balance_sheet", ticker, freq, as_of_date, "Balance Sheet")


def get_income_statement(ticker: str, freq: str = "quarterly", as_of_date: str | None = None) -> str:
    """Income statement as filed on or before ``as_of_date``.

    A fourth quarter is never derived: filers report it only inside the annual
    figure, and subtracting three separately filed quarters would invent a number
    with no filing date behind it.
    """
    return _statement("income_statement", ticker, freq, as_of_date, "Income Statement")


def get_cashflow(ticker: str, freq: str = "quarterly", as_of_date: str | None = None) -> str:
    """Cash flow statement as filed on or before ``as_of_date``."""
    return _statement("cashflow", ticker, freq, as_of_date, "Cash Flow Statement")
