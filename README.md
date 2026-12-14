# 美股市场观察 | US Equity Market Monitor

[打开 dashboard（GitHub Pages）](https://fengryang-commits.github.io/US-Equity-Market-Monitor/)

## 看什么

- **趋势**：SPY 嵌入图的 50 / 200 日均线可以切换。SPY 是 ETF，不是 SPX。官方 SPX 指数另有原图入口。
- **波动**：FRED 托管的 VIX 收盘图，从 1996 年对照；Cboe 提供盘中高点。图和数据归原提供方，不从网页抓行情。
- **参与面**：历史图从 SEC N-PORT 申报提取 RSP、IVV 月度基金总回报。各自复合三个月再相减。申报有滞后；这段申报历史不等于 30 年。可展开 RSP / SPY 近期行情对照。不是上涨家数，也不是官方标普指数总回报差。官方标普等权和市值加权数据使用原源链接；2003 年前等权指数为回算。
- **信用**：ICE 高收益债 OAS 仅外链；本地长历史是 Fed 研究人员的 EBP。自 1973 年的月度数据，每次刷新整段历史以接受修订。观察月不是发布日期，两种系列不能拼接。
- **盈利**：有同期历史共识和历史成分股、且有公开展示权限才可发布净上修广度。不以已实现 EPS、当期财报超预期或滚动指数共识变化代替。
- **背景**：美国财政部 10 年实际利率从 2003 年起，与 EBP 对照日期；Shiller CAPE 与 AAII 原表另有链接。

## 更新与验证

.github/workflows/pages.yml 每周一至周五 23:23 UTC、推送 main、或手动触发时构建和部署。不承诺供应商每天更新；第三方图表有自己的更新频率。官方 CSV 直接下载；无密钥，不抓站，不提交行情源原文件。构建依赖 Python 3.10+（仅标准库）和 curl。SEC 快照不会假装每日刷新，见下。

```sh
python build.py --public --out public
node smoke.cjs public/index.html
```

可用 `--fixture DIRECTORY` 离线验证，目录应有同一官方渠道的 `ebp.csv`、`real-2003-2024.csv` 和逐年 `real-YYYY.csv`（2025 至当前）。Fed CSV 缺失或验证失败时，工作流不会覆盖上一次发布。财政部数据不可用时页面注明，不用错误数据替补。

数据来源：Federal Reserve Board（Favara、Gilchrist、Lewis、Zakrajšek；staff research，不代表委员会意见）；美国财政部。VIX：Cboe © 2016，FRED 托管；实时 ETF 嵌入：TradingView。详情见看板各图。

## 重建 SEC 广度快照

`python data/sec_breadth.py --check` 核对已提交的逐披露记录与派生结果。
`python data/sec_breadth.py` 离线重建；`--append TICKER ACCESSION FILED_DATE` 用官方 XML 补入已核实的 RSP 或 IVV 原始申报，再提交对应快照。联网时按 SEC Fair Access 设置 `SEC_USER_AGENT`（自己的机构和联系人；不要提交到公开仓库）。美国 SEC 允许再利用 EDGAR 公共申报的内容；这里保存的是必要的申报字段和出处，未复制整份文书。原始申报的最后可用日和对应的收益月份都会标出来。

[SEC N-PORT 原始数据集](https://www.sec.gov/data-research/sec-markets-data/form-n-port-data-sets) · [SEC EDGAR 网站使用说明](https://www.sec.gov/about/webmaster-frequently-asked-questions)
