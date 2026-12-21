"""Translate the shared MCP search filters to 1111's public search parameters."""

from job104_mcp.params import UnknownCodeError

_SORT = {"relevance": "ab", "date": "da", "salary": "sa"}
_JOB_TYPE = {"全職": "1", "兼職": "2", "工讀": "4", "高階": "16", "中高階": "16"}
_EDU = {"國中以下": "1", "高中/高職": "2", "高中": "2", "高職": "2",
        "專科": "8", "大學": "16", "碩士": "32", "博士": "64"}


def _resolve(names, table, kind):
    codes = []
    for name in names:
        name = name.strip().replace("臺", "台") if kind == "area" else name.strip()
        matches = table.lookup(name)
        exact = next((code for code, label in matches if name == label), None)
        if exact is None:
            raise UnknownCodeError(kind, name, [label for _, label in matches])
        codes.append(exact)
    return ",".join(dict.fromkeys(codes))


def build_search_params(
    client, *, keyword, area, jobcat, salary_min, job_type, remote,
    is_new, exp_years, edu, sort,
):
    sort = sort or ("salary" if salary_min is not None else "relevance")
    if sort not in _SORT:
        raise ValueError("sort 必須是 relevance、date 或 salary")
    if job_type is not None and job_type not in _JOB_TYPE:
        raise ValueError("job_type 支援全職、兼職、工讀、中高階")
    if salary_min is not None and salary_min <= 0:
        raise ValueError("salary_min 必須大於 0")
    if edu is not None and edu not in _EDU and edu not in _EDU.values():
        raise ValueError("edu 請使用 1111 學歷名稱，例如大學或碩士")
    if remote is False:
        raise ValueError("1111 搜尋只提供可遠距篩選，remote 請使用 true 或省略")
    if exp_years is not None and exp_years < 0:
        raise ValueError("exp_years 必須大於或等於 0")

    params = {"col": _SORT[sort], "sort": "desc"}
    if keyword.strip():
        params["ks"] = keyword.strip()
    if area:
        params["c0"] = _resolve(area, client.code_table("area"), "area")
    if jobcat:
        params["d0"] = _resolve(jobcat, client.code_table("jobcat"), "jobcat")
    if job_type is not None:
        params["tt"] = _JOB_TYPE[job_type]
    if salary_min is not None:
        params.update(st="1", sa0=f"{salary_min}*", fs="1")
    if remote:
        params["uld"] = "12288"
    if is_new:
        params["da"] = "7"
    if edu is not None:
        params["gr"] = _EDU.get(edu, edu)
    if exp_years is not None:
        # 1111 exposes ranges in its search form.
        params["ex"] = next(
            code for limit, code in (
                (0, "*1"), (1, "*3"), (3, "3~5"), (5, "5~7"),
                (9, "7~12"), (float("inf"), "12*"),
            ) if exp_years <= limit
        )
    return params
