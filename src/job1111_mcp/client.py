"""Read 1111's public search pages and job posting metadata over HTTP."""

from __future__ import annotations

from collections import OrderedDict
from functools import lru_cache
from html.parser import HTMLParser
import json
import re
from threading import Lock
from time import monotonic, sleep

from curl_cffi import requests

from job104_mcp.codes import CodeTable

_PUBLIC = "https://www.1111.com.tw"
_SEARCH = "https://api.1111.com.tw/search/job"
_CODES = {"area": "tCodeCity", "jobcat": "tCodeDutyNM"}
_POSTING_ID = re.compile(r"[0-9]{1,12}")
_SEARCH_STATE = re.compile(r"globalVar\[['\"]searchIndex['\"]\]\s*=\s*")
_PAGE_SIZE = 20
_CACHE_SIZE = 500
_CACHE_SECONDS = 900


class Client1111Error(Exception):
    pass


class DetailUnavailable(Client1111Error):
    pass


class _HTMLText(HTMLParser):
    """Extract text or JSON-LD from public HTML."""

    def __init__(self):
        super().__init__()
        self.text = []
        self.scripts = []
        self._script = None

    def handle_starttag(self, tag, attrs):
        if tag == "script" and dict(attrs).get("type") == "application/ld+json":
            self._script = []
        if tag in {"br", "p", "li", "div"}:
            self.text.append("\n")

    def handle_endtag(self, tag):
        if tag == "script" and self._script is not None:
            self.scripts.append("".join(self._script))
            self._script = None
        if tag in {"p", "li", "div"}:
            self.text.append("\n")

    def handle_data(self, data):
        if self._script is None:
            self.text.append(data)
        else:
            self._script.append(data)


def search_page(html):
    match = _SEARCH_STATE.search(html)
    try:
        if not match:
            raise ValueError("searchIndex missing")
        state, _ = json.JSONDecoder().raw_decode(html[match.end():])
        search = state[0]["search"]
        if search["status"] != 1:
            raise ValueError("search failed")
        result = search["result"]
        total, pages = int(result["numFound"]), int(result["pageCount"])
        rows = result["result"].get("job") or []
        if int(result["ps"]) != _PAGE_SIZE or not isinstance(rows, list):
            raise ValueError("invalid pagination")
        if any(not isinstance(row, dict) or not _POSTING_ID.fullmatch(
                str(row.get("eNo", ""))) for row in rows):
            raise ValueError("invalid posting")
        return total, pages, rows
    except (IndexError, KeyError, TypeError, ValueError, AttributeError) as exc:
        raise Client1111Error("無法解析 1111 公開搜尋結果") from exc


def _postings(value):
    if isinstance(value, list):
        for item in value:
            yield from _postings(item)
    elif isinstance(value, dict):
        kind = value.get("@type")
        if kind == "JobPosting" or (isinstance(kind, list) and "JobPosting" in kind):
            yield value
        yield from _postings(value.get("@graph"))


def job_posting(html):
    if "captcha-gate" in html:
        raise DetailUnavailable("1111 職缺頁要求網站驗證")
    parser = _HTMLText()
    parser.feed(html)
    for script in parser.scripts:
        try:
            posting = next(_postings(json.loads(script)), None)
        except ValueError:
            continue
        if posting and posting.get("title") and posting.get("description"):
            return posting
    raise DetailUnavailable("1111 職缺頁未提供可讀取的職缺內容")


def plain_text(html):
    parser = _HTMLText()
    parser.feed(html or "")
    return re.sub(r"\n{3,}", "\n\n", "".join(parser.text)).strip()


class Client:
    def __init__(self, min_interval=1.0, timeout=20):
        self._min_interval = min_interval
        self._timeout = timeout
        self._lock = Lock()
        self._last_request = 0.0
        self._recent = OrderedDict()

    def _get(self, url, params=None, *, detail=False):
        with self._lock:
            sleep(max(0, self._last_request + self._min_interval - monotonic()))
            self._last_request = monotonic()
        try:
            response = requests.get(url, params=params, timeout=self._timeout)
        except requests.RequestsError as exc:
            raise Client1111Error("無法連線至 1111，請稍後再試") from exc
        if detail and response.status_code in {403, 449}:
            raise DetailUnavailable(f"1111 未提供職缺頁（HTTP {response.status_code}）")
        if response.status_code != 200:
            raise Client1111Error(f"1111 回傳 HTTP {response.status_code}")
        return response.text

    @lru_cache(maxsize=2)
    def code_table(self, kind):
        name = _CODES[kind]
        source = self._get(f"{_PUBLIC}/includesU/tcodeMenu/data/{name}.js")
        _, marker, payload = source.partition(f"tcodeParams['{name}'] =")
        try:
            if not marker:
                raise ValueError("code table missing")
            data, _ = json.JSONDecoder().raw_decode(payload.lstrip())
            entries = []
            for row in data["arr"]:
                label = row["v"]
                if kind == "area" and row["ct"] == 3 and row["v1"] != label:
                    label = row["v1"] + label
                entries.append((str(row["k"]), label))
            return CodeTable(entries)
        except (KeyError, TypeError, ValueError) as exc:
            raise Client1111Error("無法解析 1111 分類代碼") from exc

    def search(self, params, page, page_size):
        start = (page - 1) * page_size
        first, offset = divmod(start, _PAGE_SIZE)
        last = (start + page_size - 1) // _PAGE_SIZE
        total, pages, rows = self._search_page(params, first + 1)
        if first >= pages:
            rows = []
        else:
            for index in range(first + 1, min(last + 1, pages)):
                _, _, more = self._search_page(params, index + 1)
                rows.extend(more)
            rows = rows[offset:offset + page_size]
        with self._lock:
            for row in rows:
                key = str(row["eNo"])
                self._recent[key] = (monotonic(), row)
                self._recent.move_to_end(key)
            while len(self._recent) > _CACHE_SIZE:
                self._recent.popitem(last=False)
        return total, start + page_size < min(total, pages * _PAGE_SIZE), rows

    def _search_page(self, params, page):
        return search_page(self._get(_SEARCH, {**params, "page": page}))

    def job_detail(self, detail_id):
        if not _POSTING_ID.fullmatch(detail_id):
            raise Client1111Error("detail_id 必須是 search_jobs 回傳的 1111 職缺編號")
        url = f"{_PUBLIC}/job/{detail_id}/"
        try:
            return job_posting(self._get(url, detail=True)), None, url
        except DetailUnavailable as exc:
            with self._lock:
                cached = self._recent.get(detail_id)
            if cached and monotonic() - cached[0] < _CACHE_SECONDS:
                return None, cached[1], url
            raise DetailUnavailable(f"{exc}。可先搜尋該職缺，再查詢搜尋結果中的資料。") from exc
