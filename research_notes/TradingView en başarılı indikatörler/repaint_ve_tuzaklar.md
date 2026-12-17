# Why popular TradingView indicators and Strategy Tester results look profitable but fail live

## 1. Repainting in Pine Script (TradingView's own documentation and named scripts)

### Takeaway
TradingView's own manual estimates that more than 95% of indicators repaint in some form. It names future leaks (`request.security` with lookahead and no `[1]` offset), strategies run on non-standard charts, and realtime-intrabar alerts or orders as "unacceptable" types. Famous scripts such as LuxAlgo's Nadaraya-Watson Envelope admit that they repaint by default. ZigZag and pivot or SMC tools only look precise because their pivots are confirmed after the fact.

### Cited Findings
- TradingView defines repainting as script behavior that makes "historical vs realtime calculations or plots to behave differently", and estimates that over 95% of indicators repaint in some form. — [TradingView Pine docs: Repainting](https://www.tradingview.com/pine-script-docs/concepts/repainting/)
- The manual sorts repainting into four categories. (a) Widespread and often acceptable: using the unconfirmed current bar, or higher-timeframe data on realtime bars. (b) Potentially misleading: plotting into the past, or realtime results that cannot be replicated on historical bars. (c) Unacceptable: leaking future information into the past, strategies on non-standard charts, and using realtime intrabars for alerts or orders. (d) Unavoidable: data revisions and changes to the chart's starting bar. — [TradingView Pine docs: Repainting](https://www.tradingview.com/pine-script-docs/concepts/repainting/)
- Historical bars store only OHLC values. On a realtime bar, high, low and close keep changing until the bar closes, and only the open is fixed. A cross signal that appears mid-bar can therefore vanish. The manual says that avoiding repainting means signals come later ("You can't have your cake and eat it too"). — [TradingView Pine docs: Repainting](https://www.tradingview.com/pine-script-docs/concepts/repainting/)
- `request.security()` returns only confirmed values on historical bars but can return unconfirmed values on realtime bars, so higher-timeframe signals can repaint. The documented fix is to offset the expression by `[1]` and use `lookahead = barmerge.lookahead_on`, which the manual wraps as `noRepaintSecurity()`. — [TradingView Pine docs: Repainting](https://www.tradingview.com/pine-script-docs/concepts/repainting/)
- Using `lookahead_on` without the `[1]` offset returns future data on historical bars. The manual calls this "dangerously misleading" and says publications that use it are moderated. — [TradingView Pine docs: Repainting](https://www.tradingview.com/pine-script-docs/concepts/repainting/)
- A pivot is detected only N bars after it happens. Scripts that then plot it N bars back, with an offset, mislead users about when the signal actually appeared. TradingView recommends plotting without an offset by default. — [TradingView Pine docs: Repainting](https://www.tradingview.com/pine-script-docs/concepts/repainting/)
- `barstate.isconfirmed` gives reproducible, non-repainting behavior. `barstate.isnew` is true at the close on historical bars but at the open in realtime. `varip` and `timenow` produce behavior that historical bars cannot reproduce. — [TradingView Pine docs: Repainting](https://www.tradingview.com/pine-script-docs/concepts/repainting/)
- **ZigZag:** TradingView's built-in ZigZag help page says the last line "is not final" and that the indicator removes or redraws it if later price action invalidates its pivot. The confirmation lag depends on the "Pivot legs" input, and "Calculate projected pivots" draws pivots that are not yet confirmed. — [TradingView Help: Zigzag indicator](https://ru.tradingview.com/support/solutions/43000591664/) (also [kr mirror](https://kr.tradingview.com/support/solutions/43000591664/))
- A community ZigZag author describes the trade-off this way: with repaint you get signals instantly but they change, and without it you get late but confirmed pivots. — [ZigZag with Real-Time Confirmation Stats](https://it.tradingview.com/script/Mlb9H3VB-ZigZag-with-Real-Time-Confirmation-Stats/)
- **LuxAlgo Nadaraya-Watson Envelope:** the script page says it "can be subject to repainting" by default, and a non-repainting smoothing method is offered in the settings. In repainting mode, triangles stay at the bar where they first appeared even if a recalculation later removes the cross. LuxAlgo also says it has no data showing the tool beats classic band or envelope indicators. — [Nadaraya-Watson Envelope [LuxAlgo]](https://www.tradingview.com/script/Iko0E2kL-Nadaraya-Watson-Envelope-LuxAlgo/) (a related script is the [Nadaraya-Watson Estimator [LUX]](https://www.tradingview.com/script/amRCTgFw-Nadaraya-Watson-Estimator-LUX))
- **LuxAlgo Smart Money Concepts:** the description does not mention repainting or swing-confirmation lag, and calls its output "real-time market structure". Its disclaimers say the script is "for educational purposes only" and that "there is no supporting data regarding the validity of these teachings". The page shows roughly 192.3K, 1,298 and 5.36M (unlabeled; probably likes/boosts, comments and views). — [Smart Money Concepts (SMC) [LuxAlgo]](https://www.tradingview.com/script/CnB3fSph-Smart-Money-Concepts-SMC-LuxAlgo/)

### Inferences
- The Nadaraya-Watson endpoint problem is a classic future leak. A centered kernel smoother uses bars on both sides, so every historical point is fitted with data that did not yet exist. The envelope looks perfect on history and is recalculated on the live edge. LuxAlgo's own warning confirms that the default mode repaints.
- Swing, BOS/CHoCH and order-block scripts depend on pivots, so they inherit the same confirmation lag. On history the labels sit at the exact high or low, but live they can only appear N bars later. The internal project test `docs/SMC_TESTI.md` found 0/48 variants passing once that lag was modeled (internal evidence, not an external source).
- The popularity metrics on the SMC page (millions of views) say nothing about performance. The authors themselves disclaim any supporting data.

### Gaps
- I found no systematic, sourced list of named TradingView scripts that the moderators flagged or removed for repainting. Moderation actions are not public.
- I did not verify which current LuxAlgo SMC version confirms swings with a delay. The description does not say.
- I did not find a Heikin Ashi help article that names specific famous scripts. The general rule is covered in section 2.

## 2. Strategy Tester pitfalls (TradingView documentation)

### Takeaway
By default the Strategy Tester charges zero commission, guesses intrabar price paths from OHLC, keeps bar magnifier off, and fills orders on the synthetic prices of non-standard charts (Heikin Ashi, Renko). Several "Script execution" settings can introduce lookahead. TradingView's publishing rules require at least 100 trades, realistic commissions and no repainting, but nothing enforces this for private or invite-only scripts.

### Cited Findings
- **Commission:** the default is none ("If not specified, the strategy applies no commission to filled orders"). — [TradingView Pine docs: Strategies](https://www.tradingview.com/pine-script-docs/concepts/strategies/)
- **Fill timing:** by default the script runs once on each bar's closing tick, and market orders fill at the next bar's open. With `process_orders_on_close = true`, orders fill on the same closing tick, which can be optimistic relative to live execution. — [TradingView Pine docs: Strategies](https://www.tradingview.com/pine-script-docs/concepts/strategies/)
- **Intrabar assumption:** the broker emulator infers the intrabar path from OHLC (for example open → high → low → close) and cannot see the real tick order. This matters when a stop and a target both sit inside one bar. — [TradingView Pine docs: Strategies](https://www.tradingview.com/pine-script-docs/concepts/strategies/)
- **Bar magnifier:** off by default, and `use_bar_magnifier` needs Premium or Ultimate. The tester can request at most 200,000 lower-timeframe bars, so early history falls back to the OHLC assumption. — [TradingView Pine docs: Strategies](https://www.tradingview.com/pine-script-docs/concepts/strategies/)
- **Gaps:** if price gaps through a pending order's level, the order fills at the next bar's open, not at the specified level. — [TradingView Pine docs: Strategies](https://www.tradingview.com/pine-script-docs/concepts/strategies/)
- **`calc_on_every_tick`:** when true, the strategy recalculates on every realtime tick while history executes only at bar close. Orders can differ between the two, which the repainting page says invalidates backtest results. — [TradingView Pine docs: Strategies](https://www.tradingview.com/pine-script-docs/concepts/strategies/); [Repainting](https://www.tradingview.com/pine-script-docs/concepts/repainting/)
- **`calc_on_order_fills`:** "enabling some strategies to execute after order fills can cause lookahead bias on historical bars". More generally, "Modifying a strategy's 'Script execution' settings can cause repainting". — [TradingView Pine docs: Strategies](https://www.tradingview.com/pine-script-docs/concepts/strategies/)
- **Non-standard charts:** on Heikin Ashi, Renko and similar charts, results "do not reflect actual market conditions by default" because fills use synthetic prices. The fix is `fill_orders_on_standard_ohlc = true` or the "Standard bars" fill option. The repainting page classes such strategies as "unacceptable". — [TradingView Pine docs: Strategies](https://www.tradingview.com/pine-script-docs/concepts/strategies/); [Repainting](https://www.tradingview.com/pine-script-docs/concepts/repainting/)
- **Other defaults that distort results:** pyramiding defaults to 1, and `strategy.entry()` reversals add the size of the open position. Only the latest 9,000 trades are kept in the trade list. — [TradingView Pine docs: Strategies](https://www.tradingview.com/pine-script-docs/concepts/strategies/)
- **Publishing rules:** published strategies need "at least 100 trades", with more on shorter timeframes. Commissions must be enabled (zero only with a justification). Disabling margin and similar "manipulations that inflate results" are not allowed, and so is repainting ("No repainting or techniques that artificially boost performance"). Authors must explain their parameter choices. Slippage is not mentioned. — [TradingView Strategy publishing rules](https://www.tradingview.com/support/solutions/43000764681-strategy-publishing-rules/)
- According to a search summary of the Script publishing rules, they ask for realistic commission and slippage, realistic account sizes, and say that risking more than 5–10% of equity per trade is not typically viable. I did not open the page to verify the exact wording. — [TradingView Script publishing rules](https://www.tradingview.com/support/solutions/43000590599-script-publishing-rules/)

### Inferences
- A strategy that is profitable with the defaults (zero cost, OHLC path guess, next-open fill) can be unprofitable at real crypto futures costs. Internal project tests found round-trip costs of about 8–12 bp, which wiped out every high-frequency edge tested (internal, CLAUDE.md).
- The 100-trade minimum is low for statistical significance. Section 4 argues for t > 3 and several years of out-of-sample data.

### Gaps
- I found no TradingView documentation on the default slippage value. It appears to be 0 ticks, but I did not verify this from the docs.

## 3. Popularity versus profitability: selection bias, retail outcomes and finfluencers

### Takeaway
I found no credible study of how published TradingView strategies perform live. The closest evidence shows that retail traders who rely on technical analysis or day trading overwhelmingly lose money. Social-media popularity is uncorrelated with skill, or negatively correlated: antiskilled finfluencers have more followers.

### Cited Findings
- **Brazil, day trading futures (Chague, De-Losso, Giovannetti, 2019, "Day Trading for a Living?"):** 97% of people who day traded for more than 300 days lost money. Only 0.4% earned more than a bank teller's daily pay, and the authors found no evidence of learning. The sample of 19,646 traders is reported by secondary sources. — [SSRN copy via Scribd](https://www.scribd.com/document/428540384/SSRN-id3423101); secondary sources [Fool](https://www.fool.com/money/buying-stocks/articles/heres-what-happens-when-you-day-trade) and [Entrepreneur](https://entrepreneur.com/money-finance/why-97-of-traders-lose-money-but-ai-is-changing-that/501732). Note: secondary sources word the statistic in different ways, so cite the paper.
- **Taiwan, full TWSE data 1992–2006 (Barber, Lee, Liu, Odean):** aggregate day-trader performance is negative and 80% quit within two years. Only a small group of traders who were profitable the year before keeps earning abnormal returns: "less than 1 percent" of day traders in the 2011 draft, and 1.6% of day traders (12% of day-trading volume) in the later version. Published in the Journal of Financial Markets (2014), with a follow-up in the Review of Asset Pricing Studies (2020). — [2011 draft (Berkeley)](https://faculty.haas.berkeley.edu/odean/papers/day%20traders/day%20trading%20and%20learning%20110217.pdf); [JFM 2014 (RePEc)](https://econpapers.repec.org/RePEc:eee:finmar:v:18:y:2014:i:c:p:1-24); [RAPS 2020](https://ideas.repec.org/a/oup/rasset/v10y2020i1p61-93..html)
- **Netherlands (Hoffmann & Shefrin, 2014, JEBO 107:487–511):** 5,500 clients of a Dutch online broker, 2000–2006. Clients who used technical analysis underperformed non-users by about 0.7% per month: roughly 0.5 points from poorer selection and 0.2 points from costs. The penalty was concentrated among frequent options traders. — [RePEc](https://econpapers.repec.org/RePEc:eee:jeborg:v:107:y:2014:i:pb:p:487-511); [CXO summary](https://www.cxoadvisory.com/individual-investing/technical-analysis-a-drag/)
- **ESMA, CFDs (2018 product intervention):** national regulator data showed that 74–89% of retail CFD accounts lose money, with average losses of €1,600–€29,000 per client. This led to leverage limits, negative balance protection and a mandatory risk warning that later had to state each provider's own loss percentage. — [ESMA press release](https://esma.europa.eu/press-news/esma-news/esma-agrees-prohibit-binary-options-and-restrict-CFDS-protect-retail-investors); [ESMA renewal notice](https://www.esma.europa.eu/sites/default/files/library/esma35-43-1912_cfd_renewal_3_-_notice_en.pdf)
- **Finfluencers (Kakhbod, Kazempour, Livdan, Schürhoff; SFI 2023 / CEPR):** using StockTwits data, about 28% of finfluencers are skilled (followers earn +2.6% per month abnormal) and 56% are antiskilled (−2.3% per month). Skilled finfluencers have fewer followers than unskilled or antiskilled ones, and this holds out of sample. A contrarian strategy against finfluencers earned 1.2% per month out of sample. — [SFI news](https://www.sfi.ch/en/about-us/news/finfluencers-under-the-microscope-advice-vs.-entertainment); [CEPR DP20204](https://cepr.org/publications/DP20204); [AEA 2025 slides](https://www.aeaweb.org/conference/2025/program/powerpoint/fDynKkk6) (the 2025 version gives 55/29/16%)

### Inferences
- The same mechanism probably applies to TradingView scripts. Boosts, views and "Editors' Picks" reward visuals (colored zones, labels, perfectly placed historical arrows that repaint or are confirmed late) and marketing, not verified live P&L. The finfluencer study is the closest quantitative evidence that popularity and skill are separate, or even inversely related.
- Survivorship bias: scripts or vendors whose results decay quietly disappear or get re-versioned, while the screenshots of the winners keep circulating.

### Gaps
- **I found no credible academic or independent study of the live, out-of-sample performance of published TradingView strategies or popular indicators.** This should be stated explicitly in the report.
- I did not search for eToro or social-trading studies (such as "copy trading" outcomes), so I have no sourced figures on them.

## 4. Vendor marketing and regulator warnings (TradingView, CFTC, FCA, SPK)

### Takeaway
TradingView's own vendor rules ban unsubstantiated or future-performance claims. Regulators in the US (CFTC), UK (FCA) and Turkey (SPK) explicitly warn about paid signal services, trading bots and finfluencers that promise high or guaranteed returns.

### Cited Findings
- TradingView treats anyone offering access to invite-only scripts as a "vendor". Performance and signal-accuracy claims must be substantiated, and the rules say it is impossible to substantiate claims about a script's future performance. Vendors who make unrealistic claims or mislead traders can be permanently banned. Private scripts are not reviewed by moderators. — [TradingView Vendor Requirements](https://www.tradingview.com/support/solutions/43000549951-vendor-requirements/); [Script publishing rules](https://www.tradingview.com/support/solutions/43000590599-script-publishing-rules/); [Publishing invite-only scripts](https://www.tradingview.com/support/solutions/43000614617-publishing-invite-only-scripts)
- **CFTC (Jan 2024), "AI Won't Turn Trading Bots into Money Machines":** the advisory covers automated bots and signal services that send buy and sell alerts. It warns that promises of high or guaranteed returns are red flags and that AI cannot predict the future. — [CFTC advisory](https://www.cftc.gov/LearnAndProtect/AdvisoriesAndArticles/AITradingBots.html); [Press release 8854-24](https://www.cftc.gov/PressRoom/PressReleases/8854-24)
- **CFTC (2019), social-media advisory:** signal and software pitches "often come with hidden costs or don't perform as promised". Scammers may let victims profit early to build trust. — [CFTC social media advisory](https://www.cftc.gov/ConsumerProtection/FraudAwarenessPrevention/CFTCFraudAdvisories/nothing_to_like_about_social_media_scammers.html)
- **FCA FG24/1 (26 Mar 2024):** financial promotions on social media, including memes, reels and streams, must be fair, clear and not misleading. Unauthorised finfluencers may breach the financial promotion restriction, and the FCA announced charges against nine finfluencers in 2024. — [FCA FG24/1](https://www.fca.org.uk/publications/finalised-guidance/fg24-1-finalised-guidance-financial-promotions-social-media); [FCA press release](https://www.fca.org.uk/news/press-releases/fca-warns-firms-and-finfluencers-keep-their-social-media-ads-lawful)
- **SPK (Turkey):** repeated warnings that membership-based groups on social media and messaging apps (WhatsApp, Telegram) market stocks and steer investors without authorization. This advice can serve market fraud, and joining some groups can carry legal risk. — [SPK 2023 notice](https://spk.gov.tr/duyurular/basin-duyurulari/2023/sosyal-medya-uzerinden-hisse-pazarlanmasina-iliskin-duyuru); [SPK 2020](https://spk.gov.tr/duyurular/basin-duyurulari/2020/basin-aciklamasi-04-06-2020); [SPK 2024 fraud notice](https://www.spk.gov.tr/duyurular/basin-duyurulari/2024/dolandiricilik-suclarina-iliskin-duyuru_26092024)
- A law-firm commentary (secondary, not official) says paid Telegram or YouTube signal services without an SPK license count as unauthorized activity under SPKn art. 109, and that the investor compensation scheme excludes losses from investment advice. — [bilalalyar.av.tr](https://bilalalyar.av.tr/yatirim-danismanligi-izinsiz-faaliyet-2026/)

### Inferences
- Buy/sell-signal indicators sold through Telegram or Discord with "win rate" screenshots match the regulators' red-flag profile: guaranteed or high returns, testimonials, and early wins to build trust.

### Gaps
- I found no SEC-specific finfluencer enforcement in this pass, although the SEC has acted on touting cases. I found no regulatory action that names LuxAlgo or any specific TradingView vendor, and I do not claim one.

## 5. Data snooping and multiple testing

### Takeaway
When many rules or parameters are tried on the same data, the best one looks significant by chance. The finance literature corrects for this with White's Reality Check, Harvey–Liu–Zhu's t > 3 hurdle, and Bailey–López de Prado's deflated Sharpe ratio and probability of backtest overfitting.

### Cited Findings
- Sullivan, Timmermann and White (1999, Journal of Finance 54(5)) applied White's Reality Check bootstrap to the Brock–Lakonishok–LeBaron rule universe on about 100 years of DJIA data to quantify and adjust for data-snooping bias. Later work notes they also tested the rules on 1987–1996 as true out-of-sample data. This is outside the 2015 window but is the foundational method. — [EconPapers](https://econpapers.repec.org/RePEc:bla:jfinan:v:54:y:1999:i:5:p:1647-1691); [LSE eprint](https://researchonline.lse.ac.uk/id/eprint/119144)
- Harvey, Liu and Zhu (2016, Review of Financial Studies 29:5–68) argue that a newly discovered factor needs a t-ratio above 3.0, not 2.0, because of multiple testing, and that "most claimed research findings in financial economics are likely false". — [NBER w20592](https://nber.org/papers/w20592); [SSRN](https://papers.ssrn.com/abstract=2513152)
- Bailey, Borwein, López de Prado and Zhu propose the probability of backtest overfitting (PBO), estimated with combinatorially symmetric cross-validation, and a minimum backtest length (Journal of Computational Finance, 2017). Their illustration: trying about 45 variations on a short sample is enough to likely produce a spurious Sharpe ratio of 1 or more. — [SSRN PBO](https://papers.ssrn.com/abstract=2326253); [eScholarship](https://escholarship.org/content/qt4w1110bb/qt4w1110bb.pdf)
- The deflated Sharpe ratio (Bailey & López de Prado) corrects for "selection bias under multiple testing and non-Normally distributed returns". — [SSRN DSR](https://papers.ssrn.com/abstract=2460551)

### Inferences
- TradingView's input optimization, and a community that publishes only the best-looking parameter sets, is a multiple-testing machine. Hundreds of scripts × parameters × symbols × timeframes almost guarantee impressive in-sample curves. The internal project generators tried about 4,700 rules each and found no rule profitable net of costs out of sample (`docs/STRATEJI_URETICI_RAPORU.md`, internal).

### Gaps
- I did not retrieve the exact Reality Check results (p-values for the best rule, in-sample versus out-of-sample) from Sullivan–Timmermann–White.

## 6. Checklist for judging an indicator honestly

### Takeaway
An indicator deserves trust only if it gives the same signals in history as it did live (bar close, no lookahead, no offset), survives realistic costs, beats buy-and-hold over several separate years and assets out of sample, and clears a multiple-testing-adjusted significance bar.

### Cited Findings (each item tied to a source)
1. **Repaint test:** add the script, watch it live or on Bar Replay, and check whether past arrows move or vanish. Require signals on `barstate.isconfirmed` (bar close). — [Repainting docs](https://www.tradingview.com/pine-script-docs/concepts/repainting/)
2. **Lookahead check:** for `request.security`, accept only the `[1]` + `lookahead_on` pattern (or `lookahead_off` with a confirmed HTF bar). Reject `lookahead_on` without an offset. — [Repainting docs](https://www.tradingview.com/pine-script-docs/concepts/repainting/)
3. **Pivots, ZigZag, SMC, kernel smoothers:** treat the signal time as pivot bar + confirmation bars, with no `offset=`. Use the non-repainting mode, for example LuxAlgo Nadaraya-Watson with repaint off. — [Repainting docs](https://www.tradingview.com/pine-script-docs/concepts/repainting/); [ZigZag help](https://ru.tradingview.com/support/solutions/43000591664/); [LuxAlgo NWE](https://www.tradingview.com/script/Iko0E2kL-Nadaraya-Watson-Envelope-LuxAlgo/)
4. **Standard candles only:** no strategy on Heikin Ashi or Renko, or set `fill_orders_on_standard_ohlc = true`. — [Strategies docs](https://www.tradingview.com/pine-script-docs/concepts/strategies/)
5. **Execution settings:** `calc_on_every_tick`, `calc_on_order_fills` and `process_orders_on_close` off unless justified. Turn the bar magnifier on, and when a stop and a target fall in the same bar, assume the stop hit first. — [Strategies docs](https://www.tradingview.com/pine-script-docs/concepts/strategies/)
6. **Costs:** set commission and slippage to the real venue's values (TradingView's default is zero commission). Include funding for perpetual futures. — [Strategies docs](https://www.tradingview.com/pine-script-docs/concepts/strategies/); [Strategy publishing rules](https://www.tradingview.com/support/solutions/43000764681-strategy-publishing-rules/)
7. **Sample:** at least 100 trades is TradingView's own floor; require several hundred and at least 2–3 separate years, including a bear year. — [Strategy publishing rules](https://www.tradingview.com/support/solutions/43000764681-strategy-publishing-rules/)
8. **Out of sample:** pick parameters on the training years, then test once on later years. Run the same parameters on several assets. — [Sullivan–Timmermann–White](https://econpapers.repec.org/RePEc:bla:jfinan:v:54:y:1999:i:5:p:1647-1691); [PBO](https://papers.ssrn.com/abstract=2326253)
9. **Significance after multiple testing:** count how many variants were tried. Require t > 3 or a deflated Sharpe ratio, and compare with buy-and-hold. — [Harvey–Liu–Zhu](https://nber.org/papers/w20592); [DSR](https://papers.ssrn.com/abstract=2460551)
10. **Marketing red flags:** win-rate screenshots, guaranteed or high returns, private or invite-only code with no published strategy report, and claims about future performance. — [TradingView Vendor Requirements](https://www.tradingview.com/support/solutions/43000549951-vendor-requirements/); [CFTC advisory](https://www.cftc.gov/LearnAndProtect/AdvisoriesAndArticles/AITradingBots.html)
11. **Forward test:** paper or testnet trade for weeks to months before risking money, and compare live signals with the backtest's signals on the same bars. — [Repainting docs](https://www.tradingview.com/pine-script-docs/concepts/repainting/) (a historical/realtime mismatch is the definition of repainting)

### Inferences
- Items 1–5 remove artifacts (repainting, fake fills), item 6 removes cost illusions, and items 7–9 remove selection and overfitting illusions. The repo's own testing protocol in CLAUDE.md (commission included, stop before target within one bar, at least 2–3 years, out-of-sample check, pre-set bar) already covers 5–9.

### Gaps
- The checklist has not been validated as a whole by any single external source. It is assembled from the sources above.
