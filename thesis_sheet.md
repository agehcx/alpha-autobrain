# Thesis Sheet

The economic rationale behind each generated alpha.

## flow

- **volume_shock** — Abnormal volume signals informed trading / attention; spikes often precede continuation. Volume vs its own recent average.
  ```
  rank(volume / ts_mean(volume, 20))
  ```
- **price_volume_divergence** — When price and volume decouple, the move is fragile. Negative rank-correlation of price and volume tends to reverse.
  ```
  -ts_corr(rank(close), rank(volume), 10)
  ```
- **volume_shock** — Abnormal volume signals informed trading / attention; spikes often precede continuation. Volume vs its own recent average.
  ```
  group_neutralize(rank(volume / ts_mean(volume, 20)), subindustry)
  ```
- **price_volume_divergence** — When price and volume decouple, the move is fragile. Negative rank-correlation of price and volume tends to reverse.
  ```
  group_neutralize(-ts_corr(rank(close), rank(volume), 10), subindustry)
  ```
- **volume_shock** — Abnormal volume signals informed trading / attention; spikes often precede continuation. Volume vs its own recent average.
  ```
  rank(volume / ts_mean(volume, 60))
  ```
- **price_volume_divergence** — When price and volume decouple, the move is fragile. Negative rank-correlation of price and volume tends to reverse.
  ```
  -ts_corr(rank(close), rank(volume), 20)
  ```
- **volume_shock** — Abnormal volume signals informed trading / attention; spikes often precede continuation. Volume vs its own recent average.
  ```
  group_neutralize(rank(volume / ts_mean(volume, 60)), subindustry)
  ```
- **price_volume_divergence** — When price and volume decouple, the move is fragile. Negative rank-correlation of price and volume tends to reverse.
  ```
  group_neutralize(-ts_corr(rank(close), rank(volume), 20), subindustry)
  ```

## liquidity

- **amihud_illiquidity** — Amihud (2002): illiquid stocks (big price move per unit volume) carry an illiquidity premium. |return| / dollar-volume.
  ```
  ts_mean(abs(returns) / (volume * close + 1), 20)
  ```
- **amihud_illiquidity** — Amihud (2002): illiquid stocks (big price move per unit volume) carry an illiquidity premium. |return| / dollar-volume.
  ```
  group_neutralize(ts_mean(abs(returns) / (volume * close + 1), 20), subindustry)
  ```
- **amihud_illiquidity** — Amihud (2002): illiquid stocks (big price move per unit volume) carry an illiquidity premium. |return| / dollar-volume.
  ```
  ts_mean(abs(returns) / (volume * close + 1), 60)
  ```
- **amihud_illiquidity** — Amihud (2002): illiquid stocks (big price move per unit volume) carry an illiquidity premium. |return| / dollar-volume.
  ```
  group_neutralize(ts_mean(abs(returns) / (volume * close + 1), 60), subindustry)
  ```

## microstructure

- **overnight_drift** — Overnight (close-to-open) returns behave differently from intraday and carry a documented drift from after-hours news.
  ```
  rank(open / ts_delay(close, 1) - 1)
  ```
- **overnight_drift** — Overnight (close-to-open) returns behave differently from intraday and carry a documented drift from after-hours news.
  ```
  group_neutralize(rank(open / ts_delay(close, 1) - 1), subindustry)
  ```

## momentum

- **momentum_12_1** — Jegadeesh & Titman (1993): stocks that rose over the past ~12 months (skipping the most recent month to avoid reversal) keep outperforming. Classic cross-sectional momentum.
  ```
  rank(ts_mean(returns, 200) - ts_mean(returns, 10))
  ```
- **high_52w** — George & Hwang (2004): nearness to the 52-week high predicts future returns better than raw momentum (anchoring underreaction).
  ```
  close / ts_max(high, 240)
  ```
- **trend_macd** — Trend following: fast EMA above slow EMA = uptrend. MACD-style difference of moving averages.
  ```
  ts_mean(close, 12) / ts_mean(close, 50) - 1
  ```
- **price_acceleration** — Second derivative of price: momentum that is itself speeding up tends to persist (gamma of the trend).
  ```
  ts_delta(ts_delta(close, 5), 5)
  ```
- **momentum_12_1** — Jegadeesh & Titman (1993): stocks that rose over the past ~12 months (skipping the most recent month to avoid reversal) keep outperforming. Classic cross-sectional momentum.
  ```
  group_neutralize(rank(ts_mean(returns, 200) - ts_mean(returns, 10)), subindustry)
  ```
- **high_52w** — George & Hwang (2004): nearness to the 52-week high predicts future returns better than raw momentum (anchoring underreaction).
  ```
  group_neutralize(close / ts_max(high, 240), subindustry)
  ```
