# 阿里巴巴叢集追蹤資料中的 CPU 與記憶體使用率分析

本專題以 Alibaba Cluster Trace 2017 的 `server_usage.csv` 分析 CPU 與記憶體使用率的分布、相關性，以及機器間的使用差異。完整規劃見 `PROJECT_PLAN.md`。

[瀏覽器版結果報告（中文）](docs/index.html) · [English Report](docs/en.html) · [Markdown 版報告](docs/index.md)

## 資料來源

目前的原始檔位於 `資料/server_usage.csv`。若從頭建立專題環境，可依官方說明下載並驗證壓縮檔，再將解壓縮後的 `server_usage.csv` 放到 `data/raw/`。 [官方下載與驗證說明](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-v2017/README2017.md)

官方規格定義此 CSV 有 8 欄、無標題列。前四欄依序為相對時間戳記（秒）、機器 ID、CPU 使用率（%）和記憶體使用率（%）。 [官方 Schema](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-v2017/schema.csv) · [2017 Trace 文件](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-v2017/trace_201708.md)

## Phase 1 環境與資料檢查

在專案根目錄開啟 PowerShell。先確認 Python 3.11 可用，首次執行時建立虛擬環境。檢查程式及測試只使用 Python 內建模組。

```powershell
py -3.11 --version
py -3.11 -m venv .venv
```

在小型測試資料上驗證讀取，再檢查現有 CSV。

```powershell
.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -X utf8 .\src\check_data.py '.\資料\server_usage.csv'
```

若資料存放於 `data/raw/`，將最後一個指令的資料路徑改成 `'.\data\raw\server_usage.csv'`。程式逐列檢查欄數和必填數值，並顯示檔案大小、筆數及預期欄位順序。若欄數或必填數值有問題，程式會回報異常筆數、第一筆異常的欄位，並以結束碼 `1` 表示資料未通過檢查。

### 本機檢查結果

- 專案 `.venv` 使用 Python 3.11.4。第一階段的 6 項測試全部通過，當時使用的是 Python 內建模組。
- 原始 CSV 為 19,030,775 bytes（18.15 MiB），無標題列。逐列讀取共得到 187,963 筆，全部為 8 欄。
- 第 37,562 筆的 CPU、磁碟和三個平均負載欄位為空白。全檔只有這一筆未通過必填數值檢查，該筆的記憶體使用率有值。
- 另一次測試將全部 187,963 筆的前四欄以文字載入，Python 程序的記憶體峰值約為 85 MiB，讀取前可用記憶體約為 962 MiB。以這次測試的範圍，前四欄可一次讀入。

## Phase 2 讀取與清理

在專案根目錄開啟 PowerShell，安裝清理程式的套件後，先執行測試，再處理原始 CSV。

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -X utf8 -m src.data_cleaning '.\資料\server_usage.csv'
```

若原始檔位於 `data/raw/`，將最後一個指令的資料路徑改成 `'.\data\raw\server_usage.csv'`。

### 清理規則與目的

1. **檢查欄數、選取欄位。** 原始檔以唯讀方式開啟，每筆須有 8 欄。程式按固定順序保留時間戳記、機器 ID、CPU 使用率與記憶體使用率。這四欄在 Phase 1 的本機實測可一次載入。
2. **驗證資料型態與百分比。** 時間戳記與機器 ID 須為整數。CPU 和記憶體須為 0 至 100 的有限數值，包含兩個端點。這可避免以錯誤型態分組或把無效數值納入統計。清理報表分別計算空白欄位與無效數值。 [官方使用率說明](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-v2017/trace_201708.md#machine-utilizationserver_usagecsv)
3. **保留可用的測量。** 時間或機器 ID 無效時，該筆無法對應到測量時間與機器，因此移除。若兩種使用率皆無有效值也移除。單一使用率缺漏時保留該筆，有效的一欄仍可用於各自的統計，缺漏的一欄在清理後的 CSV 留空。
4. **移除重複。** 四欄的清理值完全相同時只留首筆，避免同樣的測量重複計入。同一台機器、同一時間有不同使用率組合時，保留各組合並在清理報表中記錄受影響的筆數。
5. **核對筆數與統計。** 比較清理前後的筆數和移除原因。CPU 和記憶體分別使用各自有效的值計算筆數、平均數、中位數、樣本標準差、最小值和最大值。報表也記錄兩種使用率皆有效的筆數，供後續相關性分析使用。

### 輸出檔案

- `data/processed/server_usage_clean.csv` 包含四個有欄名的清理後欄位。
- `outputs/tables/cleaning_summary.csv` 記錄缺失值、無效值、移除筆數與清理前後的筆數。
- `outputs/tables/basic_utilization_stats.csv` 是 CPU 與記憶體使用率的基本統計。使用率以 `%` 記錄，標準差以百分點解讀。

### 本機清理結果

清理前後都是 187,963 筆。所選四欄中有 1 個 CPU 缺值，其餘非空白值皆通過型態與範圍檢查，重複紀錄為 0 筆。CPU 有 187,962 筆有效值，記憶體有 187,963 筆有效值。已逐列核對清理後的資料，並確認原始檔的 SHA-256 與執行前一致。

## Phase 3 CPU 使用率分析（RQ1）

先完成 Phase 2。Phase 3 直接讀取清理後的 CSV，分析時略過 CPU 空值。請從專案根目錄執行。

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -p test_cpu_analysis.py -v
.\.venv\Scripts\python.exe -X utf8 -m src.cpu_analysis '.\data\processed\server_usage_clean.csv'
```

