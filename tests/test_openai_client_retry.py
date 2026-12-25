"""Tests for OpenAIClient retry and timeout defaults (Ollama Cloud HTTP-500 fix).

Cloud providers occasionally return sustained transient 5xx bursts (e.g. Ollama
Cloud /v1/chat/completions). The default SDK ``max_retries=2`` with sub-second
backoff is useless against any sustained transient, and the default 10-minute
httpx timeout pins the single-concurrent-run lock when an upstream hangs.

These tests pin:
- Per-provider ``max_retries`` defaults (cloud=5, native openai=2).
- ``TRADINGAGENTS_LLM_MAX_RETRIES`` env override.
- Explicit kwarg wins over env wins over default.
- Default ``openai.Timeout(connect=10, read=120, write=10, pool=10)``.
- ``TRADINGAGENTS_LLM_READ_TIMEOUT`` env override (only the read field).
- Explicit ``timeout`` kwarg wins over env+default.
"""

from __future__ import annotations

import socket
import threading
import time
from contextlib import contextmanager

import openai
import pytest

# Bound before conftest's network block replaces it, for the localhost tests.
_CONNECT, _GETADDRINFO = socket.socket.connect, socket.getaddrinfo


def _client_module():
    """The live module. Never reload it: that rebinds its classes, and any test
    module that imported them at the top then holds stale ones."""
    import tradingagents.llm_clients.openai_client as mod
    return mod


def _build(provider: str, model: str = "gpt-4.1", **kwargs):
    """Construct a ChatOpenAI through OpenAIClient for the given provider.

    The default ``model`` is intentionally a non-reasoning model so the
    per-provider retry / timeout invariants exercised here are not
    perturbed by the per-model ``read_timeout_seconds`` overrides for
    reasoning models like ``kimi-k2-thinking``. Tests that need a
    reasoning model can pass ``model=`` explicitly.
    """
    mod = _client_module()
    client = mod.OpenAIClient(model=model, provider=provider, **kwargs)
    return client.get_llm()


@pytest.fixture(autouse=True)
def _clear_retry_env(monkeypatch):
    """Each test starts with no override env vars set."""
    monkeypatch.delenv("TRADINGAGENTS_LLM_MAX_RETRIES", raising=False)
    monkeypatch.delenv("TRADINGAGENTS_LLM_READ_TIMEOUT", raising=False)


class TestMaxRetriesDefault:
    def test_ollama_defaults_to_five(self, monkeypatch):
        monkeypatch.delenv("OLLAMA_API_KEY", raising=False)
        llm = _build("ollama")
        assert llm.max_retries == 5

    def test_xai_defaults_to_five(self, monkeypatch):
        monkeypatch.setenv("XAI_API_KEY", "test-key")
        llm = _build("xai")
        assert llm.max_retries == 5

    def test_deepseek_defaults_to_five(self, monkeypatch):
        monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")
        llm = _build("deepseek")
        assert llm.max_retries == 5

    def test_openrouter_defaults_to_five(self, monkeypatch):
        monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
        llm = _build("openrouter")
        assert llm.max_retries == 5

    def test_native_openai_defaults_to_two(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "test-key")
        llm = _build("openai")
        assert llm.max_retries == 2


class TestMaxRetriesEnvOverride:
    def test_env_overrides_cloud_default(self, monkeypatch):
        monkeypatch.delenv("OLLAMA_API_KEY", raising=False)
        monkeypatch.setenv("TRADINGAGENTS_LLM_MAX_RETRIES", "10")
        llm = _build("ollama")
        assert llm.max_retries == 10

    def test_env_overrides_native_default(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "test-key")
        monkeypatch.setenv("TRADINGAGENTS_LLM_MAX_RETRIES", "7")
        llm = _build("openai")
        assert llm.max_retries == 7


class TestMaxRetriesExplicitWins:
    def test_explicit_kwarg_wins_over_env(self, monkeypatch):
        monkeypatch.delenv("OLLAMA_API_KEY", raising=False)
        monkeypatch.setenv("TRADINGAGENTS_LLM_MAX_RETRIES", "10")
        llm = _build("ollama", max_retries=3)
        assert llm.max_retries == 3

    def test_explicit_kwarg_wins_over_default(self, monkeypatch):
        monkeypatch.delenv("OLLAMA_API_KEY", raising=False)
        llm = _build("ollama", max_retries=1)
        assert llm.max_retries == 1


