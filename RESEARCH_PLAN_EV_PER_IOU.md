# Research Plan: LP-Centric EV of Perp “IOUs” and Pool Imbalance

## 1. Objective

Investigate AMM perp exchanges from the **LP’s perspective**: treat each open perp position as an “IOU” (contingent claim) and estimate its **expected value (EV)** to the pool. Use this to test whether **pool imbalance** (long vs short OI skew) is actually bad for LPs, given that JLP is persistently imbalanced but appears to perform well vs GMX’s assumption that imbalance is harmful.

---

## 2. Conceptual Model: IOU and EV

- Each **open position** = one IOU: the LP has sold a contingent payoff to the trader.
- When the position closes:
  - **Trader loses** → LP gains (fees + |trader loss|).
  - **Trader wins** → LP loses (trader profit − fees).
- So for a single IOU, **EV to LP** (at open or at some snapshot) is:
  - **EV = P(trader loses) × E[LP gain | loss] + P(trader wins) × E[LP loss | win]**  
  (with sign convention: LP gain positive, LP loss negative.)

We don’t observe individual position outcomes in your datasets; we only have **aggregate realized outcomes** (e.g. per market per day). So we will:

- Define **EV at an aggregate level** (e.g. per $ of open interest, per position, or per $ of volume closed).
- Estimate it from **historical realized LP outcomes**, conditional on observables (market, side, volatility, regime, imbalance, etc.).
- Optionally **extrapolate to current open book**: sum EV over current OI using the same conditional expectations (e.g. “EV of all open SOL-long IOUs given current vol and regime”).

---

## 3. Data You Have (Summary)

| Source | Granularity | Key fields |
|--------|-------------|------------|
| **jupiterChainHistory.json** | Daily, chain + per market | `longOpenInterest`, `shortOpenInterest`, `realizedPnL` (trader), `realizedNetPnl`, `totalFeesUSD`, `unrealizedPnl`, `openPositions`, `dailyVolumeUsd`; per side: `averagePositionSize`, `averageLeverage`, `positionsCount` |
| **JLPHistorical.json** | High-frequency snapshots | `tvl`, `jlpVirtualPrice`, `jlpMarketPrice`, `poolsTotalSize`, `liquidityAllocations` (per-token size, utilization, weight) |
| **JLPMarketData.json** | Per-market, high-frequency | `longs`/`shorts`: `totalPositions`, `totalBalancesUSD`, `averageLeverage`; `priceUSD`, `volume24h`, `tvl` |
| **Liquidations.json** | Per event | `marketId`, `side` (LONG/SHORT), `amount`, `amountUSD`, `timestamp`, `leverage`, `collateralSymbol` |

Important: there is **no position-level data** (no entry price, size, leverage per position). So EV will be estimated for **cells** (e.g. market × side × day, or binned by vol/regime) and then applied to aggregates (e.g. “all current SOL-long OI”).

---

## 4. Definition of “One IOU” and Observable Unit

Two equivalent ways to frame the unit:

- **Option A – Per dollar of OI:**  
  “What is the expected LP PnL per $1 of open interest that will eventually close?”  
  - **Numerator:** Realized LP PnL from positions that closed in the period (e.g. from `realizedNetPnl` and fees).  
  - **Denominator:** Either (i) OI at start of period that “turned over”, or (ii) volume closed (if available), or (iii) proxy like average OI over the period.  
  - Gives **EV per $ of exposure**.

- **Option B – Per position:**  
  “What is the expected LP PnL per open position that closes?”  
  - Same numerator; denominator = number of positions that closed (e.g. from change in `openPositions` + new opens, or from volume / average position size).  
  - Gives **EV per IOU ticket**.

Recommendation: start with **Option A (per $ OI)** because OI is directly in the data and ties to “size of the IOU”. This keeps the IOU size in dollars and makes regime-dependence explicit.

