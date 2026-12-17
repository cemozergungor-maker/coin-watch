# Independent backtest and academic evidence on popular TradingView indicators (after costs, out of sample)

Researcher notes, 17 Dec 2026. Evidence tiers used below:
- **[A] rigorous**: peer-reviewed or serious working paper, multi-asset or multi-rule, data-snooping control and/or explicit out-of-sample (OOS) split, costs modelled.
- **[B] semi-rigorous**: academic but in-sample only, no costs, single asset, or student thesis.
- **[C] practitioner/blog/vendor**: Quantified Strategies, Liberated Stock Trader (LST), TradingView script pages, Medium/HackerNoon, YouTube. Methodology often opaque; usually win rate instead of net expectancy; no data-snooping control.

Full texts of several papers were paywalled or returned 403; where a number comes only from an abstract or secondary summary it is marked **[unverified]**.

## 1. ATR-trailing-stop family (Supertrend, UT Bot, Chandelier Exit, SSL Channel, Half Trend): any independent multi-asset, multi-year backtests after fees?

### Takeaway
No peer-reviewed or data-snooping-controlled study of Supertrend, UT Bot, Chandelier Exit, SSL Channel or Half Trend was found. All available evidence is tier [C], mostly single-instrument or stock-only, and it is mediocre: win rates around 40–43%, small expectancy, and costs consuming most profit on intraday timeframes.

