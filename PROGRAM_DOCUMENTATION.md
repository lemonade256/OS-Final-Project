# 程式執行與分析方法紀錄

## 1. 文件目的

本文件記錄阿里巴巴叢集追蹤資料專題目前的程式架構、資料處理與統計方法、Python 套件、執行順序和驗證結果。依照第 10 節即可從原始 `server_usage.csv` 重建清理資料、使用率統計及相關性分析。

目前程式涵蓋 Phase 1 的原始資料檢查、Phase 2 的讀取與清理、Phase 3 的 CPU 分析、Phase 4 的記憶體分析、Phase 5 的相關性分析，以及 Phase 6 的逐台分類、時序比較和同台機器的 CPU 與記憶體比較。`PROJECT_PLAN.md` 定義四個研究問題與預期成果，各項分析的實作進度見第 7 節。

## 2. 專題程式架構

| 程式檔案 | 主要功能 | 輸入資料 | 輸出資料 |
| --- | --- | --- | --- |
| `src/check_data.py` | 逐列檢查原始 CSV，並定義欄位順序與型態 | 8 欄、無標題列的原始 `server_usage.csv` | 終端機的資料摘要、第一筆異常及結束碼 |
| `src/data_loader.py` | 驗證欄數，將分析需要的四欄讀成文字表格 | 原始 CSV 路徑 | 記憶體中的四欄 `pandas.DataFrame` |
| `src/data_cleaning.py` | 驗證四欄、清理重複資料及計算基本統計 | 原始 CSV 路徑，透過讀取模組取得四欄表格 | 清理後 CSV、清理摘要、使用率統計表及終端機摘要 |
| `src/cpu_analysis.py` | 彙整整體與各機器的 CPU 使用率、百分位數和波動，繪製兩種圖表 | Phase 2 的清理後 CSV 路徑 | CPU 統計表、各機器 CPU 統計表、CPU 直方圖、各機器平均 CPU 比較圖 |
| `src/memory_analysis.py` | 彙整整體與逐台記憶體使用率、百分位數及波動，繪製兩種圖表 | Phase 2 的清理後 CSV 路徑 | 記憶體統計表、逐台記憶體統計表、記憶體直方圖、各機器平均記憶體比較圖 |
| `src/utilization_analysis.py` | 提供讀取使用率、分組、統計和畫圖的共用流程 | 清理後的 CSV 路徑、要分析的欄位和資源名稱 | 該資源的兩份 CSV 及兩張 PNG |
| `src/machine_variation.py` | 計算逐台分布波動、5 分鐘變動及排名 | 清理後的使用率資料、有效觀測、逐台平均值及百分位數 | 合併入逐台 CPU 或記憶體統計表的波動欄位 |
| `src/correlation_analysis.py` | 配對同一筆觀測的兩項使用率，計算 Pearson 相關係數並畫散佈圖 | Phase 2 的清理後 CSV 路徑 | 相關係數 CSV、CPU 與記憶體散佈圖 |
| `src/cpu_patterns.py` | 以 CPU 中位數和 IQR 分類，選取六台代表機器 | Phase 2 的清理後 CSV 路徑 | 逐台分類 CSV、全局散佈圖、12 小時折線圖 |
| `src/memory_patterns.py` | 以記憶體中位數和 IQR 分類，選取六台代表機器 | Phase 2 的清理後 CSV 路徑 | 逐台分類 CSV、全局散佈圖、12 小時折線圖 |
| `src/utilization_patterns.py` | 提供 CPU 與記憶體共用的分類、選樣及繪圖 | 清理後的 CSV 路徑、資源欄位、檔名及圖表標籤 | 該資源的逐台分類 CSV、全局散佈圖、12 小時折線圖 |
| `src/joint_machine_patterns.py` | 依機器 ID 合併兩項使用率的中位數，比較四種相對使用型態 | Phase 6 已產生的 CPU 與記憶體逐台分類 CSV | 逐台比較 CSV、四組統計 CSV、四象限散佈圖 |
| `tests/test_check_data.py` | 測試欄數、標題列、必填值等檢查規則 | 程式內的小型 CSV 樣本 | `unittest` 的 6 項測試結果 |
| `tests/test_data_cleaning.py` | 測試讀取、清理、統計和輸出行為 | 程式內的樣本及測試用暫存目錄 | `unittest` 的 4 項測試結果及測試用暫存 CSV |
| `tests/test_cpu_analysis.py` | 測試 CPU 統計、機器排序、波動、無效輸入及輸出 | 程式內的小型清理後 CSV 樣本 | `unittest` 的 5 項測試結果及測試用暫存 CSV、PNG |
| `tests/test_memory_analysis.py` | 測試記憶體統計、百分位數、波動、缺值、機器排序及輸出 | 程式內的小型清理後 CSV 樣本 | `unittest` 的 3 項測試結果及測試用暫存 CSV、PNG |
| `tests/test_correlation_analysis.py` | 驗證配對、Pearson 係數、輸入檢查及輸出 | 程式內的小型清理後 CSV 樣本 | `unittest` 的 4 項測試結果及測試用暫存 CSV、PNG |

目前專案使用 Python 腳本及模組，工作區中未找到 `.ipynb` Notebook。`requirements.txt` 指定 `pandas==2.2.3` 和 `matplotlib==3.11.2`。`.venv/pyvenv.cfg` 記錄虛擬環境的 Python 版本及套件隔離設定。`.gitignore` 排除原始資料目錄、壓縮檔、虛擬環境及 Python 快取。根目錄的 `schema.csv` 供對照欄位規格，程式執行時使用 `src/check_data.py` 中的欄位定義。

## 3. 程式執行順序

```mermaid
flowchart TD
    Setup["建立 .venv 並安裝套件"] --> Tests["執行 tests/ 中的測試"]
    Tests --> Check["執行 src/check_data.py"]
    Check -->|檢視欄數及必填值| Clean["執行 src.data_cleaning"]
    Clean -->|匯入| Loader["src/data_loader.py"]
    Loader -->|共用欄位定義| CheckModule["src/check_data.py 的 COLUMNS"]
    Clean --> CSV["清理資料、清理摘要、基本統計"]
    CSV -->|使用清理後 CSV| CPU["執行 src.cpu_analysis"]
    CPU --> CPUResults["CPU 統計表、各機器平均表及兩張圖"]
    CSV -->|使用清理後 CSV| Memory["執行 src.memory_analysis"]
    Memory --> MemoryResults["記憶體統計表、各機器平均表及兩張圖"]
    CSV -->|使用清理後 CSV| Correlation["執行 src.correlation_analysis"]
    Correlation --> CorrelationResults["Pearson 相關係數表及散佈圖"]
```

資料檢查與清理各自讀取同一份原始 CSV。先執行檢查是為了確認資料狀況，檢查程式的畫面輸出無須傳給清理程式。執行清理時，Python 會匯入讀取模組以及讀取模組所用的 `COLUMNS`，因此只需從清理程式的入口執行一次。

CPU 和記憶體分析各自使用 Phase 2 的 `data/processed/server_usage_clean.csv`，可以獨立執行。兩個入口共用 `src/utilization_analysis.py`，再呼叫清理模組的 `summarize_utilization()` 計算指定欄位。Phase 2 預設計算 CPU 與記憶體兩欄。

相關性分析使用同一份清理後 CSV，可獨立執行。

RQ4 的雙資源比較在 `src.cpu_patterns` 和 `src.memory_patterns` 產生逐台分類表後執行，詳細指令見第 10 節。

## 4. 各程式詳細說明

以下指令均在專案根目錄的 PowerShell 執行，虛擬環境與資料準備方式見第 10 節。

### 4.1 `src/check_data.py`

- **目的與主要功能**　執行 Phase 1 的資料檢查。輸出檔案大小、資料筆數、標題列判斷、欄數分布與第一筆異常。
- **方法**　逐列讀取 8 欄，檢查必填值及預期型態。整數與浮點數依欄位規格轉換，浮點數另檢查是否有限。逐列檢查只需保留當前資料及摘要，適合先了解 CSV 格式。此處驗證數值型態，百分比範圍由清理程式檢查。
- **套件與用途**　`argparse` 接收檔案路徑，`pathlib` 開啟檔案及取得大小，`csv` 解析資料列，`collections.Counter` 累計各欄數的筆數，`math.isfinite` 檢查浮點數是否有限。均為 Python 內建模組。
- **輸入與輸出**　輸入無標題列的原始 CSV。結果顯示在終端機。欄數與必填型態均符合時回傳結束碼 `0`，發現異常時回傳 `1`。
- **執行指令**

  ```powershell
  .\.venv\Scripts\python.exe -X utf8 .\src\check_data.py '.\資料\server_usage.csv'
  ```