**Accounting note:** In `jupiterChainHistory` we have both `realizedPnL` (trader PnL) and `realizedNetPnl` (LP side). Confirm the exact definition (e.g. LP net = fees − trader PnL or fees + |trader loss|) so the “realized LP outcome” used as the target variable is unambiguous.

---

## 5. Outcome Variable (What We’re Predicting)

- **Primary:** Realized LP PnL per $ OI in a given **cell** (e.g. market × side × day, or market × side × regime).  
  - Outcome: e.g. `realizedNetPnl_market_day` (raw trader PnL; no funding) normalized by **average OI** (or start-of-day OI) for that market/side.  
  - **By regime:** Build regime buckets (e.g. from 7d/30d spot return); then EV per $ OI is computed (or predicted) **within each regime** so the metric is "EV per $ OI in this regime".
- **Secondary:** Binary or multinomial “LP win / loss / breakeven” per cell if you want to model P(trader loses) explicitly.

---

## 6. Controls (Covariates) for EV

To get a **conditional EV** (EV given regime, vol, etc.), include:

1. **Price volatility**  
   - **Source:** Build from `JLPMarketData.json` → `priceUSD` over time (and/or from `jupiterChainHistory` if you add or join a price series).  
   - **Metrics:** Rolling 7d and 30d realized vol (e.g. std of log returns); optionally 1d for short-term regimes.  
   - **Why:** High vol → larger wins/losses per position; may also affect win rate (e.g. more liquidations → LP wins).

2. **Market regime**  
   - **Trend:** 7d / 30d spot return (from same price series).  
   - **Regime labels:** Simple buckets, e.g. “strong up” / “mild up” / “sideways” / “down” (or use continuous trend as covariate).  
   - **Why:** Persistent trend can skew trader win rate (e.g. longs in a bull regime close in profit more often → worse for LP on long IOUs).

3. **Market identity**  
   - SOL vs WETH vs WBTC (and any others).  
   - **Why:** Different vol and liquidity; EV may differ by asset.

4. **Side (long vs short)**  
   - Separate long OI vs short OI and their realized outcomes.  
   - **Why:** EV of a “long IOU” vs “short IOU” can differ by regime and vol.

5. **Imbalance (your main research focus)**  
   - **Definition:** e.g. `longOI / (longOI + shortOI)` or `(longOI - shortOI) / (longOI + shortOI)` per market (and/or chain-level).  
   - **Why:** Test whether EV per $ OI (or per IOU) is worse when one side is heavily skewed (e.g. “crowded long”).

6. **Leverage and size**  
   - Use **average leverage** and **average position size** from chain history (and JLPMarketData) as proxies for “riskiness” of the IOU.  
   - **Why:** Higher leverage → more extreme outcomes; larger positions may have different closure behavior.

7. **Liquidations (from Liquidations.json)**  
   - **Aggregate:** Daily liquidation count and **liquidation notional (amountUSD)** per market (and per side: LONG vs SHORT).  
   - **Use as:** (i) Covariate: e.g. liquidation notional / OI or liquidation count (high liquidations → LP wins, can explain high EV in high-vol days). (ii) Interpretation: when EV is high, check if it’s driven by liquidations vs voluntary closes.  
   - **Why:** Liquidations are pure LP gains; they directly show when the "IOU" paid off for the pool.

8. **Time / activity**  
   - Day-of-week, or **daily volume / OI** (turnover), or **openPositions** level.  
   - **Why:** Liquidation and closure rates may vary with activity and time.

9. **Pool state (from JLPHistorical)**  
   - **Utilization** per asset, **pool composition** (e.g. SOL weight), **jlpVirtualPrice** growth.  
   - **Why:** To link EV to pool health and to see if high utilization or certain compositions correlate with better/worse LP outcomes.

---

## 6b. Scope: Raw Trader PnL Only (No Funding)

