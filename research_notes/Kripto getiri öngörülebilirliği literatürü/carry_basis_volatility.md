# Crypto carry, funding rates, futures basis, liquidity and volatility/option risk premia: literature notes

Scope: academic and quasi-academic evidence on (1) cash-and-carry / perpetual funding returns, (2) a cross-sectional funding/carry factor, (3) BTC/ETH variance and volatility risk premia, and (4) illiquidity premia and transaction-cost estimates. Status labels: **[PR]** = peer-reviewed journal, **[WP]** = working paper / preprint, **[IND]** = industry or trade press. Research date: 16 Dec 2026. Several PDFs (BIS WP 1087 full text, Atanasova et al.) could not be retrieved, so some numbers come from abstracts only. Those cases are flagged.

## Q1. Perpetual futures funding and basis: how big is the cash-and-carry return net of costs, and how has it changed 2020–2026?

### Takeaway
Long spot plus short perpetual/futures earned very high in-sample Sharpe ratios in 2020–2022 (Christin et al.: 7–13 on Binance BTC; Schmeling-Schrimpf-Todorov: carry averaging more than 10% p.a. and peaking at 40–60% p.a.). The premium has compressed sharply since then: on Binance BTC the Sharpe ratio was 6.45 over 2020–25 and 4.06 from 2024, and it turned negative in 2025 (Borri-Liu-Tsyvinski-Wu). Better arbitrage capacity (portfolio margin, spot ETFs and CME) is the documented driver. Published numbers mostly ignore or understate liquidation, margin-spike and exchange-default risk (FTX). Out-of-sample, and in our own repo test with costs, the realistic 2024–26 return is in the low single digits per year.