- **已確認結果**　原始檔為 19,030,775 bytes（18.15 MiB），共 187,963 筆，每筆 8 欄，第一列為資料。第 37,562 筆的 CPU、磁碟與三個平均負載欄位為空白。必填值檢查回傳 `1`，如實指出這一筆異常。

### 4.2 `src/data_loader.py`

- **目的與主要功能**　將原始 CSV 轉成清理程式可接收的表格，集中管理欄位選取。
- **方法**　依 `COLUMNS` 確認每筆有 8 欄，再取前四欄並移除前後空白。遇到空檔、欄數錯誤或第一列前四欄為預期欄名時回報錯誤。先將值讀成文字，讓清理步驟能區分原始空白與無法轉型的內容。
- **套件與用途**　`csv` 逐列解析，`pathlib` 表示輸入路徑，`pandas` 建立文字型態的 `DataFrame`。此模組也匯入本專案 `src/check_data.py` 的欄位定義。
- **輸入與輸出**　`load_server_usage(csv_path)` 接收原始 CSV 路徑，回傳 `timestamp`、`machine_id`、`cpu_util_percent`、`mem_util_percent` 四欄表格。表格留在記憶體。
- **執行指令**　由 `.\.venv\Scripts\python.exe -X utf8 -m src.data_cleaning '.\資料\server_usage.csv'` 間接執行。此模組沒有獨立的命令列入口。
- **已確認結果**　全檔重跑時成功讀取 187,963 筆。包含 9 欄的測試樣本已驗證會被拒絕。

### 4.3 `src/data_cleaning.py`

- **目的與主要功能**　處理所選四欄的缺失與無效值，檢查重複資料，產生可供後續分析使用的資料和基本統計。
- **方法**　驗證時間戳記及機器 ID 為有號 64 位元整數 `Int64`，CPU 與記憶體轉為可含缺值的 `Float64`，有效範圍是 0% 到 100%，包含端點。以缺失和無效分開計數。移除時間或機器 ID 無效或缺漏的列，以及兩種使用率都無有效值的列。若只有一項使用率缺漏，原樣保留空缺，讓另一項有效值仍可使用。
- **重複資料處理**　轉型與清理後，四欄值相同的紀錄只保留首筆。同一機器與時間但使用率組合不同的紀錄保留，並計算受影響的筆數。
- **套件與用途**　`argparse` 處理命令列參數，`csv` 提供讀取錯誤類型，`re` 驗證整數字串，`pathlib` 管理輸入和輸出路徑，`tempfile` 建立輸出用暫存目錄，`pandas` 轉型、篩選、去除重複、計算統計並輸出 CSV。
- **輸入與輸出**　輸入原始 CSV 路徑，由 `src/data_loader.py` 取得文字表格。輸出 `data/processed/server_usage_clean.csv`、`outputs/tables/cleaning_summary.csv`、`outputs/tables/basic_utilization_stats.csv` 以及終端機摘要。
- **執行指令**

  ```powershell
  .\.venv\Scripts\python.exe -X utf8 -m src.data_cleaning '.\資料\server_usage.csv'
  ```

- **已確認結果**　清理前後均為 187,963 筆，移除 0 筆，四欄重複紀錄 0 筆。保留一筆 CPU 空缺且記憶體有效的紀錄。CPU 有 187,962 個有效值，記憶體有 187,963 個。以暫存目錄重跑，三份輸出與現有檔案逐位元組相同，原始檔 SHA-256 也維持一致。

### 4.4 `tests/test_check_data.py`

- **目的與主要功能**　確認資料檢查能讀取正常資料，並辨識欄數錯誤、意外標題列、同筆多欄缺失、非有限浮點數及空檔。
- **方法**　用可人工核對的 CSV 字串測試 `check_rows()`，比對筆數、欄數、回報內容或例外。
- **套件與用途**　`unittest` 執行測試與斷言，`io.StringIO` 讓 CSV 字串可像檔案一樣讀取。均為 Python 內建模組。
- **輸入與輸出**　輸入程式內的合成 CSV 樣本。輸出為終端機測試結果。
- **執行指令**　`.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -p test_check_data.py -v`。
- **已確認結果**　執行整套測試時，本檔 6 項皆通過。

### 4.5 `tests/test_data_cleaning.py`

- **目的與主要功能**　確認讀取、清理及輸出流程能處理已知狀況，而且重新執行能產生相同檔案。
- **方法**　以 8 筆合成資料驗證缺失、非法型態或範圍、重複、同機同時的不同觀測值、統計與欄位型態。另以欄數錯誤的輸入驗證拒絕讀取。輸出測試比對兩次 CSV 的檔案內容及原始輸入。
- **套件與用途**　`unittest` 執行測試與斷言，`math.sqrt` 計算樣本標準差預期值，`pathlib` 處理路徑，`tempfile.TemporaryDirectory` 在專案目錄建立並清理測試用暫存目錄。測試透過被測程式間接使用 `pandas`。
- **輸入與輸出**　輸入程式內的合成樣本與暫存 CSV。輸出為終端機測試結果和測試用的三份暫存輸出。測試結束後會清理暫存資料。
- **執行指令**　`.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -p test_data_cleaning.py -v`。
- **已確認結果**　執行整套測試時，本檔 4 項皆通過。樣本的清理筆數從 8 筆變為 5 筆，符合預先設定的情況。

### 4.6 `src/cpu_analysis.py`

- **目的與主要功能**　回答 RQ1 的 CPU 使用率分布，並提供各機器的平均使用率、百分位數與波動指標，供 RQ4 比較。
- **分析方法**　讀取清理後的 `timestamp`、`machine_id` 與 `cpu_util_percent`，依 `schema.csv` 確認機器 ID 及 CPU 使用率欄位。略過 CPU 空值。整體以所有有效觀測等權計算筆數、平均值、中位數、樣本標準差、最小值、最大值，以及 P25、P50、P75、P90、P95、P99。逐台另外計算 P01、P05、P10、分布離散程度及 5 分鐘變動。所有百分位數均採線性插值。直方圖每組寬 5 個百分點。機器比較圖以平均值從高到低排序，平均值相同時依機器 ID 升序。
- **套件與用途**　`pathlib` 表示檔案路徑。此入口指定 CPU 欄位，由 `src/utilization_analysis.py` 使用 `pandas` 及 `matplotlib` 計算與畫圖。
- **輸入**　Phase 2 產生的 `data/processed/server_usage_clean.csv`。
- **輸出**　整體和逐台 CPU 的兩份 CSV。分析指令也會產生兩張 PNG，並在終端機顯示有效觀測筆數、空值筆數與機器數。路徑見第 8 節。
- **執行指令**　`.\.venv\Scripts\python.exe -X utf8 -m src.cpu_analysis '.\data\processed\server_usage_clean.csv'`。
- **已確認結果**　187,962 筆有效 CPU 觀測，共納入 1,310 台機器。機器 618 在時間戳記 49,200 的 CPU 欄位空白，已核對原始 `server_usage.csv`，統計時略過該筆。平均值為 26.47%，樣本標準差為 10.66 百分點，單筆使用率介於 0.50% 與 89.72%。整體的 P25、P50、P75、P90、P95、P99 依序為 18.78%、26.26%、34.20%、40.36%、43.86%、50.36%。

#### 逐台 CPU 波動欄位

