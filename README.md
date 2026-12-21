# tw-job-mcp

台灣求職 MCP 伺服器，提供 1111 人力銀行與 104 人力銀行的職缺查詢。

## 1111 人力銀行

在專案目錄執行 `uv run tw-job-mcp`，或在 MCP 用戶端加入以下 stdio 設定（請換成實際專案路徑）。

```json
{
  "mcpServers": {
    "tw-job-mcp": {
      "command": "uv",
      "args": ["--directory", "/path/to/tw-job-mcp", "run", "tw-job-mcp"]
    }
  }
}
```

- `search_jobs` 支援關鍵字、地區、職類、薪資、全職／兼職／工讀／中高階、可遠距、近一週、年資、學歷、排序與分頁。例如 `{"keyword":"Python","area":["台北市"],"page_size":10}`。薪資門檻使用 1111 月薪篩選，結果可能包含面議職缺。年資依網站區間查詢。公開資料未提供可穩定對應的遠距狀態與確切應徵人數，列表的 `remote` 和 `applied_count` 以 `0` 表示未知。
- `get_job_detail` 接受搜尋結果的 `detail_id`。若原始職缺頁提供結構化資料，`source` 為 `job_page`。若頁面要求驗證或缺少職缺資料，工具可回傳同一 MCP 程序最近 15 分鐘的搜尋資料，`source` 為 `search_result`，欄位以公開搜尋資料為準。若沒有可用資料，工具會回傳錯誤。
- `lookup_code` 使用 1111 公開地區／職類表。例如 `{"kind":"jobcat","query":"軟體工程師"}`。

1111 工具使用 HTTP 讀取公開搜尋頁、分類表和職缺頁，無須啟動瀏覽器。`uv run job1111-mcp` 也可啟動 1111 伺服器。

Claude Desktop 可使用 `npx @anthropic-ai/mcpb pack .` 建立 `tw-job-mcp.mcpb`。

## 104 人力銀行

An MCP server for searching [104 人力銀行](https://www.104.com.tw) job listings with
natural-language filters. Works with any MCP client — Claude, Cursor, Windsurf, Cline,
Zed, VS Code, and others.

> **Disclaimer:** This is an unofficial, educational/personal-use tool. It is **not
> affiliated with, endorsed by, or sponsored by 104 Corporation**. It calls 104's
> public web endpoints; please respect 104's Terms of Service and use it at a
> reasonable, low frequency. No scraped job data is distributed with this project.

### How it works

104 sits behind Cloudflare bot protection — a plain HTTP request to its JSON API
returns 403. This server uses [`curl_cffi`](https://github.com/lexiforest/curl_cffi)
with `impersonate="chrome"` to match a real browser's TLS fingerprint, so the same
public endpoints return their normal JSON.

When Cloudflare rejects even that (104 tightened its rules in late 2026), the server
falls back to a headless Chrome/Edge already installed on your machine: it opens
104 in the background and runs the same requests from inside that page. This adds
~1–2 s to the first call and needs Chrome, Edge, Chromium or Brave installed — set
`JOB104_CHROME=/path/to/browser` if yours isn't found automatically. The AI sees clean structured results; the
104 category/area codes are resolved from Chinese names automatically.

### Prerequisite: install uv

Every install path runs the server through [uv](https://docs.astral.sh/uv/), so it must
be installed first (`uvx` ships with uv):

    # macOS / Linux
    curl -LsSf https://astral.sh/uv/install.sh | sh
    # Windows (PowerShell)
    powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

### Install in any MCP client (Cursor, Windsurf, Cline, Zed, VS Code, …)

MCP is an open protocol, so any MCP-capable client works — not just Claude. Add this to
the client's MCP config (e.g. Cursor's `~/.cursor/mcp.json`); the `command`/`args` form is
what most clients accept:

    {
      "mcpServers": {
        "job104": { "command": "uvx", "args": ["job104-mcp@latest"] }
      }
    }

### Install in Claude Code (User scope)

    claude mcp add job104 -s user -- uvx job104-mcp@latest

Or from a local clone (no PyPI required):

    claude mcp add job104 -- uv run --project /absolute/path/to/tw-job-mcp -m job104_mcp

### Install in Claude Desktop (.mcpb bundle)

The `.mcpb` bundle is a Claude-Desktop-only convenience (other clients use the JSON config
above). Download `job104-mcp-vX.Y.Z.mcpb` from the
[Releases](https://github.com/mozzan/job104-mcp/releases) page and double-click it (or drag
it into Claude Desktop → Settings → Extensions).

### Run manually (stdio)

    uv run job104-mcp
    # or
    uv run python -m job104_mcp

### Tools

- `search_jobs` — search with keyword, area, job category, salary floor, remote,
  recency, experience, education, sort, paging. Use Chinese names for `area`/`jobcat`
  (e.g. `["台北市大安區"]`, `["軟體工程師"]`); they resolve to 104 codes automatically.
  Each result carries a `detail_id`.
- `get_job_detail` — full posting for a `detail_id` from `search_jobs`.
- `lookup_code` — resolve a job-category or area name to its 104 code.

### Refresh code tables

The bundled `jobcat.json` / `area.json` come from 104's public category tool. Regenerate:

    uv run python scripts/fetch_codes.py

### Tests

    uv run pytest            # fast unit tests
    uv run pytest -m live    # hits the real 104 site

## Releasing (maintainer)

Releases are automated by `.github/workflows/release.yml`, triggered when the
version in `pyproject.toml` changes on `main`. It publishes to PyPI, builds the
`.mcpb` bundle, and attaches it to a GitHub Release.

One-time PyPI setup (uses [Trusted Publishing](https://docs.pypi.org/trusted-publishers/),
no API token stored): on <https://pypi.org/manage/account/publishing/> add a pending
publisher with project `tw-job-mcp`, owner `NelsonYou1026`, repo `tw-job-mcp`, workflow
`release.yml`.

To cut a release: bump `version` in `pyproject.toml`, commit to `main`.

## License

MIT — see [LICENSE](LICENSE). Provided as-is, without warranty.
