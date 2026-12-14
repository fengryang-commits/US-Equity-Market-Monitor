# 美股历史研究 | US Equity History Lab

[打开 GitHub Pages 看板](https://fengryang-commits.github.io/US-Equity-Market-Monitor/)

GitHub 版沿用原历史研究看板：日期联动、对数价格轴、均线与回撤、VIX、参与面、信用、估值及情绪。所有图在页面内直接绘制，不使用 TradingView 或其他网页行情嵌入。公开版不用受限的 SPX 日序列、Cboe OHLC 或 Moody’s / ICE 数据做再分发；这些来源保留链接，不与替代系列拼接。

- **趋势**：美国联邦 TSP C Fund 日净值（始于 2003-06），跟踪标普500，基金收益与 SPX 价格回报并不相同。均线只用该基金自身估值交易日。优先读取官方 CSV，必要时使用只含官方历史的镜像 CSV，并标注来源。长历史按钮切换到单独的 Shiller 月均价格研究序列，不插值、不接入基金日线。
- **VIX**：FRED VIXCLS 日收盘，NBER 衰退灰带使用 FRED USREC，按峰值次月至谷底月，而非实时衰退判定。两个系列均按 FRED 要求署名。
- **参与面**：SEC EDGAR 申报的 RSP / IVV 三个月复合基金总回报差。标注最晚申报日及两只基金收益；快照单独更新。不是官方等权指数总回报差，也不是上涨家数。
- **信用、估值和情绪**：Fed staff EBP、Chicago Fed NFCI、美国财政部实际利率、Robert Shiller 原始工作簿，以及纽约联储 SCE 股票预期表（按许可署名）。没有可以公开分发的 AAII 或盈利修正历史，明确留缺，不给代理指标换标签。
- **历史事件**：VIX 收盘、C Fund 距 200 日线和组合筛选；后续回报为 C Fund 净值变化，不能与早先私人版的 SPX 价格回报直接比较。

## 自动更新和测试

GitHub Actions 每周一至周五 23:23 UTC、推送 main 或手动触发时重建；只读取可下载文件，无网页抓价。关键数据缺失时保留上次成功发布，选填序列失败会提示。需要 Python 3.10+、curl 和 Node.js。

```sh
python -m pip install -r requirements.txt
python data/sec_breadth.py --check
python build.py --public --out public
node smoke.cjs public/index.html
```

SEC 快照的更新：`python data/sec_breadth.py --append TICKER ACCESSION FILED_DATE` 补入已核实的 RSP 或 IVV 申报；联网前设置 SEC Fair Access 要求的 `SEC_USER_AGENT`（单位和联系人，不提交到仓库）。`python data/sec_breadth.py` 从已保存的申报字段离线重建。

主要原始数据： [FRTIB Share Price Data](https://catalog.data.gov/dataset/share-price-data) · [FRED VIXCLS](https://fred.stlouisfed.org/series/VIXCLS) · [FRED USREC](https://fred.stlouisfed.org/series/USREC) · [SEC N-PORT](https://www.sec.gov/data-research/sec-markets-data/form-n-port-data-sets) · [Fed EBP](https://www.federalreserve.gov/econres/notes/feds-notes/updating-the-recession-risk-and-the-excess-bond-premium-20161006.html) · [Shiller](https://shillerdata.com/) · [NY Fed SCE](https://www.newyorkfed.org/microeconomics/sce)。