| 欄位 | 計算及單位 |
| --- | --- |
| `p01`、`p05`、`p10`、`min_util_percent`、`max_util_percent` | 低端百分位數及觀測上下界，單位為 CPU 使用率百分比。 |
| `sample_std_pp`、`sample_variance_pp_squared` | 以有效筆數減一為分母的樣本標準差與樣本變異數，單位依序為百分點與平方百分點。有效觀測少於兩筆時留空。 |
| `cv_percent` | 樣本標準差除以平均 CPU 使用率再乘以 100，單位為百分比。平均使用率為零或樣本標準差無法計算時留空。平均使用率接近零時，判讀需同時對照標準差。 |
| `iqr_pp`、`range_pp` | 四分位距 P75 減 P25，以及最大值減最小值，單位為百分點。 |
| `mad_pp` | 各筆使用率與該台機器中位數之絕對差的中位數，單位為百分點。 |
| `p95_p05_span_pp`、`p99_p01_span_pp` | 中央 90% 及中央 98% 的百分位數跨度，單位為百分點。 |
| `missing_observation_count` | 清理後 CSV 中該台機器 CPU 欄位為空的紀錄筆數。 |
| `first_valid_timestamp_s`、`last_valid_timestamp_s` | 首末有效 CPU 觀測的相對時間戳記，單位為秒。 |
| `repeated_timestamp_observation_count` | 同台同時間有多筆有效值時，記錄涉及的有效觀測筆數。這些觀測納入分布統計，計算時間變動時排除。 |
| `five_minute_pair_count`、`other_interval_pair_count` | 每台機器依時間排序後，唯一且有效的相鄰時間點分別有多少對相隔 300 秒與其他間隔。 |
| `mean_abs_5m_change_pp`、`median_abs_5m_change_pp`、`max_abs_5m_change_pp`、`p95_abs_5m_change_pp` | 相隔 300 秒的使用率絕對差之平均值、中位數、最大值與第 95 百分位數，單位為百分點。 |
| `max_5m_increase_pp`、`max_5m_decrease_pp` | 相隔 300 秒的最大上升及下降幅度，均以非負百分點表示。有配對但未發生該方向的變動時填 0。無配對時，所有 5 分鐘變動幅度欄位留空。 |
| `std_rank`、`cv_rank`、`iqr_rank`、`mean_abs_5m_change_rank` | 分別對標準差、變異係數、四分位距和平均 5 分鐘絕對變動排名。1 代表最高，同值同名次，指標留空者的排名也留空。原 `rank` 依平均使用率排名。 |

1,310 台機器的樣本標準差中位數為 8.13 百分點，變異係數中位數為 29.35%，四分位距中位數約為 12 百分點。共納入 185,982 對 5 分鐘觀測，排除 670 對其他間隔。逐台平均 5 分鐘絕對變動的中位數為 3.66 百分點。機器 547 的樣本標準差最高（16.76 百分點），機器 689 的變異係數最高（148.21%），機器 986 的四分位距最高（27.45 百分點），機器 1029 的平均 5 分鐘絕對變動最高（4.68 百分點）。

### 4.7 `tests/test_cpu_analysis.py`

- **目的與主要功能**　以可人工計算的樣本驗證 CPU 讀取、統計、排序、錯誤回報及圖表輸出。
- **方法**　檢查 0% 和 100% 的有效值、CPU 缺值、同平均值的排序、無效範圍與缺失機器 ID。核對百分位數、離散度與 5 分鐘變動，涵蓋時間順序不一致、間隔超過 5 分鐘、重複時間、零平均值及只有一筆有效觀測的機器。驗證兩張 PNG 成功產生。
- **套件與用途**　`unittest` 執行斷言，`csv` 讀取測試輸出的 CSV，`math.sqrt` 計算樣本標準差的預期值，`pathlib`、`tempfile` 處理測試暫存檔。透過分析程式間接使用 `pandas` 及 `matplotlib`。
- **輸入與輸出**　程式內的小型合成 CSV，輸出測試結果及測試用暫存檔案。
- **執行指令**　`.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -p test_cpu_analysis.py -v`。
- **已確認結果**　5 項 CPU 測試均通過。執行整套測試時，22 項皆通過。

### 4.8 `src/memory_analysis.py`

- **目的與主要功能**　回答 RQ2 的記憶體使用率分布，並比較各台機器的使用率與波動，支援 RQ4。
- **分析方法**　讀取 `timestamp`、`machine_id` 和 `mem_util_percent`，略過記憶體空值。整體與逐台新增 P25、P50、P75、P90、P95、P99，各百分位採線性插值。逐台再計算 P01、P05、P10、樣本標準差與變異數、變異係數、四分位距、中位數絕對偏差、全距、5 分鐘變動與排名。欄位、單位與空值處理沿用第 4.6 節，計算欄位改為記憶體使用率。直方圖每組寬 5 個百分點。
- **套件與用途**　`pathlib` 表示檔案路徑。呼叫 `src/utilization_analysis.py`，間接使用 `pandas` 及 `matplotlib`。
- **輸入與輸出**　讀取 `data/processed/server_usage_clean.csv`，產生記憶體統計與機器排名的兩份 CSV、兩張 PNG，以及終端機摘要。路徑見第 8 節。
- **執行指令**　`.\.venv\Scripts\python.exe -X utf8 -m src.memory_analysis '.\data\processed\server_usage_clean.csv'`。
- **已確認結果**　1,310 台機器共有 187,963 筆有效記憶體觀測，空值 0 筆。平均值 48.95%、中位數 51.24%、樣本標準差 13.19 百分點，個別觀測值介於 2.30% 和 95.42%。整體 P25、P50、P75、P90、P95、P99 依序為 39.96%、51.24%、58.38%、64.16%、67.44%、73.92%。逐台樣本標準差、變異係數、四分位距的中位數依序為 6.94 百分點、13.34%、8.88 百分點。5 分鐘變動計入 185,984 對觀測，排除其他間隔的 669 對。

### 4.9 `src/utilization_analysis.py`

- **目的與主要功能**　讓 CPU 與記憶體以相同方式讀取資料、計算統計及繪圖。
- **分析方法**　驗證使用率範圍，按選定欄位略過空值，呼叫 Phase 2 的描述統計函式，再依機器分組求平均。相同平均值依機器 ID 升序排列。CPU 與記憶體入口一併讀取並檢查時間戳記，再呼叫 `src/machine_variation.py`。波動模組以 `pandas` 進行分組統計、時間差分、欄位合併與排名。
- **套件與用途**　`argparse` 解析命令列參數，`pathlib` 管理檔案路徑，`tempfile` 暫存輸出，`pandas` 讀取、分組與寫出 CSV，`matplotlib` 繪圖並儲存 PNG。
- **輸入與輸出**　接收清理後的 CSV 路徑、指定欄位、資源名稱及選填的百分位。產生該資源的統計表、機器排名表、直方圖及比較圖。
- **執行指令與狀態**　由第 4.6、4.8 節的指令呼叫。執行結果記於第 11 節。

### 4.10 `tests/test_memory_analysis.py`

- **目的與主要功能**　用小型資料確認記憶體統計、機器排名及四份輸出。
- **方法**　測試 0% 與 100% 端點、記憶體缺值及超出範圍的資料。驗證 CPU 空值的紀錄仍可用於記憶體統計，並核對輸出的百分位數、樣本標準差、變異係數、四分位距、5 分鐘變動和不足兩筆時的空值。
- **套件與用途**　`unittest` 執行測試，`csv` 核對表格，`math.sqrt` 計算預期樣本標準差，`pathlib` 與 `tempfile` 管理測試檔案。
- **輸入與輸出**　輸入程式內的小型 CSV 樣本，輸出終端機的測試結果及測試用暫存檔案。
- **執行指令**　`.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -p test_memory_analysis.py -v`。
- **已確認結果**　3 項記憶體測試皆通過。完整測試套件共 22 項通過。

### 4.11 `src/correlation_analysis.py`

- **目的與主要功能**　回答 RQ3。計算 CPU 和記憶體使用率的 Pearson 相關係數，並畫出散佈圖。
- **分析方法**　讀取 `cpu_util_percent` 和 `mem_util_percent`，檢查 0% 至 100% 範圍，以同一列兩欄的有效值作為一組。用 `pandas.Series.corr(method="pearson")` 計算 `r`。少於兩組或任一欄所有值相同時回報錯誤。
- **套件與用途**　`pandas` 讀取、篩選、計算相關係數及寫出 CSV，`matplotlib` 畫散佈圖，`argparse` 解析命令列，`pathlib` 和 `tempfile` 處理路徑與暫存輸出。
- **輸入與輸出**　讀取 `data/processed/server_usage_clean.csv`。輸出 `outputs/tables/cpu_memory_correlation.csv`、`outputs/figures/cpu_memory_scatter.png` 和終端機摘要。
- **執行指令**　`.\.venv\Scripts\python.exe -X utf8 -m src.correlation_analysis '.\data\processed\server_usage_clean.csv'`。
- **已確認結果**　187,962 筆完整配對，略過 1 筆 CPU 缺值。Pearson `r = 0.778209`，顯示整體有明顯正線性關聯。已用 Python 內建的 `statistics.correlation()` 獨立重算，表格和圖重跑後內容相同。

