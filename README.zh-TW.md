# tw-job-mcp

[English](README.md)

在 MCP 用戶端搜尋台灣職缺。`tw-job-mcp` 透過 HTTP 連接 [1111 人力銀行](https://www.1111.com.tw/)，也可透過獨立入口連接 [104 人力銀行](https://www.104.com.tw/)。兩個入口都提供職缺搜尋、職缺詳情、地區與職類代碼查詢。

## 快速開始

安裝 [uv](https://docs.astral.sh/uv/getting-started/installation/)，並使用 Python 3.11 以上版本。複製專案後，執行以下指令啟動 1111。

```sh
git clone https://github.com/NelsonYou1026/tw-job-mcp.git
cd tw-job-mcp
uv run --locked tw-job-mcp
```

指令會啟動 stdio MCP 伺服器並等待用戶端連線。若要查詢 104，執行 `uv run --locked job104-mcp`。`job1111-mcp` 也可啟動 1111。

## 設定 MCP 用戶端

若用戶端使用 `mcpServers` JSON 格式，請加入下列設定，並將 `/absolute/path/to/tw-job-mcp` 改為實際專案的絕對路徑。依需求保留 1111、104 或兩個入口。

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

儲存後重新載入用戶端的 MCP 設定。若用戶端找不到 `uv`，請將 `command` 改為 `uv` 的絕對路徑。兩個入口分開設定，可在用戶端選擇要查詢的人力銀行。

若使用 Claude Desktop，也可建立本機擴充套件。安裝 Node.js 和 `npx` 後，在專案目錄執行下列指令，再將產生的 `tw-job-mcp.mcpb` 匯入 Claude Desktop。此套件會啟動 1111。

```sh
npx --yes @anthropic-ai/mcpb validate manifest.json
npx --yes @anthropic-ai/mcpb pack .
```

## 使用方法

連線後，可以直接在用戶端輸入以下提示詞。

> 請用 1111 搜尋台北市的全職 Python 職缺，依最新排序，列出 10 筆，包含職稱、公司、薪資、地點和連結。接著查詢第一筆的職缺詳情。

若用戶端支援直接呼叫工具，可依下列步驟操作。

1. 需要確認地區或職類名稱時，先呼叫 `lookup_code`。地區用 `kind: "area"`，職類用 `kind: "jobcat"`。搜尋時填入回傳的 **name**。

   ```json
   {"kind": "jobcat", "query": "軟體工程師"}
   ```

2. 呼叫 `search_jobs`。結果包含總筆數 `total`、目前頁碼 `page`、是否有下一頁 `has_next` 和職缺列表 `jobs`。當 `has_next` 為 `true` 時，可沿用搜尋條件並將 `page` 加一。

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

3. 在同一個人力銀行入口呼叫 `get_job_detail`，將 `REPLACE_WITH_DETAIL_ID` 換成搜尋結果裡的 `detail_id`。

   ```json
   {"detail_id": "REPLACE_WITH_DETAIL_ID"}
   ```

### 1111 搜尋參數

| 參數 | 用法 |
| --- | --- |
| `keyword` | 例如 `"Python"` |
| `area`、`jobcat` | 中文名稱陣列，例如 `["台北市"]`、`["軟體工程師"]` |
| `job_type` | `全職`、`兼職`、`工讀`、`中高階` |
| `salary_min` | 月薪門檻，單位為新臺幣。網站結果仍可能包含待遇面議職缺。 |
| `remote`、`is_new` | `remote: true` 篩選可遠距職缺。不限制遠距時省略此參數。`is_new: true` 篩選一週內的職缺。 |
| `exp_years`、`edu` | 年資以年為單位，會對應到網站的區間。學歷可填 `大學`、`碩士` 等中文名稱。 |
| `sort` | `relevance` 相關度、`date` 最新、`salary` 薪資。有填 `salary_min` 時預設用 `salary`，其餘預設用 `relevance`。 |
| `page`、`page_size` | 頁碼從 1 開始。每頁預設 20 筆，可設定為 1 至 100 筆。 |

1111 詳情的 `source` 欄位會標明資料來源。`job_page` 表示資料來自職缺頁的結構化資料。`search_result` 表示職缺頁無法讀取，工具改用同一個 MCP 程序在最近 15 分鐘內取得的搜尋資料。若兩種資料都沒有，請重新搜尋該職缺，再傳入 `detail_id` 查詢。1111 搜尋結果的 `remote: 0` 與 `applied_count: 0` 表示數值未知。

104 使用自己的地區與職類表。填寫 `salary_min` 會優先使用薪資排序，結果可能包含未達門檻的職缺。104 入口可能需要本機安裝 Chrome、Edge、Chromium 或 Brave。

## 開發

```sh
uv run --locked python -m pytest           # 預設測試，略過 104 線上測試
uv run --locked python -m pytest -m live   # 執行 104 線上測試
uv run --locked python scripts/fetch_codes.py  # 更新內附的 104 代碼表
```

當 `main` 分支的 `pyproject.toml` 版本號變更，[發行工作流程](.github/workflows/release.yml)會透過 PyPI Trusted Publishing 發行套件，並將 1111 MCPB 附加到 GitHub Release。首次發行前，請在 PyPI 將專案、擁有者、儲存庫和工作流程分別設為 `tw-job-mcp`、`NelsonYou1026`、`tw-job-mcp` 和 `release.yml`。

## 授權

[MIT](LICENSE)。本專案為獨立開發，原始碼基於 [mozzan/job104-mcp](https://github.com/mozzan/job104-mcp)。
