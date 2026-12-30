"""Tests for the shared run_observer chunk-routing module."""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from typing import Any

import pytest

from tradingagents.run_observer import (
    RunObserver,
    classify_message_type,
    extract_content_string,
    format_tool_args,
    stream_run,
)


class _RecordingObserver(RunObserver):
    def __init__(self) -> None:
        self.statuses: list[tuple[str, str]] = []
        self.messages: list[tuple[str, str, str]] = []
        self.tool_calls: list[tuple[str, Any, str]] = []
        self.report_sections: list[tuple[str, str]] = []
        self.investment_debates: list[tuple] = []
        self.risk_debates: list[tuple] = []
        self.completed = False
        self.cancelled = False

    def on_agent_status(self, agent, status):
        self.statuses.append((agent, status))

    def on_message(self, msg_type, content, timestamp):
        self.messages.append((msg_type, content, timestamp))

    def on_tool_call(self, tool_name, args, timestamp):
        self.tool_calls.append((tool_name, args, timestamp))

    def on_report_section(self, section, content):
        self.report_sections.append((section, content))

    def on_investment_debate(self, bull, bear, judge):
        self.investment_debates.append((bull, bear, judge))

    def on_risk_debate(self, aggressive, conservative, neutral, judge):
        self.risk_debates.append((aggressive, conservative, neutral, judge))

    def on_completed(self):
        self.completed = True

    def on_cancelled(self):
        self.cancelled = True


def _fake_graph(chunks: list[dict[str, Any]]) -> Any:
    """Build a minimal stand-in for TradingAgentsGraph that yields chunks."""

    inner = SimpleNamespace(
        stream=lambda init_state, **kwargs: iter(chunks),
    )
    return SimpleNamespace(graph=inner)


class _Interrupted(Exception):
    pass


class _Stopped(dict):
    """A chunk that ends the stream with an error, as a failing model does."""

    def get(self, *args):
        raise _Interrupted