class TestTimeoutDefault:
    def test_default_timeout_applied_for_ollama(self, monkeypatch):
        monkeypatch.delenv("OLLAMA_API_KEY", raising=False)
        llm = _build("ollama")
        t = llm.request_timeout
        assert isinstance(t, openai.Timeout)
        assert t.connect == 10.0
        assert t.read == 120.0
        assert t.write == 10.0
        assert t.pool == 10.0

    def test_default_timeout_applied_for_native_openai(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "test-key")
        llm = _build("openai")
        t = llm.request_timeout
        assert isinstance(t, openai.Timeout)
        assert t.connect == 10.0
        assert t.read == 120.0
        assert t.write == 10.0
        assert t.pool == 10.0


class TestTimeoutEnvOverride:
    def test_env_overrides_only_read_field(self, monkeypatch):
        monkeypatch.delenv("OLLAMA_API_KEY", raising=False)
        monkeypatch.setenv("TRADINGAGENTS_LLM_READ_TIMEOUT", "300")
        llm = _build("ollama")
        t = llm.request_timeout
        assert isinstance(t, openai.Timeout)
        assert t.read == 300.0
        assert t.connect == 10.0
        assert t.write == 10.0
        assert t.pool == 10.0


class TestTimeoutExplicitWins:
    def test_explicit_timeout_kwarg_wins(self, monkeypatch):
        monkeypatch.delenv("OLLAMA_API_KEY", raising=False)
        monkeypatch.setenv("TRADINGAGENTS_LLM_READ_TIMEOUT", "300")
        explicit = openai.Timeout(connect=1.0, read=2.0, write=3.0, pool=4.0)
        llm = _build("ollama", timeout=explicit)
        t = llm.request_timeout
        assert isinstance(t, openai.Timeout)
        assert t.connect == 1.0
        assert t.read == 2.0
        assert t.write == 3.0
        assert t.pool == 4.0


@contextmanager
def _local_server(on_connect):
    """A TCP server on localhost that hands each connection to ``on_connect``."""
    held = []
    with socket.socket() as srv:
        srv.bind(("127.0.0.1", 0))
        srv.listen()

        def serve():
            while True:
                try:
                    conn, _ = srv.accept()
                except OSError:
                    return
                held.append(conn)
                on_connect(conn)

        threading.Thread(target=serve, daemon=True).start()
        try:
            yield f"http://127.0.0.1:{srv.getsockname()[1]}/v1"
        finally:
            for conn in held:
                conn.close()


class TestAgainstARealConnection:
    """The tests above read back the timeout object we set. These make a real
    HTTP request, because the object must also be one the OpenAI SDK's own HTTP
    library accepts: when the SDK moved from httpx to httpx2, an
    ``httpx.Timeout`` ended up refused, and every model call would have failed.
    """

    @pytest.fixture(autouse=True)
    def _allow_localhost_only(self, _no_network, monkeypatch):
        refused_connect, refused_lookup = socket.socket.connect, socket.getaddrinfo
        monkeypatch.setattr(socket.socket, "connect", lambda sock, address: (
            _CONNECT if address[0] == "127.0.0.1" else refused_connect)(sock, address))
        monkeypatch.setattr(socket, "getaddrinfo", lambda host, *a, **k: (
            _GETADDRINFO if host == "127.0.0.1" else refused_lookup)(host, *a, **k))

    def test_read_timeout_ends_a_call_the_server_never_answers(self, monkeypatch):
        monkeypatch.setenv("TRADINGAGENTS_LLM_READ_TIMEOUT", "0.5")
        with _local_server(lambda conn: None) as url:
            llm = _build("ollama", base_url=url, max_retries=0)
            start = time.monotonic()
            with pytest.raises(openai.APITimeoutError):
                llm.invoke("hi")
        assert time.monotonic() - start < 8  # below the 10s connect/write/pool limits

    @pytest.mark.parametrize("streaming", [False, True])
    def test_dropped_connection_raises_an_error_the_graph_retries(self, streaming):
        from tradingagents.graph.trading_graph import _TRANSIENT_RETRY_POLICY

        requests = []

        def drop_mid_response(conn):
            requests.append(conn.recv(65536))
            conn.sendall(
                b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\n"
                b"Transfer-Encoding: chunked\r\n\r\n40\r\ndata: {"
            )
            conn.close()

        with _local_server(drop_mid_response) as url:
            llm = _build("ollama", base_url=url, max_retries=0)
            llm.streaming = streaming
            with pytest.raises(_TRANSIENT_RETRY_POLICY.retry_on):
                llm.invoke("hi")
        assert len(requests) == 1  # the call got through, then was cut off
