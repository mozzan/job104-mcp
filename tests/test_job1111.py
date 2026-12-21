import json
from types import SimpleNamespace

import pytest

from job1111_mcp import server
from job1111_mcp.client import Client, Client1111Error, requests, search_page


def _search_html(total, page, rows):
    state = [{"search": {"status": 1, "result": {
        "numFound": total, "page": page, "ps": 20,
        "pageCount": (total + 19) // 20, "result": {"job": rows},
    }}}]
    return f"<script>globalVar['searchIndex'] = {json.dumps(state)};</script>"


def test_search_pagination_spans_two_upstream_pages(monkeypatch):
    client = Client()
    requested_pages = []

    def get(url, params):
        page = params["page"]
        requested_pages.append(page)
        start = (page - 1) * 20 + 1
        rows = [{"eNo": job_id} for job_id in range(start, min(start + 20, 43))]
        return _search_html(42, page, rows)

    monkeypatch.setattr(client, "_get", get)
    total, has_next, rows = client.search({}, page=2, page_size=15)
    assert requested_pages == [1, 2]
    assert total == 42 and has_next
    assert [row["eNo"] for row in rows] == list(range(16, 31))
    assert client.search({}, page=4, page_size=15) == (42, False, [])


def test_empty_search_differs_from_unreadable_page():
    assert search_page(_search_html(0, 1, None)) == (0, 0, [])
    with pytest.raises(Client1111Error):
        search_page("<html>unexpected page</html>")


@pytest.mark.parametrize("detail_status", [200, 403, 449])
def test_search_and_recent_detail_when_page_is_unavailable(monkeypatch, detail_status):
    client = Client(min_interval=0)
    monkeypatch.setattr(server, "_client", client)
    calls = []

    def get(url, params=None, *, timeout):
        calls.append((url, params))
        if "/job/" in url:
            return SimpleNamespace(
                status_code=detail_status, text="<script>const gate = 'captcha-gate';</script>",
            )
        html = _search_html(1, 1, [{
            "eNo": 123, "position0": "軟體工程師", "organ": "範例公司",
            "matter": "維護資料管線", "gradeCht": "大學", "address": "台北市中山區",
            "salary": "月薪 60,000 元", "workcityCht": "台北市中山區",
        }])
        return SimpleNamespace(status_code=200, text=html)

    monkeypatch.setattr(requests, "get", get)
    search = server.search_jobs(keyword="Python", salary_min=50000, page_size=5)
    assert calls[0][1] == {
        "ks": "Python", "page": 1, "col": "sa", "sort": "desc",
        "st": "1", "sa0": "50000*", "fs": "1",
    }
    detail = server.get_job_detail(search["jobs"][0]["detail_id"])
    assert detail["description"] == "維護資料管線"
    assert detail["requirements"] == "學歷：大學"
    assert detail["source"] == "search_result"
    assert "error" in server.get_job_detail("999")


def test_direct_detail_reads_job_posting_json_ld(monkeypatch):
    client = Client()
    monkeypatch.setattr(server, "_client", client)
    metadata = {"@graph": [{"@type": "JobPosting", "title": "工程師",
                           "description": "<p>工作內容<br>第二行</p>",
                           "hiringOrganization": {"name": "範例公司"},
                           "jobLocation": {"address": {"addressRegion": "台北市",
                                                       "addressLocality": "大安區"}},
                           "baseSalary": {"currency": "TWD", "value": {
                               "unitText": "MONTH", "minValue": 50000, "maxValue": 65000,
                           }}}]}
    html = f'<script type="application/ld+json">{json.dumps(metadata)}</script>'
    monkeypatch.setattr(client, "_get", lambda url, **kwargs: html)
    detail = server.get_job_detail("123")
    assert detail["source"] == "job_page"
    assert detail["company"] == "範例公司"
    assert detail["description"] == "工作內容\n第二行"
    assert detail["location"] == "台北市大安區"
    assert detail["salary"] == "月薪 50000–65000 TWD"


def test_invalid_detail_id_does_not_request_network(monkeypatch):
    client = Client()
    monkeypatch.setattr(client, "_get", lambda *args: pytest.fail("unexpected request"))
    with pytest.raises(Client1111Error, match="detail_id"):
        client.job_detail("../123")