- **trend_macd** — Trend following: fast EMA above slow EMA = uptrend. MACD-style difference of moving averages.
  ```
  group_neutralize(ts_mean(close, 12) / ts_mean(close, 50) - 1, subindustry)
  ```
- **price_acceleration** — Second derivative of price: momentum that is itself speeding up tends to persist (gamma of the trend).
  ```
  group_neutralize(ts_delta(ts_delta(close, 5), 5), subindustry)
  ```
- **momentum_12_1** — Jegadeesh & Titman (1993): stocks that rose over the past ~12 months (skipping the most recent month to avoid reversal) keep outperforming. Classic cross-sectional momentum.
  ```
  rank(ts_mean(returns, 200) - ts_mean(returns, 20))
  ```
- **trend_macd** — Trend following: fast EMA above slow EMA = uptrend. MACD-style difference of moving averages.
  ```
  ts_mean(close, 12) / ts_mean(close, 100) - 1
  ```
- **price_acceleration** — Second derivative of price: momentum that is itself speeding up tends to persist (gamma of the trend).
  ```
  ts_delta(ts_delta(close, 10), 10)
  ```
- **momentum_12_1** — Jegadeesh & Titman (1993): stocks that rose over the past ~12 months (skipping the most recent month to avoid reversal) keep outperforming. Classic cross-sectional momentum.
  ```
  group_neutralize(rank(ts_mean(returns, 200) - ts_mean(returns, 20)), subindustry)
  ```
- **trend_macd** — Trend following: fast EMA above slow EMA = uptrend. MACD-style difference of moving averages.
  ```
  group_neutralize(ts_mean(close, 12) / ts_mean(close, 100) - 1, subindustry)
  ```
- **price_acceleration** — Second derivative of price: momentum that is itself speeding up tends to persist (gamma of the trend).
  ```
  group_neutralize(ts_delta(ts_delta(close, 10), 10), subindustry)
  ```
- **momentum_12_1** — Jegadeesh & Titman (1993): stocks that rose over the past ~12 months (skipping the most recent month to avoid reversal) keep outperforming. Classic cross-sectional momentum.
  ```
  rank(ts_mean(returns, 250) - ts_mean(returns, 10))
  ```
- **trend_macd** — Trend following: fast EMA above slow EMA = uptrend. MACD-style difference of moving averages.
  ```
  ts_mean(close, 20) / ts_mean(close, 50) - 1
  ```
- **momentum_12_1** — Jegadeesh & Titman (1993): stocks that rose over the past ~12 months (skipping the most recent month to avoid reversal) keep outperforming. Classic cross-sectional momentum.
  ```
  group_neutralize(rank(ts_mean(returns, 250) - ts_mean(returns, 10)), subindustry)
  ```
- **trend_macd** — Trend following: fast EMA above slow EMA = uptrend. MACD-style difference of moving averages.
  ```
  group_neutralize(ts_mean(close, 20) / ts_mean(close, 50) - 1, subindustry)
  ```
- **momentum_12_1** — Jegadeesh & Titman (1993): stocks that rose over the past ~12 months (skipping the most recent month to avoid reversal) keep outperforming. Classic cross-sectional momentum.
  ```
  rank(ts_mean(returns, 250) - ts_mean(returns, 20))
  ```
- **trend_macd** — Trend following: fast EMA above slow EMA = uptrend. MACD-style difference of moving averages.
  ```
  ts_mean(close, 20) / ts_mean(close, 100) - 1
  ```
- **momentum_12_1** — Jegadeesh & Titman (1993): stocks that rose over the past ~12 months (skipping the most recent month to avoid reversal) keep outperforming. Classic cross-sectional momentum.
  ```
  group_neutralize(rank(ts_mean(returns, 250) - ts_mean(returns, 20)), subindustry)
  ```
- **trend_macd** — Trend following: fast EMA above slow EMA = uptrend. MACD-style difference of moving averages.
  ```
  group_neutralize(ts_mean(close, 20) / ts_mean(close, 100) - 1, subindustry)
  ```

## reversal

- **short_term_reversal** — Lehmann (1990): last week's winners tend to give it back next week (liquidity-provision / overreaction). Short the recent move.
  ```
  -ts_rank(returns, 3)
  ```
- **long_term_reversal** — De Bondt & Thaler (1985): over 3-5 years, past losers beat past winners as overreaction unwinds. Price vs long moving average.
  ```
  -(close / ts_mean(close, 240) - 1)
  ```
- **bollinger_meanrev** — Mean reversion to a moving average: when price is many sigmas above its band it tends to fall back. Bollinger z-score, shorted.
  ```
  -(close - ts_mean(close, 20)) / (ts_std_dev(close, 20) + 1e-6)
  ```