- `outputs/tables/cpu_utilization_stats.csv` 列出有效筆數、平均值、中位數、樣本標準差、最小值、最大值，以及 P25、P50、P75、P90、P95、P99。
- `outputs/figures/cpu_utilization_histogram.png` 以 5 個百分點為一組，呈現各組的 CPU 觀測筆數。
- `outputs/tables/machine_mean_cpu_utilization.csv` 按各機器的平均 CPU 使用率由高到低排序，列出排名、機器 ID、有效與缺值筆數、平均使用率、九個百分位數、分布離散程度及 5 分鐘變動。
- `outputs/figures/machine_mean_cpu_utilization.png` 以排名為橫軸、平均 CPU 使用率（%）為縱軸，每個點代表一台機器，可用同名 CSV 查找機器 ID。

整體統計合併所有有效觀測，每筆等權。逐台統計只用該機器的有效觀測。兩表的百分位數都採線性插值，P50 等於中位數。

逐台波動可按樣本標準差（`sample_std_pp`）、變異係數（`cv_percent`）、四分位距（`iqr_pp`）或平均 5 分鐘絕對變動（`mean_abs_5m_change_pp`）比較。`pp` 表示百分點。變異係數以百分比表示，平均使用率越接近零，這個值越容易放大。5 分鐘變動只採同台機器相隔 300 秒的有效觀測。完整欄位與計算規則見第 4.6 節。 [PROGRAM_DOCUMENTATION.md](PROGRAM_DOCUMENTATION.md)

本機納入 1,310 台機器的 187,962 筆有效 CPU 觀測，排除 1 筆 CPU 空值。平均使用率為 26.47%，中位數為 26.26%，P95 為 43.86%，P99 為 50.36%。以目前清理後的 CSV 每 5 個百分點分組，20% 至未滿 25% 的區間筆數最多，共 31,750 筆。

詳細方法、限制與執行紀錄見 [PROGRAM_DOCUMENTATION.md](PROGRAM_DOCUMENTATION.md)。

## Phase 4 記憶體使用率分析（RQ2）

從 Phase 2 的清理後 CSV 讀取 `machine_id` 和 `mem_util_percent`。整體統計和每台機器的平均值都使用有效的記憶體觀測。從專案根目錄執行以下指令。

```powershell
.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -p test_memory_analysis.py -v
.\.venv\Scripts\python.exe -X utf8 -m src.memory_analysis '.\data\processed\server_usage_clean.csv'
```

- `outputs/tables/memory_utilization_stats.csv` 列出有效筆數、平均值、中位數、樣本標準差、最小值、最大值，以及 P25、P50、P75、P90、P95、P99。
- `outputs/figures/memory_utilization_histogram.png` 以 5 個百分點為一組，顯示各使用率區間的觀測筆數。
- `outputs/tables/machine_mean_memory_utilization.csv` 按各機器的平均記憶體使用率由高到低排列，列出有效觀測筆數、九個百分位數、樣本標準差、變異數、變異係數、四分位距、中位數絕對偏差、全距、5 分鐘變動和各項排名。
- `outputs/figures/machine_mean_memory_utilization.png` 按平均記憶體使用率由高到低排列，每個點代表一台機器。

本機有 1,310 台機器、187,963 筆有效記憶體觀測。平均使用率為 48.95%，中位數為 51.24%。以目前清理後的 CSV 每 5 個百分點分組時，50% 至未滿 55% 的區間最多，共 32,646 筆。

百分位數採線性插值。整體統計每筆有效觀測等權，逐台統計使用該機器的有效觀測。樣本標準差、四分位距和 5 分鐘變動以百分點表示，變異係數以百分比表示。5 分鐘變動只用同台機器相隔 300 秒的有效觀測。

## Phase 5 CPU 與記憶體相關性（RQ3）

使用 Phase 2 的清理後 CSV。每筆資料的 CPU 與記憶體使用率配成一對，兩欄都有值才納入。請從專案根目錄執行。

```powershell
.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -p test_correlation_analysis.py -v
.\.venv\Scripts\python.exe -X utf8 -m src.correlation_analysis '.\data\processed\server_usage_clean.csv'
```