### 4.12 `tests/test_correlation_analysis.py`

- **目的與主要功能**　用小型資料檢查配對規則、相關係數和輸出。
- **方法**　用已知 `r = 0.5` 的三組資料測試，另確認程式會排除缺少任一欄的紀錄，並拒絕配對不足、固定值及超出範圍的輸入。
- **套件與用途**　`unittest` 比較結果，`csv` 讀取輸出表，`pathlib` 與 `tempfile` 處理測試檔案。
- **輸入與輸出**　輸入程式內的小型 CSV 樣本，輸出終端機結果及測試暫存檔。
- **執行指令**　`.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -p test_correlation_analysis.py -v`。
- **已確認結果**　4 項相關性測試皆通過，和前幾階段合計 21 項全部通過。

### 4.13 `src/cpu_patterns.py`

- **輸入與用途**　使用清理後的 `timestamp`、`machine_id`、`cpu_util_percent` 分析 RQ4 的 CPU 使用型態。略過 CPU 空值，以線性插值計算每台機器的 P25、P50、P75，並用 P75 − P25 計算 IQR。
- **分類**　先把 IQR 大於或等於全體機器 IQR 第 75 百分位的機器分到高度波動組。其餘機器的 P50 若大於或等於全體單機 P50 的中位數，就分到長期繁忙組，低於分界則分到多數閒置組。三組門檻均由資料決定，適用於本次觀測期間的相對比較。
- **代表機器**　每組依 P50 再依機器 ID 升序排列，切成較低與較高中位數兩半。每半在兩個座標上取中位數當中心，座標差各除以該半組在該軸的 IQR，再用歐幾里得距離衡量接近程度。軸 IQR 為 0 時使用 1 作比例。從有完整 12 小時資料的機器中，選取每半最接近中心的一台，距離相同時取較小的機器 ID。
- **觀測窗**　從清理檔最早相對時間戳記起算 12 小時，每 300 秒一個取樣點，開始時間包含在內，結束時間不包含。完整機器必須在 144 個時間點各有一筆有效觀測。折線只畫實際取樣點，虛線和陰影分別是觀測窗內中位數及 P25 至 P75。
- **輸出**　`cpu_machine_patterns.csv` 的 `complete_12h` 表示是否符合完整觀測窗。`within_category_median_band` 與 `distance_to_band_center` 記錄選樣分組和距離。`representative_order` 為 1 或 2 時分別代表較低、較高中位數半組，未選取則留空。兩張 PNG 的座標及路徑見第 8 節。
- **套件與用途**　`argparse` 解析輸入路徑，`pathlib` 處理路徑，`tempfile` 暫存輸出。`pandas` 計算分布、分類、時間點完整性並匯出 CSV，`matplotlib` 繪圖與套用繁體中文字型。
- **執行指令**　先完成 Phase 2，從專案根目錄執行 `.\.venv\Scripts\python.exe -X utf8 -m src.cpu_patterns '.\data\processed\server_usage_clean.csv'`。
- **本次結果**　CPU 中位數分界為 27.40%，IQR 分界約為 13.2594 百分點。左上長期繁忙 503 台，左下多數閒置 479 台，右側高度波動 328 台。917 台（70.0%）落在 IQR 10–15 百分點且 CPU 中位數 15%–35% 的矩形內。右側有 175 台的 CPU 中位數低於 27.40%。觀測窗為相對時間 39,600 秒起至 82,800 秒前，最後取樣在 82,500 秒。各組代表依較低、較高中位數排列，長期繁忙為 1051、910，多數閒置為 498、208，高度波動為 835、1215。

### 4.14 `src/memory_patterns.py` 與 `src/utilization_patterns.py`

- **用途與執行順序**　Phase 2 完成後，從專案根目錄執行 `.\.venv\Scripts\python.exe -X utf8 -m src.memory_patterns '.\data\processed\server_usage_clean.csv'`，分析 RQ4 的記憶體使用型態。CPU 和記憶體的入口都呼叫 `src/utilization_patterns.py`。
- **方法與輸入**　讀取 `timestamp`、`machine_id`、`mem_util_percent`，按第 4.13 節的方法重新計算門檻、機器分類與代表機器。散佈圖以單機記憶體 IQR 為橫軸、中位數為縱軸。折線圖使用 39,600 秒至 82,800 秒前的共同觀測窗，六台機器各有 144 筆取樣，最後取樣在 82,500 秒。
- **套件與輸出**　`pathlib` 處理路徑。共用模組以 `argparse` 解析參數、`tempfile` 暫存輸出、`pandas` 計算分布和選樣、`matplotlib` 繪圖及設定繁體中文字型。分類 CSV 與兩張 PNG 的名稱、座標及單位見第 8 節。
- **已確認結果**　中位數分界為 52.63%，IQR 分界約為 10.3287 百分點。長期繁忙 521 台（代表機器 5、669），多數閒置 461 台（421、208），高度波動 328 台（277、334）。984 台（75.1%）落在 IQR 6–12 百分點且記憶體中位數 30%–65% 的區域，右側有 194 台的中位數低於 52.63%。

### 4.15 `src/joint_machine_patterns.py`

- **輸入與檢查**　讀取 `cpu_machine_patterns.csv` 和 `memory_machine_patterns.csv` 的機器 ID、P50 和有效觀測筆數。每份檔案的機器 ID 必須唯一且有值，中位數必須介於 0% 到 100%，有效觀測至少一筆。
- **方法**　依 `machine_id` 一對一合併，只納入兩份表都有的機器。對兩欄各取全體配對機器中位數，作為該資源的分界。等於或高於分界劃為相對較高，再統計四種組合的機器數、占比，並記錄只出現在一份表的機器數。各台的中位數使用各資源的有效觀測，CPU 與記憶體有效筆數可以不同。
- **套件與輸出**　`pandas` 讀寫表格、合併與計算統計，`matplotlib` 繪製散佈圖，`argparse` 解析兩個輸入路徑，`pathlib` 處理路徑，`tempfile` 暫存輸出。輸出路徑與座標單位見第 8 節。
- **本次結果**　1,310 台機器可配對。CPU 分界為 27.40%，記憶體為 52.63%。兩者相對較高 524 台、兩者相對較低 523 台、CPU 較高且記憶體較低 132 台、CPU 較低且記憶體較高 131 台。

## 5. 使用的 Python 套件

