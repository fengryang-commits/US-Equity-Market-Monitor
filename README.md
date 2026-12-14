# US Equity Market Monitor · 美股市场强弱

[Open the shareable dashboard](https://fengryang-commits.github.io/US-Equity-Market-Monitor/) · No file import or GitHub sign-in required.

## What's on the page
- Embedded TradingView market charts, subject to embed and exchange availability. SPY is a proxy for the S&P 500, RSP vs SPY is an equal-weight participation proxy, and HYG vs LQD is a credit ETF comparison, not a credit spread.
- Dated S&P 500, VIX, AAII, ICE/FRED high-yield spread and FactSet valuation/earnings reference readings. They are verified snapshots, not live values. Links to primary sources are on the page.
- Treasury 10-year real yield series, refreshed by GitHub Actions, weekday at 23:23 UTC. A failed build leaves the last successful Pages deployment in place.

## How to update
1. Edit the HTML under `id="public-market"` in [template.html](template.html) to update a verified reading **and its date**, leaving the source link in place. Do not edit the generated index for ongoing changes.
2. Commit to `main`. Use the [Pages workflow](.github/workflows/pages.yml) under Actions → Run workflow if a manual refresh is needed.
3. When the workflow succeeds, open the live page and check the affected chart and date.

The repository does not contain the separate private research snapshot or bulk restricted data. Embedded charts are provided by their vendor and do not share the Treasury chart's date cursor. Research only, not a trading recommendation.