- `outputs/tables/cpu_memory_correlation.csv` 記錄 Pearson `r`、配對筆數及缺值排除筆數。
- `outputs/figures/cpu_memory_scatter.png` 的每個點是一筆完整配對，橫軸是 CPU 使用率，縱軸是記憶體使用率，單位都是百分比。

Pearson `r` 介於 -1 和 1，用來描述兩個欄位的線性關聯。正值表示一欄較高時，另一欄也傾向較高。這裡將所有機器的觀測合在一起，同一台機器會出現多次。因果推論需要額外的研究設計。

本機有 187,962 筆完整配對，略過 1 筆 CPU 缺值。Pearson `r = 0.778209`，顯示整體有明顯正線性關聯。現有清理檔與 Phase 2 重建版的小數精度略有差異，兩版計算的 `r` 取到小數點後六位相同。

## Phase 6 各台機器的集中趨勢與波動（RQ4）

從專案根目錄執行，沿用 Phase 2 的清理後 CSV 和現有 Python 套件。圖表使用微軟正黑體或受支援的繁體中文字型，例如 Noto Sans TC。

```powershell
.\.venv\Scripts\python.exe -X utf8 -m src.cpu_patterns '.\data\processed\server_usage_clean.csv'
.\.venv\Scripts\python.exe -X utf8 -m src.memory_patterns '.\data\processed\server_usage_clean.csv'
```

- `outputs/figures/cpu_median_iqr_scatter.png` 以每台機器的 CPU 四分位距（百分點）為橫軸、CPU 中位數（%）為縱軸，標示三個分類及六台代表機器。
- `outputs/tables/cpu_machine_patterns.csv` 記錄每台機器的分類、平均使用率、四分位數、12 小時資料完整性和代表機器的選取資訊。
- `outputs/figures/cpu_representative_12h.png` 用相同的 0 至 12 小時及 0% 至 100% 座標，繪出每組兩台代表機器的 CPU 使用率。
- `outputs/figures/memory_median_iqr_scatter.png`、`outputs/tables/memory_machine_patterns.csv`、`outputs/figures/memory_representative_12h.png` 是對應的記憶體分析結果。分類門檻與代表機器由記憶體數據獨立決定。

兩種資源都先將 IQR 達該資源全體機器第 75 百分位的機器分為高度波動。其餘機器依該資源的使用率中位數是否達全體單機中位數的中位數，分為長期繁忙與多數閒置。門檻描述觀測期間機器間的相對使用水準。每組依中位數分成較低和較高兩半，從各半選一台有完整 144 筆觀測、最接近該半組中心的機器。

### 比較同一台機器的 CPU 與記憶體

完成上面兩項分類後，在專案根目錄執行以下指令。

```powershell
.\.venv\Scripts\python.exe -X utf8 -m src.joint_machine_patterns '.\outputs\tables\cpu_machine_patterns.csv' '.\outputs\tables\memory_machine_patterns.csv'
```

以 `machine_id` 合併兩份表，只比較同時有 CPU 和記憶體中位數的機器。各資源以這些機器的使用率中位數再取一次中位數當作分界。達分界歸為相對較高，低於分界歸為相對較低，每台機器計入一種組合。

- `outputs/tables/cpu_memory_machine_patterns.csv` 記錄每台機器的兩種中位數、各自的有效觀測筆數與所屬組合。
- `outputs/tables/cpu_memory_machine_groups.csv` 記錄四組的台數、占比、兩種分界，以及可配對和只出現在單一來源表的機器數。
- `outputs/figures/cpu_memory_machine_quadrants.png` 的每個點是一台機器，橫軸和縱軸分別為該台的 CPU 和記憶體使用率中位數（%）。

## Phase 7 結果整理

在瀏覽器開啟 `docs/index.html`，可按章節查看 RQ1–RQ4、圖表、統計表、討論與限制。供網頁顯示的圖表與統計表已同步複製於 `docs/figures/` 與 `docs/tables/`，以便本機開啟與 GitHub Pages（設定從 `main` 分支的 `/docs` 資料夾部署）皆可正常載入。 [瀏覽器版結果報告](docs/index.html)

## Phase 8 網頁報告

在編輯器開啟 `docs/index.html`（中文版）或 `docs/en.html`（英文版）即可修改正文，兩頁右上角與側邊欄皆提供中英文互相切換按鈕。章節用 `<section>` 標記，標題在 `<h1>` 至 `<h3>`，段落在 `<p>`，圖說在 `<figcaption>`。存檔後重新整理瀏覽器即可查看。配色和排版共用 `docs/report.css`。若重新執行分析腳本更新 `outputs/`，發布前請同步複製更新後的圖檔與 CSV 到 `docs/figures/` 及 `docs/tables/`。
