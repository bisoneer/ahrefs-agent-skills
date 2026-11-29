import io
import json
import pathlib
import sys
import urllib.error

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import ahrefs_api as a  # noqa: E402


def test_parse_params():
    assert a.parse_params(["target=example.com", "select=keyword,volume", "where={\"a\":1}"]) == {
        "target": "example.com", "select": "keyword,volume", "where": "{\"a\":1}"}
    with pytest.raises(ValueError):
        a.parse_params(["oops"])


def test_build_url_encodes():
    url = a.build_url("/site-explorer/organic-keywords/", {"target": "example.com/blog", "select": "keyword,volume"})
    assert url == ("https://api.ahrefs.com/v3/site-explorer/organic-keywords?"
                   "target=example.com%2Fblog&select=keyword%2Cvolume")


def test_free_test_rules():
    assert a.is_free_test("site-explorer/domain-rating", {"target": "firehose.com", "date": "2026-11-01"})
    assert a.is_free_test("site-explorer/all-backlinks", {"target": "https://ahrefs.com/blog"})
    assert a.is_free_test("site-explorer/metrics", {"target": "www.yep.com"})
    assert not a.is_free_test("site-explorer/metrics", {"target": "example.com"})
    assert not a.is_free_test("site-explorer/metrics", {"target": "notahrefs.com"})
    assert a.is_free_test("keywords-explorer/overview", {"keywords": "ahrefs", "country": "us"})
    assert a.is_free_test("serp-overview/serp-overview", {"keyword": "yep", "country": "us"})
    assert not a.is_free_test("keywords-explorer/overview", {"keywords": "ahrefs,seo"})
    assert not a.is_free_test("keywords-explorer/overview", {"keywords": "ahrefs", "keyword_list_id": "123"})
    assert not a.is_free_test("brand-radar/mentions-overview", {"brand": "ahrefs"})


def test_estimate_units_has_50_floor():
    assert a.estimate_units(2, 1) == 50
    assert a.estimate_units(7, 1000) == 7000


def test_units_meta_picks_headers():
    h = {"x-api-rows": "3", "x-api-units-cost-row": "7", "x-api-units-cost-total": "50",
         "x-api-units-cost-total-actual": "0", "x-api-cache": "hit", "content-type": "application/json"}
    assert a.units_meta(h) == {"rows": "3", "cost_row": "7", "cost_total": "50", "cost_total_actual": "0",
                               "cache": "hit"}


class FakeResp(io.BytesIO):
    def __init__(self, body, headers):
        super().__init__(json.dumps(body).encode())
        self.headers = headers

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_fetch_sends_bearer_and_returns_headers():
    seen = {}

    def opener(req, timeout):
        seen["auth"] = req.get_header("Authorization")
        return FakeResp({"metrics": {"org_traffic": 1}}, {"x-api-rows": "1"})
    status, headers, body = a.fetch("https://api.ahrefs.com/v3/x", "KEY", opener=opener)
    assert seen["auth"] == "Bearer KEY"
    assert (status, headers["x-api-rows"], body) == (200, "1", {"metrics": {"org_traffic": 1}})


def test_fetch_returns_api_error_body():
    def opener(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {"x-api-rows": "0"},
                                     io.BytesIO(b'{"error": "Insufficient plan"}'))
    status, _, body = a.fetch("https://api.ahrefs.com/v3/x", "KEY", opener=opener)
    assert status == 403 and body == {"error": "Insufficient plan"}