- **Assumption:** Funding is not paid to the pool. LP outcome from each IOU = **raw trading PnL** (fees + opposite of trader PnL when position closes).
- **Implication:** Use `realizedNetPnl` / `realizedPnL` / `totalFeesUSD` as the LP outcome; do not add or subtract funding. EV is "expected LP PnL from trading only".

---

## 7. Estimation Strategy (No Code Yet)

- **Step 1 – Build panel:** One row per (market, date) or (market, side, date) with:
  - Outcome: realized LP PnL (and fees) normalized by chosen denominator (e.g. closed notional or OI).
  - Covariates: vol, trend/regime, imbalance, avg leverage, avg size, market dummies, etc.
- **Step 2 – Define EV:** For each cell, **EV = observed realized LP outcome** (in sample). For out-of-sample or “current” EV, use a **model**: e.g. regression of normalized LP PnL on the covariates above (OLS or quantile regression), or a simple partition (e.g. by vol quintile × regime × side) and use cell means.
- **Step 3 – Control for confounders:** Include vol, regime, market, side, and imbalance together so that the **marginal effect of imbalance** on EV is estimated holding vol and regime fixed. That answers: “conditional on current vol and regime, is higher long (or short) imbalance associated with lower EV?”
- **Step 4 – Extrapolate to open book (optional):** For a given snapshot (e.g. latest chain history + JLPMarketData), for each (market, side) get current OI (and optionally position count). Assign the cell’s fitted EV (from the model) to that OI; sum over markets/sides to get “total EV of all open IOUs”. You can do this without individual positions—just map current aggregates to the same cells used in the model.

---

## 8. Imbalance vs EV: Hypothesis and Test

- **GMX-style hypothesis:** Imbalance is bad (directional risk, LP loses when the crowded side wins).
- **JLP observation:** JLP is often imbalanced but seems to perform well.
- **Test:**  
  - After controlling for vol, regime, market, and side, estimate: **EV_per_unit = f(imbalance, …)**.  
  - If the coefficient on imbalance is negligible or positive, then imbalance is not harmful (or is compensated). If negative, then imbalance is bad conditional on those controls.  
  - You can also allow **nonlinearity** (e.g. imbalance² or bins) and **interactions** (e.g. imbalance × regime: is imbalance worse in trending markets?).

---

## 9. What You Can Do With Existing Data

- **EV per $ OI (or per position) by market × side × day**, with controls: **yes**, using `jupiterChainHistory` + `JLPMarketData` for prices/vol and possibly `JLPHistorical` for pool state.
- **Volatility:** **yes**, from `JLPMarketData` (and/or JLPHistorical token prices) over time.
- **Regime:** **yes**, from same price series (returns).
- **Imbalance:** **yes**, from `longOpenInterest` and `shortOpenInterest` in chain history.
- **Extrapolate EV to “all open positions”:** **yes**, at aggregate level (assign cell-level EV to current OI by market/side); no need for individual position data.

---

## 10. Data Choices and Gaps

### 10.1 Closed volume / turnover (if not available)

- **Ideal:** Realized LP PnL / **$ notional that actually closed** that day → clean "EV per $ closed".
- **Without it:** Use **average OI** (or start-of-day OI) as the denominator: **EV per $ OI = realized LP PnL / avg OI** for that market/side/day.
- **How big a problem?** **Manageable.** The bias is that OI is a *stock* (total open exposure) while realized PnL is a *flow* (from positions that closed that day). So "realized PnL / OI" is not quite "EV per $ of exposure that closed"—it's "realized PnL per $ of exposure that was open". If turnover is stable over time, the ratio still identifies *relative* EV across regimes and imbalance (your main question). If turnover varies a lot (e.g. many closes on high-vol days), the level of EV per $ OI can be noisier or shifted, but **comparisons (e.g. high vs low imbalance, or bull vs bear regime) remain valid** as long as you control for vol and activity. So: **proceed with OI as denominator**; if you later get closed volume, re-run with it for a cleaner level estimate.