- **vwap_dislocation** — Price far from VWAP signals temporary order-flow imbalance that reverts toward fair value.
  ```
  -(close / vwap - 1)
  ```
- **short_term_reversal** — Lehmann (1990): last week's winners tend to give it back next week (liquidity-provision / overreaction). Short the recent move.
  ```
  group_neutralize(-ts_rank(returns, 3), subindustry)
  ```
- **long_term_reversal** — De Bondt & Thaler (1985): over 3-5 years, past losers beat past winners as overreaction unwinds. Price vs long moving average.
  ```
  group_neutralize(-(close / ts_mean(close, 240) - 1), subindustry)
  ```
- **bollinger_meanrev** — Mean reversion to a moving average: when price is many sigmas above its band it tends to fall back. Bollinger z-score, shorted.
  ```
  group_neutralize(-(close - ts_mean(close, 20)) / (ts_std_dev(close, 20) + 1e-6), subindustry)
  ```
- **vwap_dislocation** — Price far from VWAP signals temporary order-flow imbalance that reverts toward fair value.
  ```
  group_neutralize(-(close / vwap - 1), subindustry)
  ```
- **short_term_reversal** — Lehmann (1990): last week's winners tend to give it back next week (liquidity-provision / overreaction). Short the recent move.
  ```
  -ts_rank(returns, 5)
  ```
- **long_term_reversal** — De Bondt & Thaler (1985): over 3-5 years, past losers beat past winners as overreaction unwinds. Price vs long moving average.
  ```
  -(close / ts_mean(close, 500) - 1)
  ```
- **bollinger_meanrev** — Mean reversion to a moving average: when price is many sigmas above its band it tends to fall back. Bollinger z-score, shorted.
  ```
  -(close - ts_mean(close, 40)) / (ts_std_dev(close, 40) + 1e-6)
  ```
- **short_term_reversal** — Lehmann (1990): last week's winners tend to give it back next week (liquidity-provision / overreaction). Short the recent move.
  ```
  group_neutralize(-ts_rank(returns, 5), subindustry)
  ```
- **long_term_reversal** — De Bondt & Thaler (1985): over 3-5 years, past losers beat past winners as overreaction unwinds. Price vs long moving average.
  ```
  group_neutralize(-(close / ts_mean(close, 500) - 1), subindustry)
  ```
- **bollinger_meanrev** — Mean reversion to a moving average: when price is many sigmas above its band it tends to fall back. Bollinger z-score, shorted.
  ```
  group_neutralize(-(close - ts_mean(close, 40)) / (ts_std_dev(close, 40) + 1e-6), subindustry)
  ```
- **short_term_reversal** — Lehmann (1990): last week's winners tend to give it back next week (liquidity-provision / overreaction). Short the recent move.
  ```
  -ts_rank(returns, 10)
  ```
- **short_term_reversal** — Lehmann (1990): last week's winners tend to give it back next week (liquidity-provision / overreaction). Short the recent move.
  ```
  group_neutralize(-ts_rank(returns, 10), subindustry)
  ```

## risk

- **low_volatility** — Ang et al. (2006) / 'low-vol anomaly': low total-volatility stocks earn higher risk-adjusted returns than high-vol ones.
  ```
  -ts_std_dev(returns, 60)
  ```
- **idiosyncratic_vol** — Ang et al. (2006): residual volatility after removing the market factor is negatively priced. Market proxy = cross-sectional mean return (group_mean over market).
  ```
  -ts_std_dev(returns - ts_regression(returns, group_mean(returns, market), 60), 60)
  ```
- **low_beta_bab** — Frazzini & Pedersen 'Betting Against Beta': low-beta stocks earn higher risk-adjusted returns. Beta = slope of stock vs market return.
  ```
  -ts_regression(returns, group_mean(returns, market), 120)
  ```
- **intraday_range** — High-low range is a volatility proxy; wide-range names mean-revert as the volatility risk premium gets paid.
  ```
  -ts_mean((high - low) / close, 10)
  ```
- **downside_semideviation** — Investors fear downside more than they value upside (Ang, Chen & Xing 2006). Volatility of only the negative returns is priced; short high downside-risk names.
  ```
  -ts_std_dev(min(returns, 0), 60)
  ```
- **max_lottery** — Bali, Cakici & Whitelaw (2011): stocks with extreme recent max daily returns ('lottery' stocks) are overbought and underperform.
  ```
  -ts_max(returns, 20)
  ```
- **low_volatility** — Ang et al. (2006) / 'low-vol anomaly': low total-volatility stocks earn higher risk-adjusted returns than high-vol ones.
  ```
  group_neutralize(-ts_std_dev(returns, 60), subindustry)
  ```
