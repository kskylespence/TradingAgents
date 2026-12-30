"""Whether a run has a market to analyse, asked before it starts.

With no prices, every tool of a run answers "no data", and the agents still
write a report and a rating, at the full cost of a run. One price request finds
a mistyped or delisted symbol first.
"""

from __future__ import annotations

import asyncio
import logging
import re
from datetime import date, timedelta

from fastapi import HTTPException, status

from tradingagents.dataflows.date_window import latest_run_date
from tradingagents.dataflows.router import route_to_vendor

log = logging.getLogger(__name__)

#: Days of prices asked for, up to the analysis date. The price tool itself
#: refuses a latest row more than 10 days old, so more would find nothing new.
LOOK_BACK_DAYS = 14

#: A vendor slower than this says nothing about the symbol; the run may start.
TIMEOUT_SECONDS = 20.0


def _reason(answer: str) -> str:
    """The router's own reason, such as how old the latest price is; "" without one."""
    given = re.search(r"from any configured vendor \((.+)\)\. The symbol may", answer)
    return given[1] if given else ""


async def require_market_data(ticker: str, analysis_date: date) -> None:
    """Raise a 400 when no vendor has a price for ``ticker`` near ``analysis_date``.

    Only a vendor's own answer that it has nothing refuses the run. One that is
    down, slow or not configured has not answered, so the run is let through.
    """
    day = f"{analysis_date:%Y-%m-%d}"
    if day > latest_run_date():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"The analysis date {day} is in the future.")
    try:
        start = f"{analysis_date - timedelta(days=LOOK_BACK_DAYS):%Y-%m-%d}"
        answer = await asyncio.wait_for(
            asyncio.to_thread(route_to_vendor, "get_stock_data", ticker, start, day), TIMEOUT_SECONDS)
    except Exception as exc:  # noqa: BLE001 — the check must not stop a run it cannot judge
        log.warning("market_check.unanswered", extra={"error": type(exc).__name__})
        return
    if str(answer).startswith("NO_DATA_AVAILABLE"):
        reason = _reason(answer)
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"No market data for this symbol: {ticker} has no price on or shortly before {day}"
            + (f" ({reason}). " if reason else ". ")
            + "Check the spelling and the exchange suffix (for example VOD.L or 7203.T), "
            "or pick a date nearer its last trading day.",
        )
