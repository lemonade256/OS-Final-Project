# 阿里巴巴叢集追蹤資料中的 CPU 與記憶體使用率分析

本專題以 Alibaba Cluster Trace 2017 的伺服器使用紀錄，分析 CPU 與記憶體的使用率分布、兩種資源的相關程度，以及各台機器的使用型態。

## 資料來源與清理

分析使用 `server_usage.csv` 的時間戳記、機器 ID、CPU 使用率和記憶體使用率。清理後共保留 1,310 台機器的 187,963 筆紀錄。其中一筆缺少 CPU 使用率，同筆的記憶體使用率仍納入記憶體分析。 [官方資料與下載說明](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-v2017/README2017.md) · [清理摘要](../outputs/tables/cleaning_summary.csv)

## RQ1 與 RQ2　使用率分布

| 資源 | 有效觀測 | 平均使用率 | 中位數 | P95 |
| --- | ---: | ---: | ---: | ---: |
| CPU | 187,962 | 26.47% | 26.26% | 43.86% |
| 記憶體 | 187,963 | 48.95% | 51.24% | 67.44% |

兩張直方圖以 5 個百分點為一組。CPU 觀測最多的區間是 20% 至未滿 25%，記憶體則是 50% 至未滿 55%。 [CPU 統計表](../outputs/tables/cpu_utilization_stats.csv) · [記憶體統計表](../outputs/tables/memory_utilization_stats.csv)

![CPU 使用率直方圖，橫軸為使用率，縱軸為觀測筆數](../outputs/figures/cpu_utilization_histogram.png)

![記憶體使用率直方圖，橫軸為使用率，縱軸為觀測筆數](../outputs/figures/memory_utilization_histogram.png)

## RQ3　CPU 與記憶體使用率的相關性

將同一台機器在同一筆紀錄中的 CPU 與記憶體使用率配對，共得到 187,962 組。Pearson 相關係數為 0.778209，表示在整體觀測中，CPU 使用率較高的紀錄往往也有較高的記憶體使用率。此結果混合了不同機器與時段，無法從相關係數判定因果關係。 [相關係數表](../outputs/tables/cpu_memory_correlation.csv)

![以百分比呈現 CPU 和記憶體使用率的散佈圖](../outputs/figures/cpu_memory_scatter.png)

## RQ4　各台機器的使用型態

對每台機器計算使用率中位數和四分位距（IQR）。先將 IQR 達該資源逐台 IQR 第 75 百分位的機器歸為高度波動，再將其餘機器依中位數分為長期繁忙與多數閒置。門檻依 CPU 和記憶體各自計算，分類反映這批機器在觀測期間的相對表現。

| 資源 | 高度波動 | 長期繁忙 | 多數閒置 |
| --- | ---: | ---: | ---: |
| CPU | 328 | 503 | 479 |
| 記憶體 | 328 | 521 | 461 |

![各台機器的 CPU 使用率中位數與四分位距](../outputs/figures/cpu_median_iqr_scatter.png)

![各台機器的記憶體使用率中位數與四分位距](../outputs/figures/memory_median_iqr_scatter.png)

逐台圖表可以協助找出長期使用率較高或變動較大的機器，再調閱時序資料確認負載是否持續。每種資源從各組選兩台有完整 12 小時紀錄的代表機器。兩種資源的逐台綜合型態仍待分析。 [CPU 代表機器時序](../outputs/figures/cpu_representative_12h.png) · [記憶體代表機器時序](../outputs/figures/memory_representative_12h.png) · [CPU 分類表](../outputs/tables/cpu_machine_patterns.csv) · [記憶體分類表](../outputs/tables/memory_machine_patterns.csv)

## 重現分析

環境安裝、資料下載和各階段指令見專案說明。分析產生的圖表與統計表收錄於 `outputs/`。 [專案說明](../README.md) · [程式文件](../PROGRAM_DOCUMENTATION.md)