### Cited Findings
- **Schmeling, Schrimpf & Todorov, "Crypto carry", BIS WP 1087 (Apr 2023, revised Oct 2025); also CEPR DP 20719 [WP]:** crypto carry (futures-spot gap) "averages above 10% annually", reaches up to 60% p.a. (40%+ in the CEPR abstract), and is far larger than carry in equities, bonds, FX or commodities. It covers BTC and ETH. — [BIS WP 1087](https://bis.org/publ/work1087.htm); [CEPR DP 20719](https://ideas.repec.org/p/cpr/ceprdp/20719.html)
- SST drivers: interest-rate differentials explain "very little". Variation comes from a volatile crypto convenience yield driven by trend-chasing small investors who want leveraged long exposure. Arbitrage capital is scarce because "margins spike and positions get liquidated during drawdowns". There is some evidence of segmentation between crypto exchanges and traditional finance, and crypto futures show excess volatility relative to spot. — [BIS WP 1087 summary](https://www.bis.org/publications/working-paper-1087-crypto-carry)
- SST crash predictability: high carry predicts future price crashes, and rises in carry coincide with rises in the price of crash insurance. In other words, carry is compensation for crash/liquidation risk, not a free lunch. — [BIS WP 1087](https://bis.org/publ/work1087.htm)
- SST reports that perpetuals were more than 98% of BTC futures volume in its sample (as cited by Borri et al.). — [Borri, Liu, Tsyvinski, Wu, arXiv 2510.14435](https://arxiv.org/pdf/2510.14435)
- *Gap:* I could not retrieve the full SST PDF (bis.org served HTML to scripts), so per-year carry, Sharpe and net-of-cost figures from SST are missing here.
- **Christin, Routledge, Soska & Zetlin-Jones, "The Crypto Carry Trade" (CMU, v1.0, 1 Aug 2022) [WP]:**
  - Sample: Binance, 18 coins, both USDT-margined and coin-margined perpetuals, 2020-08-11 to 2022-06-20, at 8-hour funding frequency.
  - Results: in-sample annual Sharpe ratios of 7–10 across coins; for BTC, 12.8 (one settlement type) and 7.0 (the other), lower for coin-settled contracts. Returns are high and volatility is small, and the trade is positive in both large rallies and large crashes.
  - The paper explicitly "abstract[s] from margin, leverage, transaction costs". — [CMU PDF](https://www.andrew.cmu.edu/user/azj/files/CarryTrade.v1.0.pdf)
- Christin et al.: after Binance cut maximum leverage (to 50x, starting 23 Jul 2021) and tightened limits for new accounts, funding rates were "dramatically smaller" and carry Sharpe ratios fell, more so for the USDT contract. They read this as evidence that carry is paid by retail leveraged longs. They also discuss liquidation and auto-liquidation fees as a risk for the carry trader. — [CMU PDF](https://www.andrew.cmu.edu/user/azj/files/CarryTrade.v1.0.pdf)
- An SEC comment letter cites Christin et al.: BTC USDT carry Sharpe 8.76, coin-denominated 4.93. These differ from the 12.8/7.0 in v1.0, probably a different version. — [SEC comment](https://www.sec.gov/comments/S7-2026-21/s7202621-1011079-3235289.pdf)
- **He, Manela, Ross & von Wachter, "Fundamentals of Perpetual Futures", arXiv 2212.06888, v7 Sep 2026 [WP]; presented at the 2024 Utah Winter Finance Conference, no journal listed:**
  - Theory: derives no-arbitrage perpetual prices (perp ∝ spot), including the "clamp" in exchange funding formulas, plus bounds under trading costs.
  - Deviations: mean absolute deviation from the benchmark is about 52–90% per year across coins, far larger than CIP deviations in FX. Deviations comove across coins and "diminish over time". Sample: 2020-01-08 to 2024-03-11 (BTC, ETH, BNB, DOGE, ADA).
  - Strategy results: a threshold "random-maturity arbitrage" strategy (enter when the spread exceeds the cost-tier bound, exit at the frictionless benchmark) earns a BTC Sharpe of 3.35 at retail-level fees and 11.65 for zero-fee market makers. With effective bid-ask spreads added, these are 3.27 and 10.46. Performance is better for ETH and altcoins.
  - Return decomposition (BTC, annual %): total 49.6 (2020), 64.8 (2021), 60.0 (2022), 41.7 (2023), 21.4 (2024). Funding share: 19.6, 30.1, 4.1, 5.5, 18.2. Price convergence dominates, and the funding component "seems to diminish over time". — [arXiv 2212.06888](https://arxiv.org/pdf/2212.06888)
- He et al., causal evidence for arbitrage capacity: when Binance introduced portfolio margining on 20 Apr 2022, the cross-coin absolute deviation fell 3.3–7.8 pp annualized (HAC t from −1.71 to −4.09) from pre-event levels of 23–27 pp, a compression of one seventh to one third. Order flow has larger price impact when arbitrageurs are constrained. — [arXiv 2212.06888](https://arxiv.org/pdf/2212.06888)
- **Borri, Liu, Tsyvinski & Wu, "Cryptocurrency as an Investable Asset Class: Coming of Age", arXiv 2510.14435 (2025) [WP/review]:**
  - Data: SST-style carry on Binance BTC perpetual, 8-hourly, 1 Aug 2020 to 31 May 2025.
  - Results: annualized Sharpe 6.45 over the full sample, 4.06 from 2024, negative in 2025. Profit is mostly funding: mean about 8% p.a. with 0.8% volatility.
  - The authors warn that funding-harvesting "yield" products such as Ethena (about $14bn stablecoin in Sep 2025) depend on this premium, which is "neither guaranteed nor permanent". — [arXiv 2510.14435](https://arxiv.org/pdf/2510.14435)
- **CME/ETF basis (2024–2026) [IND]:**
  - Coinbase Institutional reports the CME basis fell from about 25–45% annualized in late 2023 to about 10% in the weeks after the Jan 2024 spot ETF launch. — [Coinbase Feb 2024 outlook](https://www.coinbase.com/institutional/research-insights/research/monthly-outlook/monthly-outlook-feb-2024)
  - CME research says spot ETFs made the basis trade scalable for institutions, and the front-month basis briefly went below zero in Feb 2025. — [CME OpenMarkets](https://www.cmegroup.com/openmarkets/equity-index/2025/Spot-ETFs-Give-Rise-to-Crypto-Basis-Trading.html)
  - CME BTC open interest fell to about $7.2bn in early Apr 2026 as the basis compressed and basis trades unwound. — [The Block, Apr 2026](https://www.theblock.co/post/396722/cme-bitcoin-futures-activity-slumps-to-14-month-low-as-basis-trade-unwind-drains-institutional-demand)
- **In-repo replication [internal, not peer-reviewed]:** `btc_funding_arb_backtest.py` (spot long + perp short, real funding + basis, 0.3% round-trip cost, 10 coins 2020–2026) found strong 2021 results (+11–24%) but a test-period (2024–26) median of only +2.9% per year, with 6/10 coins positive in every test year. About +2 USDT per year on 130 USDT. — `C:/Users/USER/Desktop/coin-watch/docs/FUNDING_ARB_TESTI.md`

### Inferences
- The size of the gross premium is well replicated across independent teams (SST/BIS, CMU, WashU/Copenhagen, Yale-led review) for 2020–2022: double-digit annual carry with very high in-sample Sharpe ratios. Its decay since 2022–24 is also replicated in Borri et al., He et al. and our own test.
- The very high Sharpe ratios (7–13) understate risk:
  - Exchange default risk is excluded, and FTX was exactly the venue many arbitrageurs used.
  - Margin calls on the short leg during spikes, and USDT/stablecoin risk, are also outside the numbers.
  - The 8-hour return series looks smooth until it isn't.
  - SST's own crash-predictability result says carry compensates for crash risk.
- The He et al. strategy returns of 20–65% p.a. are for an active spread-convergence strategy, apparently on levered or notional capital and before exchange-default risk. They should not be read as attainable on small retail capital. Their 2024 BTC total of 21% is still far above the plain-funding figures in Borri et al. (mean about 8% over 2020–25, negative in 2025), so the methodologies differ. Treat He et al. returns as an upper bound.
- Realistic net picture for a retail account in 2024–2026: low single-digit annual returns, similar to T-bill or stablecoin lending yields, with tail risk. This is consistent with the repo's own +2.9% per year median.

### Gaps
- SST full-text numbers (by year, net of costs, perps vs dated futures) not retrieved.
- No peer-reviewed journal version found for SST, Christin et al. or He et al. as of this search. All are working papers. (SST may be forthcoming; not verified.)
- No academic paper found that measures carry returns net of realistic retail costs, margin and exchange-default risk jointly for 2024–2026.

## Q2. Cross-sectional carry/funding factor (long low-funding, short high-funding): evidence?

### Takeaway
I found no peer-reviewed paper establishing a cross-sectional funding-rate factor in crypto. Evidence is limited to related facts and unverified web material:
- funding deviations comove strongly across coins (He et al.), which limits diversification;
- altcoin carry is larger but riskier (Christin et al., He et al.);
- the established crypto cross-section literature (size, momentum, market) does not include funding.

### Cited Findings
- He et al.: the futures-spot deviation ρ is highly correlated across BTC, ETH, BNB, DOGE and ADA (for example, ρ_BTC vs ρ_ETH 0.88), and funding is also correlated across coins. — [arXiv 2212.06888](https://arxiv.org/pdf/2212.06888)
- Christin et al.: carry Sharpe ratios are "relatively high" for most of the 18 Binance coins, and the leverage-cut era lowered funding across most coins. This is a cross-coin time-series result, not a long-short sort. — [CMU PDF](https://www.andrew.cmu.edu/user/azj/files/CarryTrade.v1.0.pdf)
- Liu & Tsyvinski (NBER w25882), and Liu, Tsyvinski & Wu (2022, Journal of Finance): crypto market, size and momentum factors capture the cross-section of returns. Funding is not among them. — [NBER w25882](https://www.nber.org/papers/w25882.pdf)
- An unattributed web "paper" reports a dollar-neutral long-low/short-high funding factor with in-sample Sharpe 0.71, about 0.4 net out of sample, and max drawdown about 35%. It has no author, venue or data provenance, so treat it as **unverified**. — [bryanvine.github.io](https://bryanvine.github.io/alpha-research/paper2.html)
- In-repo [internal]: the "CEO günlük %1" test included cross-sectional funding carry (plus 10 more coins). The variants selected in training were about zero or negative in the test period. — `C:/Users/USER/Desktop/coin-watch/docs/CEO_GUNLUK_YUZDE1_RAPORU.md`

### Inferences
- A long-low/short-high funding portfolio is mainly a bet on short crowded leveraged longs and long under-loved coins. Because funding and deviations comove strongly, most of the time-series premium is common (market-wide leverage demand), and the cross-sectional spread is small relative to perp trading costs and squeeze risk on short legs.
- This is consistent with the repo test failing out of sample.

### Gaps
- No peer-reviewed or well-identified working paper with a funding-sorted cross-sectional portfolio was found within this search budget. SSRN may hold such papers but none surfaced.

## Q3. Variance/volatility risk premium in BTC/ETH options (Deribit): is systematic option selling profitable net of costs and tail risk?

### Takeaway
Implied variance in BTC options is above realized variance on average, so a large variance risk premium exists and is larger than for the S&P 500 (Alexander & Imeraj; Almeida et al.). But:
- the premium reverses violently in crashes (realized far above implied in March 2020);
- option trading costs on Deribit are high;
- no peer-reviewed study I found shows net-of-cost, tail-adjusted profitability of systematic option writing.

Evidence on delta-hedged option returns is mixed and points to illiquidity compensation.

### Cited Findings
- **Alexander & Imeraj, "The Bitcoin VIX and its variance risk premium", Journal of Alternative Investments [PR]:**
  - Method: a VIX-style BTC index built from 15-minute Deribit option prices, with extra filtering for Deribit's irregular expiries; compares 30-day BTC realized variance, implied volatility and the VRP with equities, oil, gold, EUR/USD and 10-year Treasuries.
  - Main claim: the BTC VRP (in their sign convention, negative = implied > realized) is "much larger than in equity indices". Unhedged variance-swap writers look profitable most of the time but face larger and more frequent payouts. — [Sussex repository](https://sro.sussex.ac.uk/id/eprint/91094/); [Alexander, QuantMinds summary](https://informa.turtl.co/story/through-the-hedge-and-backwards-quantminds-emagazine-q2-2021/page/6)
- Imeraj PhD thesis, "Trading Bitcoin Options" (Sussex, 2023) [thesis]: BTC implied volatility as a fair variance-swap rate across maturities. — [figshare](https://sussex.figshare.com/articles/thesis/Trading_bitcoin_options/24610158/1/files/43243263.pdf)
- **Almeida, Grith, Miftachov & Wang, "Risk Premia in the Bitcoin Market", arXiv 2410.15195 [WP]:**
  - Data: Deribit options Jul 2017 to Dec 2022, prices Jan 2014 to Dec 2022, 27-day horizon.
  - VRP level: unconditional BTC VRP = 0.14 (annualized variance units; implied above realized) vs about 0.02 for the S&P 500. By regime, 0.12 in high-volatility states and 0.17 in low-volatility states.
  - Return premium: about 66% p.a.
  - Crash reversal: in March 2020 realized variance far exceeded implied, and the VRP fell below −2.
  - What the paper does not cover: it tests no option-selling strategy and nets no costs. It notes Deribit's fee of 0.03% of the underlying, capped at 12.5% of option value. The paper also has internally inconsistent sample counts (1,992 vs 1,301 days). — [arXiv 2410.15195](https://arxiv.org/html/2410.15195v2)
- **Sign conventions differ, but the substance is the same:** Alexander's "negative VRP" and Almeida's "positive 0.14" both mean implied > realized, so option sellers earn on average.
- **Atanasova et al., "Illiquidity Premium and Crypto Option Returns" [WP; conference paper]:**
  - Data: Deribit BTC options, Jan 2020 to Jul 2024.
  - Finding: option illiquidity raises delta-hedged returns, and much of the cross-section of returns reflects hedging and rebalancing costs that compensate liquidity providers. A search snippet quotes a daily average delta-hedged return of 0.24% and a call alpha of 0.17% per day.
  - Caveat: I could not open the PDF (403), so the sign convention (long vs short option) is unverified. — [ACFR PDF](https://acfr.aut.ac.nz/__data/assets/pdf_file/0006/969378/950002_Atanasova_Illiquidity-Premium-and-Crypto-Option-Returns.pdf)
- Alexander et al. (arXiv 2109.02776): trading costs are much higher in crypto options than in spot or futures, and market-maker hedging costs rise with inventory imbalance. — [arXiv 2109.02776](https://arxiv.org/pdf/2109.02776v2.pdf)
- **Industry backtest [IND]:** Deribit Insights' weekend option-selling backtest includes fees and 5% premium slippage. It finds negatively skewed returns (many small wins, rare large losses) and warns that a short sample may not include the left tail. — [Deribit Insights](https://insights.deribit.com/?p=99807)

### Inferences
- The gross VRP is robustly documented across at least two independent teams with different samples (2017–2022 Deribit).
- Whether systematic selling survives costs and tails is not established in peer-reviewed work. Three things work against it:
  - the March 2020 episode alone (VRP below −2) shows a single event can wipe out years of premium;
  - Deribit option spreads and fees are large relative to the premium on short-dated options;
  - Deribit's inverse (coin-margined) structure adds wrong-way collateral risk: collateral falls in value exactly when short puts lose.
- For a 130 USDT account, the Deribit minimum contract (0.1 BTC) makes delta-hedged or diversified selling impractical anyway (inference; contract size not re-verified in this search).

### Gaps
- No peer-reviewed paper found that reports net-of-cost P&L of a systematic short straddle, strangle or variance swap on BTC/ETH with tail analysis for 2020–2026.
- ETH VRP-specific results were not found.
- The Atanasova et al. sign and magnitude are unverified.

## Q4. Liquidity/illiquidity premia (Amihud-type) and transaction-cost estimates in crypto

### Takeaway
Several papers find an illiquidity premium in the crypto cross-section using Amihud-type measures. It is concentrated in small, low-volume, hard-to-trade coins, where trading costs, delisting and survivorship issues likely consume it. For large pairs (BTC/USD, BTC/USDT), measured spreads are tiny (often below 1 bp), so the binding retail cost is fees plus slippage, not the spread.

### Cited Findings
- **Zhang & Li (2023), International Journal of Finance & Economics 28(1), 472–492 [PR]:** with Amihud illiquidity, portfolio sorts and Fama-MacBeth regressions, finds a negative liquidity-return relation, i.e., an illiquidity premium in crypto. — [IDEAS](https://ideas.repec.org/a/wly/ijfiec/v28y2023i1p472-492.html)
- **Peng & Shams (2024), China Accounting and Finance Review [PR, per USQ repository]:** 1,160 coins; significant illiquidity premium not explained by size; proposes a 4-factor model (market, size, reversal, illiquidity). — [USQ PDF](https://research.usq.edu.au/download/448ba51f55d384fe690327821d236d1e3d144b4eaaf32ac1a59aa49b54567ddd/979923/cafr-06-2024-0077en.pdf)
- "Momentum and liquidity in cryptocurrencies", arXiv 1904.00890 [WP]: the illiquidity premium is strongest among past losers, and the UMD/IML factors are not pervasive across all brackets. — [arXiv 1904.00890](https://arxiv.org/pdf/1904.00890)
- Bianchi, Babiak & Dickerson, Riksbank WP 413 (2022) [WP]: the liquidity-related premium is concentrated in low-volume assets. — [Riksbank WP 413](https://www.riksbank.se/globalassets/media/rapporter/working-papers/2022/no.-413-trading-volume-and-liquidity-provision-in-cryptocurreny-markets.pdf)
- **Brauneis, Mestel, Riordan & Theissen (2021), "How to measure the liquidity of cryptocurrency markets?", Journal of Banking & Finance 124 [PR]:**
  - Time-series tracking: Corwin-Schultz and Abdi-Ranaldo high/low spread estimators track liquidity changes best.
  - Levels and rankings: Amihud and Kyle-Obizhaeva estimators best capture liquidity levels and venue rankings.
  - No single best measure exists. — [IDEAS](https://ideas.repec.org/a/eee/jbfina/v124y2021ics0378426620303022.html); [Mannheim OA](https://madoc.bib.uni-mannheim.de/62108/)
- Same group, Journal of Empirical Finance 69 (2022) [PR]: the BTCUSD market is more liquid than US equities, with bid-ask spreads often below 1 bp. — [EconPapers](https://econpapers.repec.org/RePEc:eee:empfin:v:69:y:2022:i:c:p:106-122)
- He et al. include effective bid-ask spreads in strategy costs: the BTC Sharpe falls only from 3.35 to 3.27 at retail fees. Fees, not spreads, dominate for BTC perps. — [arXiv 2212.06888](https://arxiv.org/pdf/2212.06888)
- In-repo cost measurement [internal]: Binance USDⓈ-M round-trip cost about 8–12 bp (taker plus slippage), about 4 bp maker. No intraday signal cleared it. — `C:/Users/USER/Desktop/coin-watch/CLAUDE.md` (HF research and archive test summaries)

### Inferences
- An illiquidity premium among small coins is a paper premium for a retail trader. It sits where spreads, impact, exchange-listing risk and survivorship bias are largest. None of the cited papers was confirmed to report net-of-cost implementable returns.
- For liquid majors the relevant cost is fees (about 4–10 bp per side retail) rather than spread. This is why high-turnover strategies fail and low-turnover premia (carry, trend) are the only candidates.

### Gaps
- Not verified: whether Zhang & Li or Peng & Shams report returns net of transaction costs, or out-of-sample or subperiod stability.
- Makarov & Schoar (2020, JFE) on cross-exchange arbitrage spreads and capital controls was not re-fetched in this search and is not cited here.
- No academic estimate found of 2024–2026 retail all-in costs on Binance perps beyond fee schedules.