### 10.2 Funding

- **Assumption:** Not paid to the pool. **Out of scope;** focus on raw trader PnL only.

### 10.3 Liquidations

- **Available:** **Liquidations.json** (per event: marketId, side, amount, amountUSD, timestamp, leverage).  
- **Use:** Aggregate to **daily liquidation count and daily liquidation notional (sum of amountUSD)** per market and per side. Use as covariate and for interpretation (e.g. EV per $ OI high when liquidation share is high).

### 10.4 "Entry-time covariates" (point 4 – what this meant)

- **Meaning:** For each position *that eventually closed*, we'd know **conditions at the time it was opened** (e.g. volatility on entry day, regime at entry, leverage at entry). Then we could estimate "EV of an IOU **at the moment it's written**" conditional on those entry conditions.
- **Why it's optional:** We only have **aggregate** realized PnL by (market, day). We don't know which closing positions were opened in a high-vol vs low-vol day. So we condition on **current** (or same-day) vol/regime, not "vol/regime at open". For **EV per $ OI by regime** and for testing imbalance, that's enough: we're asking "in this regime, with this imbalance, what's the LP outcome per $ OI?" We do *not* need entry-time covariates.

### 10.5 JLP / pool performance (validation)

- **Meaning:** Compare your **EV per $ OI (by regime)** and **imbalance tests** to actual JLP performance (e.g. `jlpVirtualPrice` in JLPHistorical over the same period). If "imbalance not bad" or "EV high in X regime" lines up with periods when JLP did well, it supports the narrative. Optional sanity check, not required for the core EV/imbalance analysis.

---

## 11. Suggested Order of Work

1. **Data prep:** Flatten `jupiterChainHistory` to one row per (date, market) [and optionally (date, market, side)]; join price series (e.g. from JLPMarketData), derive vol and **regime**; add imbalance; aggregate **Liquidations.json** to daily count and notional per market (and per side).
2. **Accounting check:** Pin down `realizedNetPnl` vs `realizedPnL` vs `totalFeesUSD` so the “LP outcome” is correct.
3. **Descriptive:** Plot **EV per $ OI** over time by market and side; plot **EV per $ OI by regime** (e.g. boxplots or time series by regime bucket); plot imbalance over time; correlation of imbalance with EV per $ OI.
4. **Model:** Regress **EV per $ OI** on vol, **regime**, market, side, imbalance, **liquidation notional/count**, leverage, etc.; report **EV per $ OI by regime** (fitted or cell means); test significance and sign of imbalance.
5. **Imbalance test:** Formal test and possibly robustness (e.g. by subperiod, by market).
6. **Optional:** Aggregate EV of current open book (EV per $ OI by regime × current OI); optionally compare to JLP performance (e.g. `jlpVirtualPrice` growth) as validation.

---

## 12. Summary

- **EV:** **EV per $ OI by regime** — expected realized LP PnL (raw trader PnL, no funding) per dollar of open interest, conditional on **regime** and other observables.
- **Estimation:** Historical realized LP PnL from chain history, normalized by **average OI** (or start-of-day OI); model with **regime** as a key dimension plus: volatility, market, side, **imbalance**, **liquidation count/notional**, leverage/size, time/pool state.
- **Imbalance:** Include imbalance as a covariate; test whether it reduces EV after controlling for vol and regime. That directly addresses “is imbalance bad?” in a way that fits the JLP vs GMX question.
- **No position-level data needed:** All at market-day (and side) aggregates; optional: apply EV per $ OI by regime to current OI for “total EV of open IOUs”.
- **Data:** Funding out of scope. Liquidations in (Liquidations.json → daily notional/count per market and side). Closed volume: nice-to-have; without it, OI denominator is fine and relative comparisons (regime, imbalance) remain valid.

If you want, next step can be a short “variable and denominator choices” note (exact formulas for EV, imbalance, vol, regime) so that when you write code, the spec is unambiguous.