### Cited Findings
- LST "4,052 test trades" Supertrend study [C]: average win rate 42% (58% of trades losing); day-trading test over 7.7 years, 2,597 trades, 42% win rate; swing test on Dow 30 stocks over 10 years, 1,455 trades, 43% win rate, average win 7.8%; author concludes Supertrend is "not profitable for swing traders" on daily charts, expectancy 0.21. Costs treatment not stated. — [Liberated Stock Trader](https://www.liberatedstocktrader.com/supertrend-indicator/) (page returned 403 to fetch; figures from search snippets) [unverified]
- Share.Market "200,000 trades" Supertrend post [C]: win rate stayed between 40% and 43% across parameter settings; argues profitability depends on payoff ratio, not win rate. — [Share.Market](https://www.share.market/buzz/insights/i-backtested-200000-trades-using-the-supertrend-indicator-here-is-what-actually-works)
- HackerNoon port of a popular TradingView Supertrend strategy to Python [C]: on gold M15, costs consumed about 96% of profit; gold H4 (few trades) barely affected; NZDUSD lost money after costs. — [HackerNoon](https://hackernoon.com/the-truth-about-tradingviews-supertrend-strategy-after-67-years-of-backtesting)
- Quantified Strategies Supertrend on S&P 500 weekly since 1960 [C]: reported risk-adjusted return 9.8% because invested only ~63% of the time; standard (10, 3) settings; paywalled, costs not visible. — [Quantified Strategies](https://quantifiedstrategies.substack.com/p/the-supertrend-indicator-backtested) [unverified]
- TradingView "SuperTrend Optimizer" script author warns over-optimised strategies almost always look better in backtest than live and recommends testing on uncorrelated assets. — [TradingView](https://www.tradingview.com/script/aH7Vwm5C-SuperTrend-Optimizer/)

### Inferences
- Supertrend/UT Bot/Chandelier/SSL/Half Trend are all variants of "price vs. ATR- or MA-offset trailing line" = a trend-following filter. Their expected behaviour should therefore follow the general trend-following literature (Section 4): small positive edge on slow (daily+) horizons in trending, diversified universes; negative after costs on intraday horizons. No evidence suggests any of these specific formulas beats a plain moving average or Donchian channel.
- Coin-watch's own test (15-indicator vote incl. Supertrend, 15m, 10 coins, 2024–26 test: −499R, see CLAUDE.md / docs/MULTI15_TESTI.md) is consistent with the [C] evidence that short-timeframe use is cost-dominated.

### Gaps
- No independent tests at all found for UT Bot, Chandelier Exit, SSL Channel, Half Trend.
- No multi-coin crypto Supertrend backtest with fees from a credible source.

## 2. Oscillators and classic indicators (Squeeze Momentum/TTM, QQE, WaveTrend, MACD, RSI, Stochastic, Bollinger) and the classic academic tests (BLL 1992, STW 1999, Park-Irwin 2007, Bajgrowicz-Scaillet 2012, Hsu-Taylor-Wang 2016)

### Takeaway
The large academic literature on stocks says simple technical rules looked profitable historically (pre-1990 stocks, FX until ~2000s), but once data snooping, ex-ante rule selection and even low transaction costs are accounted for, stock-market profitability disappears. Practitioner tests of MACD, RSI and Bollinger are weak. No credible tests exist for QQE, WaveTrend or Squeeze Momentum as trading systems.

### Cited Findings
**Academic [A]:**
- Sullivan, Timmermann & White (1999, J. Finance 54(5)): expanded Brock-Lakonishok-LeBaron's 26 rules into a large universe, 100 years of daily DJIA, White's Reality Check bootstrap; replicated on the subsequent 1987–1996 data as OOS. — [RePEc](https://econpapers.repec.org/RePEc:bla:jfinan:v:54:y:1999:i:5:p:1647-1691); [PDF](https://bashtage.github.io/kevinsheppard.com/files/teaching/mfe/advanced-econometrics/Sullivan_Timmermann_White.pdf). The commonly cited result (best rule significant in-sample 1897–1986 but no longer significant in 1987–1996 OOS) was not confirmed from fetched text in this session [unverified].
- Park & Irwin (2007, J. Economic Surveys 21(4)): of 95 "modern" studies, 56 positive, 20 negative, 19 mixed; early studies found profits in FX and futures but not stocks; most studies suffer from data snooping, ex-post rule selection and poor risk/cost estimation. — [RePEc/IDEAS](https://ideas.repec.org/a/bla/jecsur/v21y2007i4p786-826.html)
- Bajgrowicz & Scaillet (2012, JFE 106(3)): DJIA daily from 1897, False Discovery Rate control; persistence tests show an investor could never have selected the future best rules ex ante; "even in-sample, the performance is completely offset by the introduction of low transaction costs." — [IDEAS](https://ideas.repec.org:443/a/eee/jfinec/v106y2012i3p473-491.html)
- Hsu, Taylor & Wang (2016, J. International Economics 102): 30 developed/emerging currencies, 45 years daily, >21,000 rules, stepwise SPA test; report substantial predictability and excess profitability in FX. — [RePEc](https://econpapers.repec.org/RePEc:eee:inecon:v:102:y:2016:i:c:p:188-208). Related FX work (Nankervis 2015, cited in an Essex paper) finds virtually no traditional rule significant in the 2006–2015 sub-sample. — [Essex repository](https://repository.essex.ac.uk/18805/1/1-s2.0-S1057521916301958-main.pdf)
- A 2023 study of developed and emerging stock markets (Financial Markets and Portfolio Management, s11408-023-00433-2) reports results "very sensitive to the introduction of moderate transaction costs," in line with Bajgrowicz-Scaillet. — [Springer](https://link.springer.com/10.1007/s11408-023-00433-2) (snippet only) [unverified]

**Practitioner [C]:**
- LST MACD: 606,422-trade study concluded "I would not recommend using MACD"; 20-year test on Dow 30 reported 26% win rate, underperforming buy-and-hold 76% of the time. — [LST MACD](https://www.liberatedstocktrader.com/macd-indicator/) [unverified, snippet]
- LST RSI: best configuration RSI-14 on hourly chart, 53% "success rate"; standard RSI-14 daily only 20% win rate vs buy-and-hold. — [LST RSI](https://www.liberatedstocktrader.com/rsi-indicator/) [unverified, snippet]
- LST Bollinger: best SMA20/2σ on 60-min chart, 47% win rate vs buy-and-hold; 53% of Dow 30 stocks lost with the strategy. — [LST Bollinger](https://www.liberatedstocktrader.com/bollinger-bands/) [unverified, snippet]
- TTM/Squeeze: Tapeboard replication of an "87,000-squeeze test": 55,198 squeeze fires in 609 names over 20 years; histogram sign on last red dot called fire-day direction 70.0% of the time, but the edge exists "around the fire day... and only there" — a direction test, not a P&L backtest. — [Tapeboard](https://tapeboard.com/blog/2026-10-10-squeeze-histogram-study). No Quantified Strategies TTM test found; their Bollinger squeeze post is paywalled. — [QS BB squeeze](https://quantifiedstrategies.substack.com/p/bollinger-band-squeeze-strategy-backtest-56d)
- Crypto, Gerritsen et al. (2020) (see Section 3): counter-trend indicators RSI and Bollinger generally underperformed buy-and-hold on Bitcoin (per secondary summary). — [Utrecht portal](https://research-portal.uu.nl/en/publications/the-profitability-of-technical-trading-rules-in-the-bitcoin-marke/) [unverified]

### Inferences
- LST "win rate vs buy-and-hold" metrics are not comparable to net expectancy and do not include data-snooping controls; treat as anecdotal. They still point the same way as the academic work: classic oscillators (RSI, Stoch, MACD, BB) do not show robust stand-alone edge.
- QQE and WaveTrend are smoothed RSI/oscillator derivatives; absent any test, the prior should be the RSI/stochastic evidence (no robust edge).
- Coin-watch's own RSI tests (docs/RSI_TESTI.md, RSI_STOPLU_TESTI.md: 0 passing out of 72 variants) agree.

### Gaps
- No credible test of QQE, WaveTrend, Squeeze Momentum (LazyBear) as complete trading systems with costs.
- Could not open full texts of STW 1999 OOS numbers or Hsu-Taylor-Wang sub-period decline results.
- BLL (1992) original numbers not retrieved this session (only referenced via STW).

## 3. Crypto-specific academic evidence (Hudson-Urquhart, Corbet et al., Grobys et al., Detzel et al., Gerritsen et al., Zarattini-Pagani-Barbon, Ichimoku, others)

### Takeaway
Early crypto papers (sample mostly 2013–2019, many without costs or OOS) found technical rules profitable, especially moving-average and range-breakout rules. The most rigorous later study (Wei et al. 2024, 12 coins, 7,846 rules, Binance costs, Lucky Factors + SPA, three OOS splits) finds that almost nothing survives: only a short-term log price/moving-average ratio. Slow, diversified Donchian/trend ensembles (Zarattini et al. 2025) are the strongest positive net-of-fee result, but it is a working paper.

### Cited Findings
- **Hudson & Urquhart (2021, Annals of Operations Research)** [A-/B]: ~15,000 rules from five classes (incl. MA, filter, support-resistance, channel breakout, OBV) on two Bitcoin markets plus three other coins; "significant predictability and profitability for each class of technical trading rule in each cryptocurrency," higher risk-adjusted returns than buy-and-hold. — [Springer](https://link.springer.com/article/10.1007/s10479-019-03357-1); [Hull repository](https://hull-repository.worktribe.com/output/2328042). Cost treatment and OOS design not verified (full text 403) [unverified].
- **Corbet, Eraslan, Lucey & Sensoy (2019, Finance Research Letters 31:32–37)** [B]: MA-oscillator and trading-range-breakout rules on high-frequency Bitcoin data; "significant support for the moving average strategies." — [RePEc](https://econpapers.repec.org/RePEc:eee:finlet:v:31:y:2019:i:c:p:32-37); [DORAS](https://doras.dcu.ie/25053) [costs/OOS unverified]
- **Grobys, Ahmed & Sapkota (2020, Finance Research Letters)** [B]: SMA rules (n = 20, 50, 100, 150, 200) on the 11 most-traded coins, 2016–2018; the 20-day MA rule works; excluding Bitcoin, excess return 8.76% p.a.; only short MA horizons informative. Very short 3-year sample. — [Osuva PDF](https://osuva.uwasa.fi/bitstream/10024/11192/2/Osuva_%20Grobys_Ahmed_Sapkota_2020.pdf) [cost treatment unverified]
- **Gerritsen, Bouri, Ramezanifar & Roubaud (2020, FRL 34)** [B]: seven trend indicators on daily BTC, July 2010–Jan 2019; trading range breakout has significant forecasting power; most other rules did not consistently beat buy-and-hold; transaction costs not accounted for (per secondary summary). — [IDEAS](https://ideas.repec.org/a/eee/finlet/v34y2020ics1544612319303770.html) [partly unverified]
- **Detzel, Liu, Strauss, Zhou & Zhu (2021, Financial Management 50(1):107–137)** [A-]: ratios of price to moving averages (5–100 days) forecast daily Bitcoin returns in and out of sample; theoretical model where TA arises from rational learning about hard-to-value fundamentals. — [IDEAS](https://ideas.repec.org/a/bla/finmgt/v50y2021i1p107-137.html)
- **Wei, Kyriakou, Sermpinis & Stasinakis (2024, Int. J. Finance & Economics 29:4073–4104, open access)** [A]: 12 coins (BTC, ETH, XRP, DASH, ADA, AVAX, BNB, DOGE, DOT, LTC, LUNA, SOL), 7,846–7,851 technical rules + 5 log-MA ratios + 59 fundamental factors; Lucky Factors and Hansen SPA; computations "performed with transaction costs" (average Binance fees); in-sample from 8 Aug 2015, OOS splits 50/75/90% with OOS periods 9 May 2018 / 25 Aug 2020 / 29 Aug 2021 → 5 Mar 2022. Result: "only the short-term log moving average-based ratio and Hashrate Index demonstrate genuine in-sample and out-of-sample profitability. Our findings question the value of both technical and fundamental analysis on cryptocurrencies." — [Glasgow eprints PDF](https://eprints.gla.ac.uk/302711/1/302711.pdf) (read directly)
- A Springer study of technical rules (cited in search) reports "no predictability for Bitcoin in the out-of-sample period, although predictability remains in other cryptocurrency markets." — [Springer s10479-019-03357-1 related snippet](https://link.springer.com/10.1007/s10479-019-03357-1) [unverified, source attribution unclear]
- **Zarattini, Pagani & Barbon (2025), "Catching Crypto Trends", Swiss Finance Institute RP 25-80** [A-, working paper]: ensemble of Donchian channels with several lookbacks, volatility-based sizing, long-only, rotating top-20 most-liquid coins, survivorship-bias-free data since 2015; "net of fees" Sharpe above 1.5 and annualised alpha 10.8% vs Bitcoin; examines costs and proposes a cost-reducing portfolio technique. — [IDEAS abstract](https://ideas.repec.org/p/chf/rpseri/rp2580.html); [authors' page](https://abarbon.com/papers/catching-crypto-trends). Secondary sources report 9 lookbacks 5–360 days, "Combo" Sharpe 1.58, CAGR 30%, Sortino 2.03, tested at 0.10/0.25/0.50% costs — [Quantified Strategies summary](https://www.quantifiedstrategies.com/?p=1192563) [unverified]. Abstract does not state an OOS split.
- **Ichimoku in crypto** [B/C only]: HKUST student project on BTC/ETH assumed zero commissions and concluded effectiveness "remains questionable" — [HKUST PDF](https://cse.hkust.edu.hk/~rossiter/independent_studies_projects/ichimoku_cloud_strategy/ichimoku_cloud_strategy.pdf); Mahidol master's thesis: Ichimoku on BTC hourly data gave negative returns (smaller loss than buy-and-hold over its period) — [Mahidol PDF](https://archive.cm.mahidol.ac.th/bitstream/123456789/4703/1/TP%20FM.021%202565.pdf) [abstract only].

### Inferences
- Positive crypto TA results cluster in 2013–2019 samples, in-sample, often without costs; when the sample extends to 2020–22 with costs and multiple-testing control (Wei et al.), the effect largely disappears except for short-MA price ratios — essentially trend-following.
- The only crypto results with both "net of fees" and multi-coin scope point to slow, diversified, long-only trend ensembles (Donchian/MA), not oscillators.

### Gaps
- Hudson-Urquhart break-even cost numbers and OOS sub-period results not retrieved.
- No peer-reviewed Ichimoku crypto study found.
- Zarattini et al.: no confirmed OOS split or post-2023 sub-period numbers.

## 4. Donchian/Turtle and moving-average trend following (TSMOM; crypto TSMOM)

### Takeaway
This is the family with the strongest and most durable evidence: time-series momentum across 58 futures (Moskowitz-Ooi-Pedersen 2012), confirmed on 1990–2023 futures with gross Sharpe ~1.2 for a diversified EMA trend portfolio, and in crypto time-series momentum survives costs better than cross-sectional momentum. Single-asset trend Sharpe is low (~0.2 average per futures market); the edge comes from diversification and slow horizons.

### Cited Findings
- Moskowitz, Ooi & Pedersen (2012, JFE 104(2):228–250) [A]: TSMOM in 58 equity-index, currency, commodity and bond futures; 12-month strategy profits positive for every contract; persists 1–12 months then partly reverses; diversified portfolio earns abnormal returns with little exposure to standard factors and does best in extreme markets. — [RePEc](https://econpapers.repec.org/RePEc:eee:jfinec:v:104:y:2012:i:2:p:228-250); [AQR data, factors from 1985](https://www.aqr.com/insights/datasets/time-series-momentum-original-paper-data)
- Valeyre (arXiv 2504.10914, 2025) [A-, preprint]: ~70 futures, 1990–Dec 2023; EMA trend aggregated with Agnostic Risk Parity: **gross** Sharpe 1.24–1.25 (EMA ~100–120 days), best MACD variant ~1.23 (no gain over a single EMA); single-asset average Sharpe ~0.2; a mixture of Bollinger Bands approximates a single EMA, so complex indicator baskets add nothing. Net-of-cost results not reported. Cites Lempérière et al. (2014): Sharpe 0.85 post-2000. — [arXiv](https://arxiv.org/html/2504.10914v4)
- Han, Kang & Ryu, "Time-Series and Cross-Sectional Momentum in the Cryptocurrency Market" [A-]: after transaction costs and daily fluctuations many momentum portfolios get liquidated; "evidence of time-series momentum is strong, whereas evidence of cross-sectional momentum is weak." — [AUT/ACFR PDF](https://acfr.aut.ac.nz/__data/assets/pdf_file/0009/918729/Time_Series_and_Cross_Sectional_Momentum_in_the_Cryptocurrency_Market_with_IA.pdf) (403 on fetch; snippet only) [unverified]
- arXiv 2602.11708 (2026 preprint) [B]: crypto systematic trend-following with OOS Jan 2022–Dec 2024, 4 bp taker fee + slippage + funding, benchmarked against TSMOM-1M. — [arXiv](https://arxiv.org/pdf/2602.11708) (results not extracted)
- CTREND crypto trend factor (JFQA 2024): reported to survive transaction costs and subsume the momentum effect. — [Cambridge](https://www.cambridge.org/core/services/aop-cambridge-core/content/view/S0022109024000747). Note: the earlier coin-watch literature review records an independent code audit where CTREND Sharpe fell from 2.08 to 0.01 (see onceki_literatur/rapor.md) — conflicting.
- Zarattini et al. Donchian ensemble — see Section 3.

### Inferences
- Plain Donchian/EMA trend filters capture the same factor that Supertrend/UT Bot/SSL/Half Trend try to capture; the literature favours (a) slow lookbacks (weeks–months), (b) many assets, (c) volatility sizing, (d) ensembles of lookbacks — not a specific indicator formula.
- Coin-watch's own Donchian 20/10 long-only test (2024–26 test Sharpe 0.72, t≈1.2; docs/PRO_STRATEJI_TESTI.md) is directionally consistent but statistically weak.

### Gaps
- Net-of-cost post-2022 crypto TSMOM numbers from a peer-reviewed source not obtained.
- Turtle-rule specific (20/55-day breakout) recent independent test not found.

## 5. "Machine-learning" and SMC indicators on TradingView (Lorentzian Classification, Nadaraya-Watson Envelope, SMC/order blocks)

### Takeaway
No credible independent or academic test was found for Lorentzian Classification, Nadaraya-Watson envelopes or SMC/order-block indicators. Several have documented repainting problems that inflate visual and Strategy-Tester results.

### Cited Findings
- A Lorentzian KNN strategy author states an earlier version "contained a repainting issue that inflated backtest results," fixed by computing only on confirmed bars. — [TradingView script](https://cn.tradingview.com/script/6zaUr2Cy-Machine-Learning-Lorentzian-KNN-Classifier-Update)
- Original "Lorentzian Classification [Beta]" page (jdehorty) is a script description, no OOS test. — [TradingView](https://in.tradingview.com/script/pgTMZg6w-Lorentzian-Classification-Beta)
- Nadaraya-Watson Envelope: the popular version uses a two-sided (centred) kernel estimate that changes as new bars arrive (repaints); the non-repainting endpoint version behaves like a regular causal moving average. — [TradingView NW non-repainting](https://in.tradingview.com/script/WeLssFxl-Nadaraya-Watson-Envelope-Non-Repainting); [QuantAlgo NW](https://www.tradingview.com/scripts/nadaraya-watson/)
- SMC: no academic test found in this search. Coin-watch's own SMC test of Alfa Trade Club rules (OB, OB+FVG, breaker, mitigation, QML, FVG; 48 variants, 10 coins, 2024–26 test): 0/48 passed the pre-registered bar; all 1h variants negative (docs/SMC_TESTI.md, repo-internal).

### Inferences
- A repainting indicator's historical chart is not what a trader would have seen live; any "looks perfect on the chart" impression for NW envelope is an artefact. The non-repainting NW is just a smoothed MA, so its expected edge is that of an MA trend filter.
- Lorentzian Classification is a kNN on standard oscillator features (RSI, WaveTrend, CCI, ADX); academic ML-on-TA crypto results (earlier review) show accuracy ~53–65% and negative intraday net returns, so no reason to expect more.

### Gaps
- No peer-reviewed or independent multi-asset test of Lorentzian, NW envelope, or SMC/order-block indicators exists in sources found.

## 6. Do results hold after realistic costs and on recent (post-2020) data? Which survive?

### Takeaway
After costs, OOS and multiple-testing control, the surviving family is slow, diversified trend following (MA/price-to-MA ratio, Donchian ensembles, TSMOM). Oscillators, ATR-trailing indicators on intraday timeframes, SMC and "ML" indicators have no credible net-of-cost evidence; where tested, costs eliminate them.

### Cited Findings
- Stocks: even in-sample, low transaction costs completely offset technical rule performance; best rules not identifiable ex ante. — [Bajgrowicz & Scaillet 2012](https://ideas.repec.org:443/a/eee/jfinec/v106y2012i3p473-491.html)
- FX: virtually no traditional rule significant in 2006–2015 sub-sample (Nankervis 2015 as cited). — [Essex repository](https://repository.essex.ac.uk/18805/1/1-s2.0-S1057521916301958-main.pdf)
- Crypto, with Binance costs + Lucky Factors/SPA + OOS through Mar 2022: only short-term log-MA ratio survives out of ~7,850 rules. — [Wei et al. 2024](https://eprints.gla.ac.uk/302711/1/302711.pdf)
- Crypto, long-only Donchian ensemble on top-20 coins since 2015: Sharpe >1.5 net of fees, alpha 10.8%/yr vs BTC (working paper, OOS design not stated). — [Zarattini, Pagani, Barbon](https://ideas.repec.org/p/chf/rpseri/rp2580.html)
- Crypto TSMOM strong vs weak cross-sectional momentum after costs (liquidations noted). — [Han, Kang & Ryu](https://acfr.aut.ac.nz/__data/assets/pdf_file/0009/918729/Time_Series_and_Cross_Sectional_Momentum_in_the_Cryptocurrency_Market_with_IA.pdf) [unverified]
- Intraday Supertrend on gold M15: costs ≈96% of profit. — [HackerNoon](https://hackernoon.com/the-truth-about-tradingviews-supertrend-strategy-after-67-years-of-backtesting)

### Inferences
Summary table (evidence strength for net, OOS profitability):

| Family | Best evidence tier | Net-of-cost OOS verdict |
|---|---|---|
| Slow MA / price-to-MA / TSMOM | [A] multi-market (MOP 2012; Detzel 2021; Wei 2024 short log-MA) | Survives, modest; diversification essential |
| Donchian / breakout ensembles | [A-] working paper (Zarattini 2025); [B] Gerritsen 2020 (no costs) | Positive net in crypto, not yet peer-reviewed |
| Supertrend, UT Bot, Chandelier, SSL, Half Trend | [C] only | No credible evidence; intraday cost-dominated |
| MACD | [B]/[C] | Weak; no robust net edge |
| RSI, Stochastic, Bollinger (mean reversion) | [B]/[C] | Underperform buy-and-hold in BTC; weak in stocks |
| TTM/Squeeze Momentum, QQE, WaveTrend | [C] (direction-accuracy only) | Untested as systems |
| Ichimoku | [B] theses | Negative/inconclusive |
| Lorentzian, NW envelope, SMC | none / repainting issues | No credible evidence |

- Practical implication for the user: the "most successful TradingView indicator" in an evidence sense is not a named script but a slow trend filter applied across a diversified basket with volatility sizing; the visual signals (entry/SL/TP boxes, lines) of popular scripts do not have independent support for profitability.

### Gaps
- Few studies extend past 2022 with costs; post-2023 crypto evidence (ETF era) is thin.
- Most famous practitioner sites (Quantified Strategies, LST) were paywalled or blocked to fetch, so their methodologies could not be audited directly.
