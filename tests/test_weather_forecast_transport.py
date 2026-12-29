"""The city lookup must only send the OpenWeather API key over HTTPS."""

import builtins
import json
import sys
import types
from pathlib import Path
from urllib.parse import urlsplit

import pytest
import requests
from requests.adapters import HTTPAdapter

NOTEBOOK = (
    Path(__file__).resolve().parents[1]
    / "OpenWeather_API_Application_Development_Modified.ipynb"
)
API_KEY_ENV = "OPEN_WEATHER_API_KEY"
PLACEHOLDER_API_KEY = "PLACEHOLDER_OPEN_WEATHER_API_KEY"
CITY = "Quito"
PROXY_ENV_VARS = (
    "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY",
    "http_proxy", "https_proxy", "all_proxy", "no_proxy",
)


def _code_cells():
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    for cell in notebook["cells"]:
        if cell.get("cell_type") != "code":
            continue
        source = cell.get("source", "")
        if isinstance(source, list):
            source = "".join(source)
        if source.strip():
            yield source


def _answer(prompt=""):
    return "2024-01-01" if "date" in str(prompt).lower() else CITY


@pytest.fixture
def sent_requests(monkeypatch, tmp_path):
    """Run the notebook's code cells and record every request handed to the transport."""
    for name in ("pandas", "numpy", "seaborn", "matplotlib", "matplotlib.pyplot"):
        monkeypatch.setitem(sys.modules, name, types.ModuleType(name))
    for name in PROXY_ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv(API_KEY_ENV, PLACEHOLDER_API_KEY)
    (tmp_path / "MY_API_KEYS.env").write_text(
        f"{API_KEY_ENV}={PLACEHOLDER_API_KEY}\n", encoding="utf-8"
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(builtins, "input", _answer)

    sent = []

    def record_send(adapter, request, **kwargs):
        sent.append(request)
        response = requests.Response()
        response.status_code = 200
        response.url = request.url
        response.request = request
        response._content = b"{}"
        return response

    monkeypatch.setattr(HTTPAdapter, "send", record_send)

    namespace = {"__name__": "__main__"}
    for source in _code_cells():
        exec(compile(source, str(NOTEBOOK), "exec"), namespace)
    return sent


def test_city_lookup_requests_weather_for_entered_city(sent_requests):
    assert len(sent_requests) == 1
    url = urlsplit(sent_requests[0].url)
    assert url.netloc == "api.openweathermap.org"
    assert f"q={CITY}" in url.query


def test_city_lookup_sends_api_key_only_over_https(sent_requests):
    keyed = [
        request
        for request in sent_requests
        if PLACEHOLDER_API_KEY
        in f"{request.url} {dict(request.headers)} {request.body or ''}"
    ]
    assert keyed, "the lookup no longer authenticates with the API key"
    for request in keyed:
        assert urlsplit(request.url).scheme == "https"