@pytest.mark.unit
class StreamRunChunkRoutingTests(unittest.TestCase):
    def test_market_report_chunk_marks_market_completed_and_advances(self):
        observer = _RecordingObserver()
        chunks = [{"market_report": "AAPL is up"}]
        final = stream_run(
            _fake_graph(chunks),
            init_state={},
            args={},
            observer=observer,
            selected_analysts=["market", "news"],
        )

        # Final state merges chunks.
        self.assertEqual(final["market_report"], "AAPL is up")

        # Report section was forwarded.
        self.assertIn(("market_report", "AAPL is up"), observer.report_sections)

        # Market Analyst marked completed; News Analyst becomes the next active.
        self.assertIn(("Market Analyst", "completed"), observer.statuses)
        self.assertIn(("News Analyst", "in_progress"), observer.statuses)

    def test_signal_processor_called_with_final_decision(self):
        observer = _RecordingObserver()
        chunks = [{"final_trade_decision": "BUY"}]
        called_with: list[str] = []
        stream_run(
            _fake_graph(chunks),
            init_state={},
            args={},
            observer=observer,
            selected_analysts=["market"],
            signal_processor=lambda decision: called_with.append(decision),
        )
        self.assertEqual(called_with, ["BUY"])

    def test_cancel_event_short_circuits_loop(self):
        observer = _RecordingObserver()

        class _Cancel:
            def __init__(self) -> None:
                self.count = 0

            def is_set(self) -> bool:
                self.count += 1
                return self.count > 1  # cancel after the first chunk

        chunks = [
            {"market_report": "first"},
            {"news_report": "second"},
        ]
        stream_run(
            _fake_graph(chunks),
            init_state={},
            args={},
            observer=observer,
            selected_analysts=["market", "news"],
            cancel_event=_Cancel(),
        )

        self.assertTrue(observer.cancelled)
        # First chunk processed, second was short-circuited by cancel.
        self.assertIn(("market_report", "first"), observer.report_sections)
        self.assertNotIn(("news_report", "second"), observer.report_sections)

    def _stream(self, *chunks, finish=True):
        """Statuses are read as the page has them; ``finish=False`` looks before the run ends."""
        observer = _RecordingObserver()
        if not finish:
            chunks = (*chunks, _Stopped())
            with pytest.raises(_Interrupted):
                stream_run(_fake_graph(list(chunks)), init_state={}, args={}, observer=observer,
                           selected_analysts=["market"])
            return observer
        stream_run(_fake_graph(list(chunks)), init_state={}, args={}, observer=observer,
                   selected_analysts=["market"])
        return observer

    # The graph streams whole states, so everything written so far comes again
    # with every later step.
    BULL = {"market_report": "m", "investment_debate_state": {"bull_history": "Bull: up"}}
    BEAR = {"market_report": "m",
            "investment_debate_state": {"bull_history": "Bull: up", "bear_history": "Bear: down"}}
    PLAN = {**BEAR, "investment_plan": "**Recommendation**: Buy"}
    TRADE = {**PLAN, "trader_investment_plan": "Buy 5%"}
    RISK = {**TRADE, "risk_debate_state": {
        "aggressive_history": "Aggressive: more", "conservative_history": "Conservative: less",
        "neutral_history": "Neutral: some"}}
    DONE = {**RISK, "final_trade_decision": "**Rating**: Overweight"}

    def test_the_decision_is_the_portfolio_managers_and_sent_once(self):
        observer = self._stream(self.BULL, self.BEAR, self.PLAN, self.TRADE, self.RISK, self.DONE, self.DONE)
        sent = [text for section, text in observer.report_sections if section == "final_trade_decision"]
        self.assertEqual(sent, ["**Rating**: Overweight"])
        self.assertEqual(observer.risk_debates[-1],
                         ("Aggressive: more", "Conservative: less", "Neutral: some", "**Rating**: Overweight"))

    def test_the_investment_plan_is_the_research_managers_and_sent_once(self):
        observer = self._stream(self.BULL, self.BEAR, self.PLAN, self.TRADE, self.RISK)
        sent = [text for section, text in observer.report_sections if section == "investment_plan"]
        self.assertEqual(sent, ["**Recommendation**: Buy"])
        self.assertEqual(observer.investment_debates[-1], ("Bull: up", "Bear: down", "**Recommendation**: Buy"))

    def test_no_decision_is_shown_while_the_debate_is_on(self):
        observer = self._stream(self.BULL, self.BEAR, self.PLAN, self.TRADE, self.RISK, finish=False)
        self.assertNotIn("final_trade_decision", dict(observer.report_sections))
        self.assertNotIn(("Portfolio Manager", "completed"), observer.statuses)

    def test_the_plan_hands_over_to_the_trader(self):
        statuses = self._stream(self.BULL, self.BEAR, self.PLAN, finish=False).statuses
        for agent in ("Bull Researcher", "Bear Researcher", "Research Manager"):
            self.assertIn((agent, "completed"), statuses)
        self.assertEqual(dict(statuses)["Trader"], "in_progress")

    def test_the_debaters_are_shown_at_work(self):
        self.assertEqual(
            {a: s for a, s in dict(self._stream(self.BULL, finish=False).statuses).items() if "Research" in a},
            {"Bull Researcher": "in_progress", "Bear Researcher": "in_progress",
             "Research Manager": "in_progress"})
        at_work = dict(self._stream(self.BULL, self.BEAR, self.PLAN, self.TRADE, self.RISK, finish=False).statuses)
        for agent in ("Aggressive Analyst", "Conservative Analyst", "Neutral Analyst"):
            self.assertEqual(at_work[agent], "in_progress")

    def test_a_manager_who_answers_nothing_leaves_no_agent_running(self):
        statuses = dict(self._stream(self.BULL, self.BEAR, self.RISK | {"investment_plan": ""}).statuses)
        self.assertEqual(set(statuses.values()), {"completed"})
        self.assertEqual(len(statuses), 9)

    def test_a_cancelled_run_leaves_its_agents_as_they_were(self):
        observer = _RecordingObserver()
        polls = iter([False, False, True])
        cancel = SimpleNamespace(is_set=lambda: next(polls))
        stream_run(_fake_graph([self.BULL, self.BEAR, self.PLAN]), init_state={}, args={}, observer=observer,
                   selected_analysts=["market"], cancel_event=cancel)
        self.assertTrue(observer.cancelled)
        self.assertEqual(dict(observer.statuses)["Research Manager"], "in_progress")

    def test_every_agent_ends_completed_and_none_goes_back(self):
        statuses = self._stream(
            self.BULL, self.BEAR, self.PLAN, self.TRADE, self.RISK, self.DONE, self.DONE).statuses
        self.assertEqual(set(dict(statuses).values()), {"completed"})
        self.assertEqual(len(dict(statuses)), 9)      # one analyst, then the fixed eight
        finished = set()
        for agent, status in statuses:
            self.assertFalse(agent in finished and status != "completed", f"{agent} went back to {status}")
            if status == "completed":
                finished.add(agent)


@pytest.mark.unit
class HelperTests(unittest.TestCase):
    def test_format_tool_args_truncates_long_strings(self):
        long = "a" * 200
        self.assertEqual(len(format_tool_args(long)), 80)
        self.assertTrue(format_tool_args(long).endswith("..."))

    def test_extract_content_string_handles_text_part_lists(self):
        content = [
            {"type": "text", "text": "hello"},
            {"type": "text", "text": "world"},
        ]
        self.assertEqual(extract_content_string(content), "hello world")

    def test_extract_content_string_returns_none_for_empty(self):
        self.assertIsNone(extract_content_string(""))
        self.assertIsNone(extract_content_string(None))
        self.assertIsNone(extract_content_string("{}"))

    def test_classify_message_type_recognises_continue_as_control(self):
        from langchain_core.messages import HumanMessage

        msg = HumanMessage(content="Continue")
        self.assertEqual(classify_message_type(msg), ("Control", "Continue"))


if __name__ == "__main__":
    unittest.main()