| 套件名稱 | 用途 | 使用在哪些程式 | 是否為必要套件 |
| --- | --- | --- | --- |
| `pandas` | 讀寫表格、處理空值、分組、計算統計與分類 | `src/data_loader.py`、`src/data_cleaning.py`、`src/utilization_analysis.py`、`src/machine_variation.py`、`src/correlation_analysis.py`、`src/utilization_patterns.py`、`src/joint_machine_patterns.py` | 是，Phase 2–6 所需的第三方依賴 |
| `matplotlib` | 繪製直方圖、排名比較圖、散佈圖和折線圖，輸出 PNG | `src/utilization_analysis.py`、`src/correlation_analysis.py`、`src/utilization_patterns.py`、`src/joint_machine_patterns.py` | 是，Phase 3–6 所需的第三方依賴 |
| `argparse` | 解析命令列參數 | `src/check_data.py`、`src/data_cleaning.py`、`src/utilization_analysis.py`、`src/correlation_analysis.py` | 是，Python 內建 |
| `csv` | 解析 CSV，提供 CSV 格式錯誤類型 | `src/check_data.py`、`src/data_loader.py`、`src/data_cleaning.py`、`tests/test_cpu_analysis.py`、`tests/test_memory_analysis.py`、`tests/test_correlation_analysis.py` | 是，Python 內建 |
| `collections` | 使用 `Counter` 累計欄數分布 | `src/check_data.py` | 是，Python 內建 |
| `math` | 檢查有限值及計算測試的標準差預期值 | `src/check_data.py`、`tests/test_data_cleaning.py`、`tests/test_cpu_analysis.py`、`tests/test_memory_analysis.py` | 是，Python 內建 |
| `pathlib` | 讀寫路徑、建立輸出位置 | `src/` 下的程式、`tests/test_data_cleaning.py`、`tests/test_cpu_analysis.py`、`tests/test_memory_analysis.py`、`tests/test_correlation_analysis.py` | 是，Python 內建 |
| `re` | 驗證整數字串格式 | `src/data_cleaning.py` | 是，Python 內建 |
| `tempfile` | 建立輸出或測試用暫存目錄 | `src/data_cleaning.py`、`src/utilization_analysis.py`、`src/correlation_analysis.py`、`tests/test_data_cleaning.py`、`tests/test_cpu_analysis.py`、`tests/test_memory_analysis.py`、`tests/test_correlation_analysis.py` | 是，Python 內建 |
| `unittest` | 執行測試並驗證結果 | `tests/` 下的測試程式 | 是，測試所需，Python 內建 |
| `io` | 以 `StringIO` 提供記憶體中的 CSV 測試輸入 | `tests/test_check_data.py` | 是，該測試所需，Python 內建 |

