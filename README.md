# tw-job-mcp

[繁體中文](README.zh-TW.md)

Search Taiwan job listings from an MCP client. `tw-job-mcp` connects to [1111 Job Bank](https://www.1111.com.tw/) over HTTP. A separate entry point connects to [104 Job Bank](https://www.104.com.tw/). Each server provides job search, posting details, and area and job category lookup.

## Quick start

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and use Python 3.11 or later. Clone the repository and start the 1111 server.

```sh
git clone https://github.com/NelsonYou1026/tw-job-mcp.git
cd tw-job-mcp
uv run --locked tw-job-mcp
```

The command starts a stdio MCP server and waits for an MCP client. Use `uv run --locked job104-mcp` for 104. The `job1111-mcp` command is also available for 1111.

## Connect an MCP client

Add this JSON to a client that uses the `mcpServers` configuration format. Replace `/absolute/path/to/tw-job-mcp` with the path to your clone. Keep the entry for each job board you want to use.

```json
{
  "mcpServers": {
    "job1111": {
      "command": "uv",
      "args": ["--directory", "/absolute/path/to/tw-job-mcp", "run", "--locked", "tw-job-mcp"]
    },
    "job104": {
      "command": "uv",
      "args": ["--directory", "/absolute/path/to/tw-job-mcp", "run", "--locked", "job104-mcp"]
    }
  }
}
```

Reload the client's MCP configuration. If the client cannot find `uv`, use its absolute path in `command`. Use separate client entries for 1111 and 104 so you can select the desired job board.

For Claude Desktop, you can also build a local extension. With Node.js and `npx` installed, run the commands below in the repository and import the resulting `tw-job-mcp.mcpb` file in Claude Desktop. The bundle starts 1111.

```sh
npx --yes @anthropic-ai/mcpb validate manifest.json
npx --yes @anthropic-ai/mcpb pack .
```

## Search for jobs

In your MCP client, try asking:

> Use 1111 to find 10 full-time Python jobs in Taipei, sorted by newest. Show the title, company, pay, location, and link. Then look up the first posting's details.

For clients that let you call tools directly, the steps below show the corresponding arguments.

1. Optionally call `lookup_code` to find the job board's exact Chinese area or category name. Use `kind: "area"` for locations or `kind: "jobcat"` for categories. Pass the returned **name** to the search.

   ```json
   {"kind": "jobcat", "query": "軟體工程師"}
   ```

2. Call `search_jobs`. The response includes `total`, `page`, `has_next`, and `jobs`. If `has_next` is true, use the same arguments with `page` incremented by one.

   ```json
   {
     "keyword": "Python",
     "area": ["台北市"],
     "job_type": "全職",
     "sort": "date",
     "page": 1,
     "page_size": 10
   }
   ```

3. Call `get_job_detail` on the same job board. Replace `REPLACE_WITH_DETAIL_ID` with the `detail_id` from a search result.

   ```json
   {"detail_id": "REPLACE_WITH_DETAIL_ID"}
   ```

### 1111 search options

| Argument | Usage |
| --- | --- |
| `keyword` | Example `"Python"` |
| `area`, `jobcat` | Arrays of Chinese names, such as `["台北市"]` and `["軟體工程師"]` |
| `job_type` | `全職`, `兼職`, `工讀`, or `中高階` |
| `salary_min` | Monthly pay threshold in TWD. The site may still include listings with negotiable pay. |
| `remote`, `is_new` | Set `remote: true` for remote-eligible jobs, or omit it for all jobs. Set `is_new: true` for jobs from the past week. |
| `exp_years`, `edu` | Experience in years is mapped to the site's ranges. Use Chinese education labels such as `大學` or `碩士`. |
| `sort` | `relevance`, `date`, or `salary`. Defaults to `salary` when `salary_min` is set and `relevance` otherwise. |
| `page`, `page_size` | Page numbers start at 1. The default page size is 20, with a range of 1–100. |

1111 details include a `source` field. `job_page` means the posting page supplied structured data. `search_result` means the posting page was unavailable and the tool used a result found by the same server process within the past 15 minutes. If neither is available, search for the job again, then retry with its `detail_id`. In 1111 search results, `remote: 0` and `applied_count: 0` indicate unknown values.

104 uses its own area and category tables. Its `salary_min` favors salary sorting and does not guarantee a hard salary cutoff. The 104 entry point may require a locally installed Chrome, Edge, Chromium, or Brave.

## Development

```sh
uv run --locked python -m pytest           # Default tests, excluding live 104 tests
uv run --locked python -m pytest -m live   # Live 104 tests
uv run --locked python scripts/fetch_codes.py  # Refresh bundled 104 codes
```

The [release workflow](.github/workflows/release.yml) runs on version bumps in `pyproject.toml` on `main`. It uses PyPI Trusted Publishing and attaches the 1111 MCPB bundle to the GitHub release. Configure PyPI with project `tw-job-mcp`, owner `NelsonYou1026`, repository `tw-job-mcp`, and workflow `release.yml` before the first release.

## License

[MIT](LICENSE). This is an independent project. Its source is based on [mozzan/job104-mcp](https://github.com/mozzan/job104-mcp).
