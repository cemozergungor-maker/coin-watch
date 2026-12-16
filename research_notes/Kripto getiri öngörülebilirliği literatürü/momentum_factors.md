# Crypto return predictability: time-series momentum / trend, cross-sectional momentum & reversal, factor models

Research date: 2026-12-16. Scope: academic + working-paper literature. Many full texts were paywalled (Elsevier, Springer, Cambridge, ACFR returned 403/redirects), so several findings below come from abstracts, RePEc records, institutional news items, or secondary summaries; this is flagged per item. Not investment advice.

## Q1. Liu & Tsyvinski (RFS 2021) and Liu, Tsyvinski & Wu (JF 2022): what was found, and has it held up out of sample (2022–2026)?

### Takeaway
LTW (JF 2022) report that a 3-factor model (crypto market CMKT, size CSMB, momentum CMOM) captures the cross-section of crypto returns, and Liu & Tsyvinski (RFS 2021) report strong time-series momentum plus attention-based predictability for BTC/ETH/XRP. The size factor appears to have weakened out of sample, and the momentum factor's post-sample record is fragile: it is dominated by crash risk (a ~-255% single-week event in Dec 2020) and insignificant in several samples. No clean peer-reviewed out-of-sample re-test of the full LTW model was found.

### Cited Findings
- LTW, "Common Risk Factors in Cryptocurrency", Journal of Finance 77(2), 1133–1177 (2022); NBER WP 25882 (2019). Finding: three factors (cryptocurrency market, size, momentum) capture cross-sectional expected cryptocurrency returns — [RePEc record](https://econpapers.repec.org/RePEc:bla:jfinan:v:77:y:2022:i:2:p:1133-1177); [NBER WP](https://www.nber.org/papers/w25882)
- Liu & Tsyvinski, "Risks and Returns of Cryptocurrency", Review of Financial Studies 34(6), 2689–2727 (2021); NBER WP 24877 (Aug 2018). Finds strong time-series momentum and that investor-attention proxies (Google searches, Twitter) forecast returns; crypto has little exposure to stock, macro, currency and commodity factors — [RePEc](https://econpapers.repec.org/RePEc:oup:rfinst:v:34:y:2021:i:6:p:2689-2727.); [NBER](https://nber.org/papers/w24877)
- In the working-paper version, a 1-SD increase in current-week BTC Google searches was associated with a 1.84% higher return the following week; momentum is less significant for ETH than for BTC and XRP; mining costs, a price-to-"dividend" proxy and a realized-volatility ratio did not predict returns (figures from WP/VoxEU, published version may differ) — [VoxEU column](https://voxeu.org/article/risks-and-returns-cryptocurrencies); [NBER WP PDF](https://www.nber.org/system/files/working_papers/w24877/w24877.pdf)
- Independent (non-peer-reviewed) replication of LTW factor construction: CMKT replicated at 99.7% correlation with the published series; deviations attributed to CoinMarketCap data vintages. This is a construction check, not an OOS test — [Replication page (Stöckl)](https://sstoeckl.github.io/crypto_data/replication.html)
- Grobys, Kolari, Sandretto et al., "Cryptocurrency momentum has (not) its moments", Financial Markets and Portfolio Management (2025), DOI 10.1007/s11408-025-00474-9: full-sample momentum payoff 0.90%/week, insignificant; in the ex-post sample after July 2020 the average momentum return is negative and insignificant; a single crash in Dec 2020 (the ex-post period used by LTW) of about -255%; excluding it the weekly mean rises to 1.51% (significant at 1%). Shows extreme crash risk / fat left tail of crypto momentum (from search snippets; full text not read) — [Springer](https://link.springer.com/article/10.1007/s11408-025-00474-9)
- "Taming crypto anomalies: A Lasso-type factor model" (Research in International Business and Finance, 2026; peer-reviewed): re-examines 49 crypto anomalies following Liu et al.; reports noticeable changes in out-of-sample anomaly behavior and that the market-value (size) effect diminished in significance in the OOS phase; claims its Lasso model beats LTW's 3-factor model OOS (abstract only) — [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0275531926000255)
- Fieberg et al. (JFQA 2025) report that a 3-factor model CMKT + CSMB + CTREND (trend replacing momentum) significantly outperforms the LTW model in asset-pricing tests (see Q2 for the replication that disputes this) — [Cambridge/JFQA](https://www.cambridge.org/core/journals/journal-of-financial-and-quantitative-analysis/article/trend-factor-for-the-cross-section-of-cryptocurrency-returns/4C1509ACBA33D5DCAF0AC24379148178)
- Bianchi & Babiak-style latent-factor alternative: an IPCA 4-factor model reports OOS total R² of 11.5% for individual daily crypto returns, benchmarked against an observable-factor model including Liu-style factors (SNB seminar paper, working paper) — [SNB seminar PDF](https://snb.ch/dam/jcr:cd47611a-4261-4e74-bd69-061ab54433ce/sem_2023_05_26_bianchi.n.pdf)
- Borri, Liu, Tsyvinski & Wu, "Cryptocurrency as an Investable Asset Class: Coming of Age" (arXiv 2510.14435, 2025/26 review, working paper) — organizes the literature as "seven stylised facts"; full text could not be parsed in this session — [arXiv](https://arxiv.org/pdf/2510.14435v3)

### Inferences
- The LTW momentum factor is short-horizon (weekly) and in later samples looks like a crash-prone strategy whose mean is not reliably positive; size (small coins outperform) seems to be the least robust OOS and is also the hardest to trade (illiquid microcaps).
- The market factor (CMKT) is the robust part: most cross-sectional variance is common beta to the crypto market. For a 10-coin large-cap universe, LTW size/momentum premia should be expected to be small.

### Gaps
- Exact LTW sample details (commonly cited as ~1,700+ coins, 2014–2018, weekly, market cap > $1M; 25 characteristics of which ~10 form significant long-short strategies) could not be verified from full text in this session (PDFs unreadable / 403).
- No peer-reviewed paper found that re-estimates the exact LTW 3-factor model on 2021–2026 data and reports factor means/t-stats. The Lasso paper's precise OOS numbers were not accessible.

## Q2. Time-series momentum / trend following in crypto: is there net-of-cost evidence?

### Takeaway
Time-series momentum (own past return / moving-average / breakout) is the best-supported predictability result in crypto, and the most realistic study (Han, Kang & Ryu) still finds TSMOM "strong" after costs and liquidation risk, while cross-sectional momentum is "weak". However, many reported trend results are fragile to implementation: the JFQA CTREND factor collapsed to Sharpe ~0 after a code audit, and practitioner trend papers (Zarattini et al.) are not peer-reviewed.

### Cited Findings
- Han, Kang & Ryu (Sungkyunkwan Univ.), "Time-Series and Cross-Sectional Momentum in the Cryptocurrency Market: A Comprehensive Analysis under Realistic Assumptions" (working paper, ACFR conference): prior crypto-momentum studies ignore real-world frictions; after transaction costs and daily price swings, many momentum portfolios are liquidated and many returns that looked significant become insignificant; nonetheless evidence of time-series momentum is strong, cross-sectional momentum weak — [ACFR PDF](https://acfr.aut.ac.nz/__data/assets/pdf_file/0009/918729/Time_Series_and_Cross_Sectional_Momentum_in_the_Cryptocurrency_Market_with_IA.pdf) (abstract/snippets only; full PDF 403)
- Grobys & Sapkota, "Cryptocurrencies and momentum", Economics Letters 180 (2019), 143 coins, 2014–2018: no significant cross-sectional momentum payoffs and no strong evidence for Moskowitz–Ooi–Pedersen time-series momentum — [RePEc](https://econpapers.repec.org/RePEc:eee:ecolet:v:180:y:2019:i:c:p:6-10); [Univ. of Vaasa repository](https://osuva.uwasa.fi/handle/11111/2278)
- Detzel, Liu, Strauss, Zhou & Zhu, "Learning and Predictability via Technical Analysis: Evidence from Bitcoin and Stocks with Hard-to-Value Fundamentals", Financial Management 50(1), 107–137 (2021): 5- to 100-day moving-average rules predict Bitcoin returns in- and out-of-sample; motivated by learning about hard-to-value fundamentals (full text not read; OOS claim per citing papers) — [RePEc](https://ideas.repec.org/a/bla/finmgt/v50y2021i1p107-137.html); [WashU profile](https://profiles.wustl.edu/en/publications/learning-and-predictability-via-technical-analysis-evidence-from-/)
- Fieberg, Liedtke, Poddig, Walker & Zaremba, "A Trend Factor for the Cross Section of Cryptocurrency Returns", JFQA (online 15 July 2025): >3,000 coins; machine-learning aggregation of price/volume technical indicators across horizons (CTREND); claims not subsumed by known factors, robust across subperiods/market states, survives transaction costs, persists in big and liquid coins — [Cambridge/JFQA](https://www.cambridge.org/core/journals/journal-of-financial-and-quantitative-analysis/article/trend-factor-for-the-cross-section-of-cryptocurrency-returns/4C1509ACBA33D5DCAF0AC24379148178); [JFQA PDF](https://jfqa.org/wp-content/uploads/2024/09/24955-trend-factor-cross-section-crypto-returns.pdf)
- Replication failure of CTREND: Wang & Pang, "The Cryptocurrency Trend Factor Revisited" (arXiv 2611.01951, Nov 2026, working paper) audited the code and found information-timing, indicator, forecast-coverage, portfolio-formation and return-accounting problems. After comprehensive correction: mean weekly gross return 4.07% → 0.05%; annualized Sharpe 2.08 → 0.01; weekly alpha vs market/size/momentum 2.77% → -1.38% (insignificant); largest-100-coin weekly return 2.93% → 1.00%; long-short net return at lowest assumed cost -0.87%/week; factor-replacement gain (max squared Sharpe) 0.058 → -0.0185 — [arXiv](https://arxiv.org/abs/2611.01951)
- Zarattini, Pagani & Barbon, "Catching Crypto Trends: A Tactical Approach for Bitcoin and Altcoins", Swiss Finance Institute Research Paper 25-80 (working paper, practitioner/Concretum): ensemble of Donchian-type trend models with lookbacks 5–360 days, equal-weighted "Combo". Reported (via secondary summaries): BTC long-only Combo at 10 bps costs CAGR ~30%, Sharpe ~1.56, max DD ~19%; 20-coin diversified program CAGR 18%, vol 9%, Sharpe 1.57, max DD 11%; BTC long-short gross Sharpe 1.31; per-coin Sharpe ranges from 1.68 (SOL) to 0.21 (BSV); at 50 bps costs the 5-day model's CAGR drops from 34% to 18% — [RePEc](https://ideas.repec.org/p/chf/rpseri/rp2580.html); [Concretum](https://concretumgroup.com/catching-crypto-trends-a-tactical-approach-for-bitcoin-and-altcoins/); [CXO summary](https://www.cxoadvisory.com/technical-trading/crypto-asset-trend-following-strategies/); [Quantified Strategies](https://www.quantifiedstrategies.com/?p=1192563)
- Liu & Tsyvinski (RFS 2021): strong time-series momentum in BTC/XRP, weaker for ETH (see Q1) — [VoxEU](https://voxeu.org/article/risks-and-returns-cryptocurrencies)
- Gbadebo (Business: Theory and Practice / Vilnius, 2026): time-series momentum outperforms cross-sectional momentum in crypto (cost modelling not verified) — [journals.vu.lt PDF](https://www.journals.vu.lt/BATP/lt/article/download/44540/42590/138419)
- Nguyen, "Systematic Trend-Following with Adaptive Portfolio Construction" (arXiv 2602.11708, 2026, preprint): 6-hour trend framework vs classical TSMOM, cost model 4 bps taker + size-dependent slippage; results not verified — [arXiv](https://arxiv.org/html/2602.11708v1)

### Inferences
- The consistent thread across sources: slow (daily-to-weekly, multi-week lookback) trend/breakout on single assets survives costs better than cross-sectional sorts and fast signals; costs scale with trading speed (Zarattini 5-day model loses about half its CAGR at 50 bps).
- Headline Sharpe ratios of 1.5–2 in crypto trend papers should be discounted heavily: the one peer-reviewed headline result that was independently re-coded (CTREND, Sharpe 2.08) went to ~0. This matches the repo's own finding that Donchian 20/10 long-only on 10 coins was the only candidate to pass the pre-set bar but with modest test Sharpe (~0.72) and t≈1.2.
- Much of trend's crypto performance is "long in bull, flat in bear" — i.e. drawdown control relative to buy-and-hold more than alpha.

### Gaps
- Han–Kang–Ryu sample, numeric Sharpe and cost assumptions could not be read (PDF 403).
- No peer-reviewed Hurst–Ooi–Pedersen-style multi-century/diversified CTA study that isolates crypto net-of-cost was found; Borgards (2021, "Dynamic time series momentum of cryptocurrencies", North American J. of Economics & Finance) was not retrievable in search, so its findings are not reported.
- Zarattini et al. figures are from secondary summaries; not checked against the paper's tables. Survivorship of the altcoin universe in that paper not verified.

## Q3. Cross-sectional momentum vs short-term reversal: horizon dependence, small/illiquid coins, shorting constraints

### Takeaway
Results are horizon- and size-dependent: momentum up to ~2–4 weeks, reversal beyond ~1 month (Dobrynskaya); the widely reported weekly reversal appears only in small/illiquid coins, while large liquid coins show weekly momentum (Fičura). Cross-sectional momentum overall is weak or insignificant in several samples, very crash-prone, and the short legs (losers, microcaps) are often not tradable.

### Cited Findings
- Dobrynskaya, "Cryptocurrency Momentum and Reversal", Journal of Alternative Investments (2023): ~2,000 largest coins, 2014–2020; positive momentum at horizons up to 2–4 weeks, significant reversal beyond 1 month; reversal driven mainly by past losers; switch occurs much faster than in equities — [EconBiz record](https://econbiz.de/Record/cryptocurrency-momentum-and-reversal-dobrynskaya-victoria/10014265388); [HSE publication](https://publications.hse.ru/en/articles/811744977)
- HSE summary of the same work: maximum momentum at 2-week formation/holding/rebalancing; reversal starting at 4–6 weeks; divergent earlier results attributed to small samples and differing periods/horizons — [HSE news](https://www.hse.ru/en/news/research/559533243.html)
- Fičura, "Impact of Size and Volume on Cryptocurrency Momentum and Reversal", FFA Working Papers 5:003 (2023, Prague Univ. of Economics; working paper): previously reported weekly reversal occurs only for small and illiquid coins; large and liquid coins exhibit weekly momentum; long-horizon reversal is insignificant for large/liquid coins — [FFA WP](https://wp.ffu.vse.cz/artkey/wps-202301-0003_impact-of-size-and-volume-on-cryptocurrency-momentum-and-reversal.php); [RePEc](https://ideas.repec.org/p/prg/jnlwps/v5y2023id5.003.html)
- Begušić & Kostanjčar, "Momentum and liquidity in cryptocurrencies" (arXiv 1904.00890, 2019, preprint): momentum is strong among the most liquid coins (linked to herding); long-only "liquid winners" and "illiquid losers" portfolios beat cap-weighted on risk-adjusted basis — [arXiv](https://arxiv.org/abs/1904.00890)
- "Up or down? Short-term reversal, momentum, and liquidity effects in cryptocurrency markets", International Review of Financial Analysis 78 (2021) — studies short-term reversal/momentum interaction with liquidity (abstract not read in this session) — [RePEc](https://ideas.repec.org/a/eee/finana/v78y2021ics1057521921002349.html)
- Grobys & Sapkota (Economics Letters 2019): no significant cross-sectional momentum, 143 coins, 2014–2018 — [RePEc](https://econpapers.repec.org/RePEc:eee:ecolet:v:180:y:2019:i:c:p:6-10)
- Tzouvanas, Kizys & Tsend-Ayush, "Momentum trading in cryptocurrencies: Short-term returns and diversification benefits", Economics Letters 191 (2020): tests 12 strategies with horizons up to 1 month, explicitly shorter than Grobys & Sapkota's >1-month designs (results not retrieved; full text 403) — [Southampton eprint](https://eprints.soton.ac.uk/434719/1/Momentum_trading_in_cryptocurrencies_Short_term_returns_and_diversification_benefits.pdf)
- Grobys, Kolari, Sandretto et al. (FMPM 2025): cross-sectional crypto momentum is insignificant overall (0.90%/week), negative after July 2020, and has a -255% week in Dec 2020; Shen et al. (2020) found insignificant negative returns for 2013–2019 — [Springer](https://link.springer.com/article/10.1007/s11408-025-00474-9)
- Han, Kang & Ryu: cross-sectional momentum evidence weak under realistic assumptions (costs, liquidation) — [ACFR PDF](https://acfr.aut.ac.nz/__data/assets/pdf_file/0009/918729/Time_Series_and_Cross_Sectional_Momentum_in_the_Cryptocurrency_Market_with_IA.pdf)

### Inferences
- In a top-10 liquid universe (like this repo's), the literature points toward weak short-horizon momentum rather than reversal; reversal profits documented in broad samples are concentrated in illiquid small caps and in the loser (short) leg, where borrowing/perp availability, spreads and delistings make them largely unimplementable.
- Horizon matters: 1–2 week momentum, >1 month reversal. Daily or intraday cross-sectional rules sit in a zone where costs dominate (consistent with the repo's own "günde %1" kesitsel momentum/ters dönüş tests, all ≈0 or negative OOS).

### Gaps
- Borgards and Tzouvanas results, and the IRFA 2021 reversal paper's numbers, could not be verified.
- Few papers explicitly model short-selling constraints (perp funding, borrow availability) in the cross-section; none found that quantifies it for 2023–2026.

## Q4. Evidence of decay after publication or in recent years (2023–2026)

### Takeaway
There is accumulating, though not yet systematic, evidence of decay: crypto momentum turned negative/insignificant after mid-2020, the size effect weakened OOS, and the flagship 2025 trend factor did not survive an independent code audit. No formal McLean–Pontiff-style post-publication decay study for crypto anomalies was found.

### Cited Findings
- Momentum post-July-2020: negative and insignificant average return; Dec 2020 crash ~-255% — [Grobys et al., FMPM 2025](https://link.springer.com/article/10.1007/s11408-025-00474-9)
- Size (market value) effect diminished in significance OOS across a 49-anomaly crypto set; anomaly behavior changes noticeably OOS — [RIBAF 2026, Lasso factor model](https://www.sciencedirect.com/science/article/abs/pii/S0275531926000255)
- CTREND (JFQA 2025): Sharpe 2.08 → 0.01 and net returns negative after code correction — [Wang & Pang, arXiv 2611.01951](https://arxiv.org/abs/2611.01951)
- HSE/Dobrynskaya: conflicting momentum/reversal results across studies are attributed to small samples and differing periods — [HSE news](https://www.hse.ru/en/news/research/559533243.html)
- Equity benchmark for context (secondary): Hou–Xue–Zhang find 64% of 447 anomalies insignificant at 5%; Jensen–Kelly–Pedersen report 82.4% replicate with CAPM alphas — [Swedroe/ETF.com and related summaries](https://www.etf.com/sections/index-investor-corner/swedroe-problems-factor-zoo?nopaging=1)

### Inferences
- Combined with crypto's structural changes (institutionalization, ETFs from 2024, perp market dominance), the prudent prior is that published crypto cross-sectional premia are materially smaller today than in 2014–2020 samples dominated by tiny illiquid coins.
- Time-series trend on liquid majors is the only family where peer-reviewed (Detzel et al.; Han–Kang–Ryu WP; Liu–Tsyvinski) and practitioner sources broadly agree, but even there independent net-of-cost replications on post-2022 data are scarce.

### Gaps
- No systematic study of post-publication decay specific to crypto factors (2022–2026) found.
- Borri–Liu–Tsyvinski–Wu (2025/26 review) may contain updated factor performance; the PDF could not be parsed in this session.
