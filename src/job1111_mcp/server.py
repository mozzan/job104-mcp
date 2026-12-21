"""FastMCP stdio tools for 1111 人力銀行."""

from __future__ import annotations

from dataclasses import asdict

from mcp.server.fastmcp import FastMCP

from job104_mcp.models import JobDetail, JobSummary, SearchResult
from job104_mcp.params import UnknownCodeError

from .client import Client, Client1111Error, plain_text
from .params import build_search_params

mcp = FastMCP("tw-job-mcp")
_client = Client()


def _summary(row):
    job_id = str(row["eNo"])
    return JobSummary(
        job_no=job_id,
        detail_id=job_id,
        job_name=row.get("position0") or "",
        company=row.get("organWithAliasShowField") or row.get("organ") or "",
        salary=row.get("salary") or "",
        location=row.get("workcityCht") or "",
        job_type=row.get("role") or 0,
        remote=0,
        applied_count=0,
        snippet=(row.get("matter") or "")[:300],
        url=f"https://www.1111.com.tw/job/{job_id}/",
        appear_date=row.get("dateChange_dt") or "",
    )


def _requirements(fields):
    lines = []
    for label, value in fields:
        values = value if isinstance(value, list) else [value]
        text = "、".join(plain_text(item) for item in values if isinstance(item, str))
        if text:
            lines.append(f"{label}：{text}")
    return "\n".join(lines)


def _detail_from_posting(detail_id, posting):
    locations = posting.get("jobLocation") or []
    if isinstance(locations, dict):
        locations = [locations]
    addresses = []
    for place in locations:
        address = place.get("address") or {}
        if isinstance(address, dict):
            parts = (address.get(key) for key in (
                "addressRegion", "addressLocality", "streetAddress",
            ))
            address = "".join(dict.fromkeys(part for part in parts if part))
        if address:
            addresses.append(address)

    salary = posting.get("baseSalary") or ""
    if isinstance(salary, dict):
        amount = salary.get("value")
        currency = salary.get("currency", "")
        if isinstance(amount, dict):
            bounds = [amount[key] for key in ("minValue", "maxValue") if key in amount]
            value = amount.get("value")
            figures = str(value) if value is not None else "–".join(map(str, bounds))
            unit = {"HOUR": "時薪", "DAY": "日薪", "MONTH": "月薪", "YEAR": "年薪"}
            period = amount.get("unitText", "")
            salary = " ".join(filter(None, (unit.get(period, period), figures, currency)))
        else:
            salary = f"{amount} {currency}".strip() if amount is not None else ""

    organization = posting.get("hiringOrganization") or {}
    return JobDetail(
        job_no=detail_id,
        job_name=posting["title"],
        company=organization.get("name", ""),
        description=plain_text(posting["description"]),
        requirements=_requirements((
            ("經驗", posting.get("experienceRequirements")),
            ("學歷", posting.get("educationRequirements")),
            ("資格", posting.get("qualifications")),
            ("技能", posting.get("skills")),
        )),
        salary=str(salary),
        location="、".join(dict.fromkeys(addresses)),
    )


@mcp.tool()
def search_jobs(
    keyword: str = "",
    area: list[str] | None = None,
    jobcat: list[str] | None = None,
    salary_min: int | None = None,
    job_type: str | None = None,
    remote: bool | None = None,
    is_new: bool = False,
    exp_years: int | None = None,
    edu: str | None = None,
    sort: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    """搜尋 1111 職缺。area、jobcat 使用中文分類名稱，可先查 lookup_code。

    salary_min 使用 1111 月薪篩選，結果仍可能包含面議職缺。
    job_type 支援全職、兼職、工讀、中高階。remote=true 篩選可遠距，
    不限遠距請省略。is_new=true 篩選一週內，exp_years 對應網站年資區間。
    sort 支援 relevance、date、salary。page 從 1 開始，page_size 為 1–100。
    將結果的 detail_id 傳給 get_job_detail 查詢。
    """
    if page < 1 or not 1 <= page_size <= 100:
        return {"error": "page 必須大於或等於 1，page_size 必須介於 1 和 100"}
    try:
        params = build_search_params(
            _client, keyword=keyword, area=area, jobcat=jobcat,
            salary_min=salary_min, job_type=job_type, remote=remote, is_new=is_new,
            exp_years=exp_years, edu=edu, sort=sort,
        )
        total, has_next, rows = _client.search(params, page, page_size)
    except UnknownCodeError as exc:
        return {"error": str(exc), "kind": exc.kind, "suggestions": exc.suggestions}
    except (Client1111Error, ValueError) as exc:
        return {"error": f"1111 查詢失敗：{exc}"}
    return asdict(SearchResult(
        jobs=[_summary(row) for row in rows], total=total, page=page, has_next=has_next,
    ))


@mcp.tool()
def get_job_detail(detail_id: str) -> dict:
    """使用 1111 職缺編號查詢工作內容、條件、薪資與地點。

    detail_id 來自 search_jobs。若詳情頁要求驗證，會提供同一 MCP
    程序近期搜尋所得的職缺資料，source 為 search_result。
    """
    try:
        posting, row, url = _client.job_detail(detail_id)
    except Client1111Error as exc:
        return {"error": f"1111 查詢失敗：{exc}"}
    if posting is not None:
        detail = _detail_from_posting(detail_id, posting)
        return {**asdict(detail), "source": "job_page", "url": url}

    summary = _summary(row)
    detail = JobDetail(
        job_no=detail_id,
        job_name=summary.job_name,
        company=summary.company,
        description=row.get("matter") or "",
        requirements=_requirements((
            ("經驗", row.get("experienceCht")), ("學歷", row.get("gradeCht")),
            ("科系", row.get("majorCht")), ("證照", row.get("certifyCht")),
            ("駕照", row.get("carLisenceCht")),
        )),
        salary=summary.salary,
        location=row.get("address") or summary.location,
    )
    return {**asdict(detail), "source": "search_result", "url": url}


@mcp.tool()
def lookup_code(kind: str, query: str) -> list[dict]:
    """查 1111 地區或職類代碼。kind 為 area 或 jobcat。"""
    if kind not in {"area", "jobcat"}:
        raise ValueError("kind 必須是 area 或 jobcat")
    if kind == "area":
        query = query.replace("臺", "台")
    return [{"name": name, "code": code} for code, name in _client.code_table(kind).lookup(query)]


def main():
    mcp.run()