- **idiosyncratic_vol** — Ang et al. (2006): residual volatility after removing the market factor is negatively priced. Market proxy = cross-sectional mean return (group_mean over market).
  ```
  group_neutralize(-ts_std_dev(returns - ts_regression(returns, group_mean(returns, market), 60), 60), subindustry)
  ```
- **low_beta_bab** — Frazzini & Pedersen 'Betting Against Beta': low-beta stocks earn higher risk-adjusted returns. Beta = slope of stock vs market return.
  ```
  group_neutralize(-ts_regression(returns, group_mean(returns, market), 120), subindustry)
  ```
- **intraday_range** — High-low range is a volatility proxy; wide-range names mean-revert as the volatility risk premium gets paid.
  ```
  group_neutralize(-ts_mean((high - low) / close, 10), subindustry)
  ```
- **downside_semideviation** — Investors fear downside more than they value upside (Ang, Chen & Xing 2006). Volatility of only the negative returns is priced; short high downside-risk names.
  ```
  group_neutralize(-ts_std_dev(min(returns, 0), 60), subindustry)
  ```
- **max_lottery** — Bali, Cakici & Whitelaw (2011): stocks with extreme recent max daily returns ('lottery' stocks) are overbought and underperform.
  ```
  group_neutralize(-ts_max(returns, 20), subindustry)
  ```
- **low_volatility** — Ang et al. (2006) / 'low-vol anomaly': low total-volatility stocks earn higher risk-adjusted returns than high-vol ones.
  ```
  -ts_std_dev(returns, 120)
  ```
- **idiosyncratic_vol** — Ang et al. (2006): residual volatility after removing the market factor is negatively priced. Market proxy = cross-sectional mean return (group_mean over market).
  ```
  -ts_std_dev(returns - ts_regression(returns, group_mean(returns, market), 120), 120)
  ```
- **low_beta_bab** — Frazzini & Pedersen 'Betting Against Beta': low-beta stocks earn higher risk-adjusted returns. Beta = slope of stock vs market return.
  ```
  -ts_regression(returns, group_mean(returns, market), 250)
  ```
- **intraday_range** — High-low range is a volatility proxy; wide-range names mean-revert as the volatility risk premium gets paid.
  ```
  -ts_mean((high - low) / close, 20)
  ```
- **downside_semideviation** — Investors fear downside more than they value upside (Ang, Chen & Xing 2006). Volatility of only the negative returns is priced; short high downside-risk names.
  ```
  -ts_std_dev(min(returns, 0), 120)
  ```
- **low_volatility** — Ang et al. (2006) / 'low-vol anomaly': low total-volatility stocks earn higher risk-adjusted returns than high-vol ones.
  ```
  group_neutralize(-ts_std_dev(returns, 120), subindustry)
  ```
- **idiosyncratic_vol** — Ang et al. (2006): residual volatility after removing the market factor is negatively priced. Market proxy = cross-sectional mean return (group_mean over market).
  ```
  group_neutralize(-ts_std_dev(returns - ts_regression(returns, group_mean(returns, market), 120), 120), subindustry)
  ```
- **low_beta_bab** — Frazzini & Pedersen 'Betting Against Beta': low-beta stocks earn higher risk-adjusted returns. Beta = slope of stock vs market return.
  ```
  group_neutralize(-ts_regression(returns, group_mean(returns, market), 250), subindustry)
  ```
- **intraday_range** — High-low range is a volatility proxy; wide-range names mean-revert as the volatility risk premium gets paid.
  ```
  group_neutralize(-ts_mean((high - low) / close, 20), subindustry)
  ```
- **downside_semideviation** — Investors fear downside more than they value upside (Ang, Chen & Xing 2006). Volatility of only the negative returns is priced; short high downside-risk names.
  ```
  group_neutralize(-ts_std_dev(min(returns, 0), 120), subindustry)
  ```

## seasonality

- **seasonality_sameperiod** — Heston & Sadka (2008): a stock's return in the same calendar period historically recurs. Lag returns by ~1 year.
  ```
  rank(ts_delay(ts_mean(returns, 5), 240))
  ```
- **seasonality_sameperiod** — Heston & Sadka (2008): a stock's return in the same calendar period historically recurs. Lag returns by ~1 year.
  ```
  group_neutralize(rank(ts_delay(ts_mean(returns, 5), 240)), subindustry)
  ```
- **seasonality_sameperiod** — Heston & Sadka (2008): a stock's return in the same calendar period historically recurs. Lag returns by ~1 year.
  ```
  rank(ts_delay(ts_mean(returns, 20), 240))
  ```
- **seasonality_sameperiod** — Heston & Sadka (2008): a stock's return in the same calendar period historically recurs. Lag returns by ~1 year.
  ```
  group_neutralize(rank(ts_delay(ts_mean(returns, 20), 240)), subindustry)
  ```