`numpy`、`python-dateutil`、`pytz`、`tzdata` 由套件安裝程序依 `pandas` 的依賴設定安裝，專題程式未直接匯入這四個套件。`pip` 用於安裝作業。圖表使用非互動式 Agg 後端輸出 PNG。 [Matplotlib 後端說明](https://matplotlib.org/stable/users/explain/figure/backends.html)

## 6. 資料分析方法

描述統計分別使用清理後的 `cpu_util_percent` 和 `mem_util_percent`，每欄略過自己的缺值。目前每筆有效觀測的權重相同。取樣筆數較多的機器會在整體統計中占較多權重，這些統計涵蓋本次輸入的追蹤資料。

| 方法 | 目的 | 使用欄位 | 對應研究問題 | 如何解讀 | 限制 |
| --- | --- | --- | --- | --- | --- |
| 缺失、無效與重複檢查 | 衡量資料可用性並比較清理前後筆數 | `timestamp`、`machine_id`、`cpu_util_percent`、`mem_util_percent` | RQ1–RQ4 的資料前置 | 移除筆數可按原因核對，缺失值計數可解釋不同欄位的有效樣本數 | 檢查對象是所選四欄。相同機器和時間但不同使用率的紀錄只標記並保留 |
| 有效筆數及雙欄有效筆數 | 確認單欄統計與後續配對分析可用的觀測數 | `cpu_util_percent`、`mem_util_percent` | RQ1、RQ2；RQ3 資料前置 | CPU 有 187,962 筆、記憶體有 187,963 筆、兩欄皆有效有 187,962 筆 | 筆數只能說明可用資料量，無法衡量相關性 |
| 平均值 | 量化整體使用率的平均水準 | `cpu_util_percent`、`mem_util_percent`，分開計算 | RQ1、RQ2 | CPU 約 26.47%，記憶體約 48.95% | 受極端值和每台機器取樣筆數影響 |
| 中位數 | 描述有效觀測排序後的中間位置 | `cpu_util_percent`、`mem_util_percent`，分開計算 | RQ1、RQ2 | CPU 約 26.26%，記憶體約 51.24% | 單一中間值無法描述分布形狀或尾部 |
| 樣本標準差 | 衡量觀測值在平均值周圍的分散程度 | `cpu_util_percent`、`mem_util_percent`，分開計算 | RQ1、RQ2 | CPU 約 10.66 百分點，記憶體約 13.19 百分點。程式使用 `ddof=1`，計算時以有效筆數減 1 作分母 | 對極端值敏感，少於兩筆有效值時無法提供樣本標準差 |
| 最小值與最大值 | 描述本檔觀察到的使用率上下界 | `cpu_util_percent`、`mem_util_percent`，分開計算 | RQ1、RQ2 | CPU 約 0.50% 至 89.72%，記憶體約 2.30% 至 95.42% | 各界只代表觀察到的極端值，無法判斷大部分資料落在哪裡 |
| CPU 直方圖 | 觀察 CPU 使用率最常落在哪些區間 | `cpu_util_percent` | RQ1 | 橫軸為 CPU 使用率（%），縱軸為觀測筆數。20% 至未滿 25% 的區間最多，有 31,751 筆。約 73.30% 的觀測介於 15% 至未滿 40% | 每組寬 5 個百分點。改變組寬會影響分布的呈現 |
| 依機器分組求平均與排名比較 | 比較各機器在追蹤期間的平均 CPU 使用率 | `machine_id`、`cpu_util_percent` | RQ1，提供後續 RQ4 的 CPU 資料 | 1,310 台機器的平均 CPU 使用率介於 0.68% 與 47.27%。圖上每點是一台機器，可按排名從統計表查機器 ID 和有效觀測筆數 | 平均值會掩蓋使用率尖峰，且各機器的有效觀測筆數可能不同 |
| 記憶體直方圖 | 觀察記憶體使用率最常落在哪些區間 | `mem_util_percent` | RQ2 | 每組寬 5 個百分點。以目前清理檔重算，50% 至未滿 55% 的區間最多，共 32,646 筆 | 改變組寬會影響分布的呈現 |
| 依機器分組求平均與排名比較 | 比較各機器在追蹤期間的平均記憶體使用率 | `machine_id`、`mem_util_percent` | RQ2，提供後續 RQ4 的記憶體資料 | 1,310 台機器的平均使用率介於 4.44% 和 84.46%。圖上的每個點是一台機器，可用排名查表 | 平均值會掩蓋使用率尖峰，且各機器的有效觀測筆數可能不同 |
| Pearson 相關係數 | 衡量兩種使用率的線性關聯 | 同列的 `cpu_util_percent` 和 `mem_util_percent` | RQ3 | `r = 0.778209`，表示 CPU 使用率較高的觀測，記憶體使用率也傾向較高 | 整體係數混合了機器內和機器間的差異。同一台機器有多次觀測，因果推論需要額外研究設計 |
| CPU 與記憶體散佈圖 | 看出兩種使用率如何一起變動 | 同列的 `cpu_util_percent` 和 `mem_util_percent` | RQ3 | 每個點是一筆配對。橫軸是 CPU，縱軸是記憶體，兩軸均為百分比 | 密集區仍有點重疊，圖形用來觀察趨勢 |
| 雙資源逐台四象限比較 | 找出兩種使用率同時偏高、同時偏低或一高一低的機器 | 兩份分類表的 `machine_id` 與兩種使用率 P50 | RQ4 | 每個點是一台機器，各資源以全體配對機器的 P50 中位數分組 | 分界反映本次觀測中的相對水準。瓶頸判定需要工作負載、容量與效能指標 |

## 7. 研究問題與程式對應

| 研究問題 | 使用的程式 | 使用的分析方法 | 產生的圖表或表格 |
| --- | --- | --- | --- |
| RQ1　叢集的 CPU 使用率呈現什麼分布？ | `src/cpu_analysis.py`、`src/utilization_analysis.py`、`src/data_cleaning.py` | 描述統計、整體與逐台百分位數、CPU 直方圖、各機器平均使用率比較 | CPU 統計表、直方圖及各機器平均 CPU 表與圖，路徑見第 8 節 |
| RQ2　叢集的記憶體使用率呈現什麼分布？ | `src/memory_analysis.py`、`src/utilization_analysis.py`、`src/machine_variation.py` | 描述統計、整體與逐台百分位數、逐台波動、記憶體直方圖與平均值比較 | 記憶體統計表、逐台統計表、直方圖及平均值比較圖，路徑見第 8 節 |
| RQ3　CPU 使用率與記憶體使用率是否具有相關性？ | `src/correlation_analysis.py` | 同列配對、Pearson 相關係數、散佈圖 | `cpu_memory_correlation.csv`、`cpu_memory_scatter.png` |
| RQ4　不同機器之間是否存在資源使用不均衡？ | `src/cpu_patterns.py`、`src/memory_patterns.py`、`src/utilization_patterns.py`、`src/joint_machine_patterns.py` | 各資源以單機中位數及 IQR 分類並查看代表機器的 12 小時變化。依機器 ID 合併中位數，比較兩種使用率的四種組合 | 各資源的逐台分類表、散佈圖、代表機器折線圖，以及雙資源逐台表、四組統計表和四象限散佈圖 |

## 8. 圖表與輸出檔案清單

以下列出 Phase 2–6 的輸出。實際驗證狀態列於第 11 節。

Phase 7 將現有分析結果整理為 `docs/index.html` 與 `docs/report.css`（早期曾一併產生 `docs/index.md`，已於 Phase 8 雙語網頁定稿後移除）。

Phase 8 的網頁報告提供中文版（`docs/index.html`）與英文版（`docs/en.html`），共用純色配色（`docs/report.css`）、11 節章節導覽與中英文雙向切換按鈕，並將報告引用的 10 張圖表與 9 份 CSV 同步放置於 `docs/figures/` 與 `docs/tables/`，使 `docs/` 可獨立部署於 GitHub Pages（`/docs` 資料夾）。

| 檔案名稱 | 內容 | 對應研究問題 | 產生程式 |
| --- | --- | --- | --- |
| `data/processed/server_usage_clean.csv` | 187,963 筆有欄名的清理資料，包含時間、機器 ID、CPU 與記憶體使用率 | RQ1–RQ4 的資料前置 | `src/data_cleaning.py` |
| `outputs/tables/cleaning_summary.csv` | `metric`、`value` 兩欄的清理摘要，包括清理前後筆數、缺失值、無效值、重複筆數及兩欄都有效的筆數 | RQ1–RQ4 的資料前置 | `src/data_cleaning.py` |
| `outputs/tables/basic_utilization_stats.csv` | CPU 與記憶體各一列，列出有效筆數、平均值、中位數、樣本標準差、最小值與最大值 | RQ1、RQ2 的基本統計 | `src/data_cleaning.py` |
| `outputs/tables/cpu_utilization_stats.csv` | CPU 的有效筆數、平均值、中位數、樣本標準差、最小值、最大值及六個百分位數 | RQ1 | `src/cpu_analysis.py` |
| `outputs/tables/machine_mean_cpu_utilization.csv` | 各機器的 CPU 使用率、百分位數、波動、5 分鐘變動與各項排名。欄位見第 4.6 節 | RQ1，支援 RQ4 | `src/cpu_analysis.py`、`src/machine_variation.py` |
| `outputs/figures/cpu_utilization_histogram.png` | CPU 使用率直方圖。橫軸為 CPU 使用率（%），縱軸為觀測筆數 | RQ1 | `src/cpu_analysis.py` |
| `outputs/figures/machine_mean_cpu_utilization.png` | 各機器平均 CPU 比較圖。橫軸為機器排名，縱軸為平均使用率（%） | RQ1，支援 RQ4 | `src/cpu_analysis.py` |
| `outputs/tables/cpu_machine_patterns.csv` | 各機器的 CPU 分類、平均值、P25、P50、P75、IQR、12 小時資料完整性及代表機器選取資訊 | RQ4 | `src/cpu_patterns.py` |
| `outputs/figures/cpu_median_iqr_scatter.png` | 全局散佈圖。橫軸為單機 CPU 四分位距（百分點），縱軸為單機 CPU 中位數（%） | RQ4 | `src/cpu_patterns.py` |
| `outputs/figures/cpu_representative_12h.png` | 六台代表機器的折線。橫軸為經過時間（小時），縱軸為 CPU 使用率（%） | RQ4 | `src/cpu_patterns.py` |
| `outputs/tables/memory_utilization_stats.csv` | 記憶體的有效筆數、平均值、中位數、樣本標準差、最小值、最大值與六個百分位數 | RQ2 | `src/memory_analysis.py` |
| `outputs/tables/machine_mean_memory_utilization.csv` | 逐台記憶體使用率、九個百分位數、波動、5 分鐘變動與排名，詳見第 4.6、4.8 節 | RQ2，支援 RQ4 | `src/memory_analysis.py`、`src/machine_variation.py` |
| `outputs/figures/memory_utilization_histogram.png` | 記憶體直方圖。橫軸為記憶體使用率（%），縱軸為觀測筆數 | RQ2 | `src/memory_analysis.py` |
| `outputs/figures/machine_mean_memory_utilization.png` | 各機器平均記憶體比較圖。橫軸為機器排名，縱軸為平均記憶體使用率（%） | RQ2，支援 RQ4 | `src/memory_analysis.py` |
| `outputs/tables/memory_machine_patterns.csv` | 逐台記憶體分類、四分位數、IQR、12 小時資料完整性與代表機器 | RQ4 | `src/memory_patterns.py` |
| `outputs/figures/memory_median_iqr_scatter.png` | 全局散佈圖。橫軸為單機記憶體 IQR（百分點），縱軸為單機記憶體使用率中位數（%） | RQ4 | `src/memory_patterns.py` |
| `outputs/figures/memory_representative_12h.png` | 六台代表機器的折線。橫軸為經過時間（小時），縱軸為記憶體使用率（%） | RQ4 | `src/memory_patterns.py` |
| `outputs/tables/cpu_memory_machine_patterns.csv` | 逐台 CPU、記憶體使用率中位數、有效觀測筆數及四象限分組 | RQ4 | `src/joint_machine_patterns.py` |
| `outputs/tables/cpu_memory_machine_groups.csv` | 四組機器數、占比、兩項分界與機器配對數 | RQ4 | `src/joint_machine_patterns.py` |
| `outputs/figures/cpu_memory_machine_quadrants.png` | 每點一台機器。橫軸為 CPU 中位數，縱軸為記憶體中位數，單位均為 % | RQ4 | `src/joint_machine_patterns.py` |
| `outputs/tables/cpu_memory_correlation.csv` | Pearson 相關係數、完整配對筆數與缺值排除筆數 | RQ3 | `src/correlation_analysis.py` |
| `outputs/figures/cpu_memory_scatter.png` | CPU 使用率（橫軸，%）和記憶體使用率（縱軸，%）的散佈圖 | RQ3 | `src/correlation_analysis.py` |

CPU 與記憶體使用率以百分比記錄，樣本標準差以百分點解讀。Phase 1 的格式檢查與測試結果顯示在終端機。

## 9. 執行環境

| 項目 | 已確認資訊 |
| --- | --- |
| 作業系統 | Microsoft Windows 25H2，64 位元，系統組建 26200 |
| 命令環境 | PowerShell 7.6.9，從專案根目錄執行 |
| Python | `.venv` 使用 Python 3.11.4（64 位元） |
| 虛擬環境設定 | `.venv/pyvenv.cfg` 的 `include-system-site-packages = false`。執行命令直接使用 `.\.venv\Scripts\python.exe` |
| 直接依賴 | `pandas 2.2.3`、`matplotlib 3.11.2`，由 `requirements.txt` 固定版本 |
| 已安裝的間接依賴 | `numpy 2.4.6`、`python-dateutil 4.0.0`、`pytz 2026.6`、`tzdata 2026.6`，以及繪圖安裝帶入的 `contourpy 1.3.3`、`cycler 0.12.1`、`fonttools 4.69.1`、`kiwisolver 1.5.1`、`packaging 26.4`、`pillow 13.0.0`、`pyparsing 3.3.3`。這些是本機版本，`requirements.txt` 未分別固定其版本 |
| 套件安裝工具 | `pip 23.1.2` |
| 原始資料 | 本機實測 `資料/server_usage.csv`。原始 CSV 無標題列。程式以 `utf-8-sig` 讀取，接受 UTF-8 檔案有或沒有 BOM |
| 命令列編碼 | 指令使用 `-X utf8`，便於正確顯示繁體中文輸出 |

其他作業系統的執行結果尚未確認。

## 10. 如何重新執行專題

1. **準備原始資料。** 本機已有 `資料/server_usage.csv`。重新取得資料時，可從官方頁面下載並驗證壓縮檔，解壓縮後把 `server_usage.csv` 放到 `data/raw/`。 [Alibaba 2017 Trace 官方下載說明](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-v2017/README2017.md)
2. **在根目錄建立虛擬環境並安裝套件。** 已有 `.venv` 時可從安裝指令開始。

   ```powershell
   py -3.11 --version
   py -3.11 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

3. **執行測試，接著檢查原始資料。**

   ```powershell
   .\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -v
   .\.venv\Scripts\python.exe -X utf8 .\src\check_data.py '.\資料\server_usage.csv'
   ```

   本機這份資料預期回報第 37,562 筆的必填欄位空白，並以結束碼 `1` 提醒。請先確認終端機報告中的欄數和異常內容。本資料的欄數正確，下一步的清理規則能保留同筆的有效記憶體值。若換了資料檔且出現不同的異常，先核對來源與格式。

4. **執行清理與基本統計。**

   ```powershell
   .\.venv\Scripts\python.exe -X utf8 -m src.data_cleaning '.\資料\server_usage.csv'
   ```

   若原始 CSV 位於 `data/raw/`，將檢查與清理指令的最後一個參數改成 `'.\data\raw\server_usage.csv'`。成功執行後會更新第 8 節的三份 Phase 2 輸出。以本機這份資料重跑，清理前後應各有 187,963 筆。

5. **執行 CPU 使用率分析。**

   ```powershell
   .\.venv\Scripts\python.exe -X utf8 -m src.cpu_analysis '.\data\processed\server_usage_clean.csv'
   ```

   這一步產生第 8 節的兩份 CPU 統計表及兩張 CPU 圖表。

6. **執行記憶體使用率分析。**

   ```powershell
   .\.venv\Scripts\python.exe -X utf8 -m src.memory_analysis '.\data\processed\server_usage_clean.csv'
   ```

   這一步產生第 8 節的兩份記憶體統計表及兩張記憶體圖表。

7. **執行 CPU 與記憶體相關性分析。**

   ```powershell
   .\.venv\Scripts\python.exe -X utf8 -m src.correlation_analysis '.\data\processed\server_usage_clean.csv'
   ```

   這一步產生第 8 節的 Pearson 相關係數表與散佈圖。

   本次使用工作區現有的清理檔。逐筆比對 Phase 2 重建版後，確認時間、機器 ID 和缺值位置一致，CPU 和記憶體使用率的最大差異為 4.93334 × 10⁻⁹ 百分點。兩版的 Pearson `r` 差約 1.02 × 10⁻¹³，取到小數點後六位均為 0.778209。

8. **執行 CPU 與記憶體的逐台分類。**

   ```powershell
   .\.venv\Scripts\python.exe -X utf8 -m src.cpu_patterns '.\data\processed\server_usage_clean.csv'
   .\.venv\Scripts\python.exe -X utf8 -m src.memory_patterns '.\data\processed\server_usage_clean.csv'
   ```

   兩種資源分別產生分類表、全局散佈圖和六台代表機器的 12 小時折線圖。

9. **執行同台機器的雙資源比較。**

   ```powershell
   .\.venv\Scripts\python.exe -X utf8 -m src.joint_machine_patterns '.\outputs\tables\cpu_machine_patterns.csv' '.\outputs\tables\memory_machine_patterns.csv'
   ```

   以第 8 步的兩份逐台分類表為輸入，產生兩份 CSV 和一張四象限散佈圖。

## 11. 執行紀錄

以下列出已實際執行的紀錄。

| 日期 | 程式 | 執行目的 | 執行狀態 | 備註 |
| --- | --- | --- | --- | --- |
| 2026-11-27 | `tests/test_check_data.py`、`tests/test_data_cleaning.py` | 重跑全部單元測試 | 通過 | 使用 `unittest discover -s tests -v`，6 項資料檢查測試及 4 項清理測試全部通過 |
| 2026-11-27 | `src/check_data.py` | 驗證真實 CSV 的欄數、筆數及缺失 | 已執行，必填值檢查未通過（結束碼 `1`） | 187,963 筆、每筆 8 欄、無標題列。第 37,562 筆有 5 個必填欄位空白 |
| 2026-11-27 | `src.data_cleaning`（呼叫 `src/data_loader.py`） | 在暫存專案目錄從原始檔重建三份 CSV | 成功（結束碼 `0`） | 三份輸出與工作區既有檔案逐位元組相同，原始檔 SHA-256 一致 |
| 2026-11-27 | `pip check` | 檢查虛擬環境的套件依賴 | 通過 | 未發現套件依賴衝突 |
| 2026-11-27 | `tests/test_cpu_analysis.py` 及前兩階段的測試 | 驗證 CPU 統計、機器排序、缺值、無效輸入及圖表輸出 | 通過 | 使用 `unittest discover -s tests -v`，14 項皆通過 |
| 2026-11-27 | `src.cpu_analysis` | 產生真實資料的 CPU 統計及圖表 | 成功（結束碼 `0`） | 兩份 CSV 及兩張 PNG 已產生並可重現。獨立重算整體及各機器平均值，核對圖表、直方圖總筆數和原始檔 SHA-256 |
| 2026-11-27 | `tests/test_memory_analysis.py` 及前幾階段的測試 | 驗證記憶體統計、機器排名、缺值及輸出 | 通過 | 使用 `unittest discover -s tests -v`，17 項皆通過 |
| 2026-11-27 | `src.memory_analysis` | 產生並驗證真實資料的記憶體統計及圖表 | 成功（結束碼 `0`） | 兩份 CSV 及兩張 PNG 重跑後內容一致。已獨立重算整體與各機器的統計，核對原始檔及 Phase 2–3 輸出的 SHA-256，並重跑 CPU 分析確認其四份輸出內容一致 |
| 2026-12-04 | `tests/test_correlation_analysis.py` 及前幾階段的測試 | 驗證配對、相關係數、異常資料與輸出 | 通過 | 使用 `unittest discover -s tests -v`，21 項皆通過 |
| 2026-12-04 | `src.correlation_analysis` | 計算 Pearson 相關係數及繪製散佈圖 | 成功（結束碼 `0`） | 配對 187,962 筆，排除 1 筆，`r = 0.778209`。獨立重算結果吻合，重新產生的 CSV 和 PNG 內容一致 |
| 2026-12-04 | `src.cpu_analysis` 與完整測試套件 | 更新整體與逐台 CPU 百分位數 | 成功（結束碼 `0`） | 在暫存專案目錄以第 4.6 節指令執行，輸入指定為工作區的清理後 CSV。兩次產生的 CPU CSV 內容一致，獨立重算的 7,866 個百分位值全部吻合。只發布兩份 CPU CSV。執行 `unittest discover -s tests -v` 共 21 項測試全部通過，`pip check` 通過 |
| 2026-12-04 | `src.cpu_analysis` 與完整測試套件 | 新增逐台 CPU 波動統計 | 成功（結束碼 `0`） | 以第 4.6 節指令在暫存專案目錄讀取現有清理檔，兩次產生的逐台 CSV 內容一致。獨立核對 37,990 個新增值及排名，發布 1,310 列、39 欄的逐台 CSV。`unittest discover -s tests -v` 共 22 項全部通過，`pip check` 通過 |
| 2026-12-04 | `src.cpu_patterns` 與完整測試套件 | 逐台 CPU 分類及六台代表機器的 12 小時比較 | 成功（結束碼 `0`） | 以第 4.13 節指令產生 CSV 和兩張 PNG。獨立重算 1,310 台機器的散佈座標、分類與選樣，核對六台機器的 864 筆觀測。三個輸出重跑後 SHA-256 一致，兩張 PNG 已檢視。22 項測試及 `pip check` 均通過 |
| 2026-12-04 | `src.memory_analysis`、`src.memory_patterns`、`src.cpu_patterns` 與完整測試套件 | 記憶體百分位數、波動、分類與 12 小時比較，核對 CPU 分類輸出 | 成功（結束碼 `0`） | 在暫存目錄以第 4.8、4.13、4.14 節指令讀取目前清理檔。獨立核對整體及 1,310 台機器的統計、分類、選樣與 864 筆折線觀測。發布三份記憶體 CSV 和兩張 PNG，重跑內容相同，兩張圖已檢視。CPU 分類的三個輸出與既有檔案逐位元組相同。22 項測試及 `pip check` 通過 |
| 2026-12-10 | `src.joint_machine_patterns` | 比較同一台機器的 CPU 與記憶體使用率中位數 | 成功（結束碼 `0`） | 依第 10 節指令配對 1,310 台，產生兩份 CSV 和一張 PNG。從清理後 CSV 獨立重算逐台中位數、分組及占比，結果一致。已檢視圖表並核對報告連結，本次未執行單元測試套件。 |
| 2026-12-10 | Phase 7 結果報告 | 核對 RQ1–RQ4 的統計、圖表與報告連結 | 通過 | 22 項單元測試通過。依現有清理檔重建兩張直方圖，核對有效筆數、最高區間筆數、Pearson 係數、四象限台數及報告的本機資產路徑 |
| 2026-12-10 | Phase 8 網頁報告 | 核對純色樣式、章節導覽與圖表 | 通過 | 檢查 8 個章節、10 張圖的連結及報告數字。在瀏覽器預覽桌面和手機寬度 |
| 2026-12-10 | Phase 8 網頁報告（路徑與章節框架更新） | 確認 `docs/figures/`、`docs/tables/` 與 `docs/index.html`、`docs/index.md` 全部本機相對路徑與資產完整 | 通過 | 10 張 PNG 與 9 份 CSV 已同步至 `docs/`，全面移除 `../outputs/` 依賴並補上資料規格表、10 張圖表編號卡、討論、學習心得、團隊分工與頁尾框架 |
| 2026-12-10 | Phase 8 中英文雙語網頁報告 | 驗證 `docs/index.html` 與 `docs/en.html` 全部本機連結、章節錨點與殘留字樣 | 通過 | 兩頁各 42 筆本機引用、全部章節錨點皆存在，缺失檔案 0、缺失錨點 0、無 `../`／`%%`／待填殘留 |

## 12. 尚未完成的項目

- **交付成果**　Phase 8 的簡報待完成。

## 13. 程式修改紀錄

工作區目前沒有 Git 歷史可供查證。缺少歷史日期的變更以專題階段記錄。

| 版本或日期 | 修改程式 | 修改內容 | 修改原因 |
| --- | --- | --- | --- |
| Phase 1（日期未知） | `src/check_data.py`、`tests/test_check_data.py` | 建立原始資料檢查程式及小型測試，累計各欄數的筆數，並回報最先出現的異常 | 確認 CSV 格式與必填值，讓資料檢查可以重新執行 |
| Phase 2（日期未知） | `src/data_loader.py`、`src/data_cleaning.py`、`tests/test_data_cleaning.py` | 新增四欄讀取、資料清理、基本統計與三份 CSV 輸出，並加入小型資料及輸出一致性測試 | 建立可重現的清理流程，保留有用的測量並記錄清理差異 |
| Phase 3（2026-11-27） | `src/cpu_analysis.py`、`tests/test_cpu_analysis.py`、`src/data_cleaning.py` | 新增 CPU 分析指令與 4 項測試。共用統計函式改為可指定欄位，Phase 2 的三份輸出重跑後內容一致 | 以相同規則計算 CPU 統計，完成 RQ1 的直方圖及機器比較 |
| Phase 4（2026-11-27） | `src/memory_analysis.py`、`src/utilization_analysis.py`、`src/cpu_analysis.py`、`tests/test_memory_analysis.py` | 新增記憶體分析與 3 項測試。將 CPU 與記憶體相同的步驟放入共用模組，並驗證 CPU 輸出內容一致 | 完成 RQ2 的統計、直方圖和機器比較，讓兩種資源共用一套計算與畫圖流程 |
| Phase 5（2026-12-04） | `src/correlation_analysis.py`、`tests/test_correlation_analysis.py` | 新增完整配對檢查、Pearson 相關係數、散佈圖及 4 項測試 | 完成 RQ3，呈現兩種使用率的線性關聯 |
| CPU 百分位數補充（2026-12-04） | `src/cpu_analysis.py`、`src/utilization_analysis.py`、`tests/test_cpu_analysis.py` | 增加 CPU 的整體及逐台百分位欄位，擴充輸出測試。已更新 `README.md` 與 `說明.md` 的輸出說明。套件與圖表變更皆為無，已核對 `requirements.txt` | 補充 RQ1 的 CPU 分布統計及 RQ4 比較所需的逐台資料 |
| 逐台 CPU 波動（2026-12-04） | 新增 `src/machine_variation.py`，修改 `src/cpu_analysis.py`、`src/utilization_analysis.py`、`tests/test_cpu_analysis.py` | 在逐台 CPU 表新增分布離散度、5 分鐘變動、覆蓋情形和排名。更新 `README.md` 與 `說明.md` 的輸出說明。套件與圖表變更皆為無，已核對 `requirements.txt` | 以分布與時間順序兩種方式衡量各台機器的 CPU 使用率波動，支援 RQ1 與 RQ4 |
| 逐台 CPU 分類（2026-12-04） | 新增 `src/cpu_patterns.py` | 新增一份分類 CSV 和兩張 PNG，圖表的路徑、座標及單位見第 8 節。更新 `README.md` 與 `說明.md`，已核對 `requirements.txt`，無新增 Python 套件 | 比較 RQ4 的 CPU 使用型態和代表機器的時序變動 |
| 記憶體統計與分類（2026-12-04） | 修改 `src/memory_analysis.py`、`src/cpu_patterns.py`、`tests/test_memory_analysis.py`，新增 `src/memory_patterns.py`、`src/utilization_patterns.py` | 更新記憶體百分位及逐台波動，提供兩資源共用的分類流程，新增記憶體分類表及兩張 PNG。圖表路徑、座標及單位見第 8 節。更新 `README.md`、`說明.md`，已核對 `requirements.txt`，無新增套件 | 補充 RQ2 的分布及波動分析，完成 RQ4 的記憶體使用型態與代表機器時序比較 |
| 雙資源逐台比較（2026-12-10） | 新增 `src/joint_machine_patterns.py` | 新增四象限比較與三份分析輸出，更新 `README.md`、`說明.md` 和 `docs/index.md`。核對 `requirements.txt`，沿用既有套件 | 補上 RQ4 的 CPU 與記憶體合併比較 |
| Phase 7（2026-12-10） | `docs/index.html`、`docs/report.css` | 新增瀏覽器版結果報告，同步整理 Markdown 報告及連結。依現有清理檔更新兩張使用率直方圖 | 讓 RQ1–RQ4 的數據、圖說、結論和重現指令可在同一份報告查閱 |
| Phase 8（2026-12-10） | `docs/index.html`、`docs/report.css` | 改用純色與單欄正文，分行整理 HTML，補上研究背景和未來工作 | 讓網頁易讀，並方便手動修改文字 |
| Phase 8 路徑與框架補強（2026-12-10） | `docs/index.html`、`docs/report.css`、`docs/index.md`、`README.md`、`PROGRAM_DOCUMENTATION.md`，並同步複製資產至 `docs/figures/` 與 `docs/tables/` | 修正為 `/docs` 自包含相對路徑與 GitHub 連結；補齊資料規格與清理表、10 張圖表呈現、討論、學習心得、重現步驟、參考文獻、團隊分工與頁尾框架 | 支援 GitHub Pages `/docs` 部署不破圖，並補齊期末報告必備架構供組員自行填寫 |
| Phase 8 內容完稿與英文版網頁（2026-12-10） | 新增 `docs/en.html`，修改 `docs/index.html`、`docs/report.css`、`README.md`、`PROGRAM_DOCUMENTATION.md` | 補完第 07 節討論、第 08 節六位組員心得、修正第 11 節分工與 RQ 編號、清除多餘註解與錯誤字樣、補上第 10 組標示，並新增完整英文版與中英文雙向切換鈕 | 完整定稿中英文雙語網頁報告並支援中英文自由切換 |
| 精簡儲存庫冗餘文件（2026-12-10） | 刪除 `docs/index.md`、`說明.md`；修改 `README.md`、`docs/index.html`、`docs/en.html`、`PROGRAM_DOCUMENTATION.md` | 移除已過時的精簡 Markdown 報告與重疊的檔案簡介表，同步清除對應連結 | 保持 GitHub 專案結構精簡且不留死連結 |
