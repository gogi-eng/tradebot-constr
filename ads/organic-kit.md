# Organic Distribution Kit (EN + RU)

Ready-to-paste copy for free/organic promotion of **Tradebot-constr**.
Landing: https://gogi-eng.github.io/tradebot-constr/ · Sales: @Taro_quantum_deal_bot

Every public post keeps the disclaimer: this is software infrastructure, not
financial advice; futures trading carries a high risk of loss; backtests do not
guarantee returns.

---

## 1. X / Twitter thread (EN) — 7 tweets

**1/7**
I built a no-code constructor for crypto futures bots and let a benchmark brute-force **231,984 strategy combinations** across 30 liquid pairs. The result surprised me. 🧵

**2/7**
The stack: Python + Next.js, 58 signal blocks (trend, candle patterns, RSI/MACD/Stoch, volume, volatility, levels). You assemble a rule from blocks, hit "Backtest" and see trades, winrate, PnL and drawdown on 15m / 1h.

**3/7**
Then paper mode: virtual orders on public candles. No API keys, no real orders, real statistics. This is where most "bot sellers" stop showing you data.

**4/7**
We published the losses too. After commission, 0.02% slippage per side and funding, **most of those 231,984 configurations lose money** — and it's visible in the reports instead of hidden behind a "best month" screenshot.

**5/7**
The single filter `shooting_star` showed +0.59% on a short out-of-sample window. On 180 days across 3 majors it was unprofitable even before fees. That's what honest backtesting looks like.

**6/7**
Try it yourself — no signup needed for the constructor and leaderboard:
http://62.144.33.85/?utm_source=x&utm_medium=social&utm_campaign=launch&utm_content=thread

**7/7**
Licenses from $49 (7-day paper trial, 25% referral). This is infrastructure to test your own hypotheses — not a money printer.
Not financial advice. Futures trading involves a high risk of loss.

---

## 2. Reddit posts

### r/algotrading (value-first, no direct link in title)
**Title:** I brute-forced 231,984 crypto futures strategy combinations — here's the honest result

**Body:**
I run a no-code strategy constructor and let it exhaustively test all triples of signal blocks (trend, candle patterns, RSI/MACD/Stoch, volume, volatility, levels) across 30 liquid USDT perpetuals on 15m and 1h.

Method: train/test 70/30, then 180 days Binance/Bybit with 0.02% slippage per side and funding.

Result: the top train configurations did **not** hold out-of-sample. After costs, most went negative. A single `shooting_star` filter printed +0.59% on a short OOS, then lost on 180d across 3 majors even before fees.

I think the value is the tooling (transparent backtests with costs, paper mode, open block params) rather than any single "winning" config. Curious what the community thinks about cost-aware backtesting vs. the usual curve-fit results people sell.

(Link in comments if allowed — constructor + leaderboard are free to try, no signup.)

### r/cryptocurrency
**Title:** Built an open, cost-aware backtester for crypto futures — the losses are published, not hidden

**Body:**
Most trading-bot marketing shows a cherry-picked winning screenshot. I built a platform (Binance/Bybit/Weex) where the benchmark result — 231,984 combinations, most unprofitable after fees — is public in the leaderboard.

No-code constructor, paper trading without API keys, and honest out-of-sample reporting with commission + slippage + funding. Licenses from $49 with a 7-day trial.

Not financial advice. Futures trading is high risk.

### r/Daytrading (short, educational)
**Title:** Why I publish my losing backtests (and why you should distrust anyone who doesn't)

**Body:**
Built a crypto futures bot platform. Exhaustive search over 231,984 configs, then 180 days with fees/slippage/funding. Most "beautiful" strategies died after costs.

Lesson: if a bot seller won't show you the cost-adjusted out-of-sample results, walk away. Tools that show the losses are the honest ones. Happy to share the methodology.

---

## 3. Hacker News — Show HN (EN)

**Title:** Show HN: Tradebot-constr — no-code crypto futures bots with honest backtests

**Text:**
Full-stack (Python/FastAPI + Next.js) platform to build, backtest and run futures bots on Binance, Bybit and Weex.

- No-code constructor (58 signal blocks)
- Cost-aware backtesting: commission, 0.02% slippage/side, funding
- Paper trading without API keys
- Public leaderboard that includes losing strategies
- Licenses from $49 (7-day trial, 25% referral)

The honest part: a brute-force benchmark of 231,984 combinations showed most strategies are unprofitable after costs, and that's published. I'd love feedback on the cost model and the backtesting methodology.

---

## 4. Product Hunt — launch post

**Tagline:** No-code crypto futures bots with backtests that show the losses, not just the wins.

**Description:**
Build, backtest and run futures bots on Binance/Bybit/Weex. 58 signal blocks, cost-aware backtests (commission + slippage + funding), paper trading without API keys, and a public leaderboard that includes losing strategies. From $49, 7-day trial, 25% referral.

---

## 5. Forum / community copy (EN)

**Title:** I built a full-stack crypto trading bot platform — now selling licenses

I've been running futures bots and turned the infrastructure into a product: a full-stack Python + Next.js platform with a no-code strategy constructor, cost-aware backtesting, paper/testnet execution and a trade journal.

- Binance, Bybit and Weex (via CCXT)
- Honest backtest reports — no cherry-picked results
- From $49 (paper + signals), $499 full source, $2,500 white-label
- 7-day trial, 25% referral commission

https://gogi-eng.github.io/tradebot-constr/ · @Taro_quantum_deal_bot

---

## 6. РУС — X/Twitter тред (7 твитов)

**1/7**
Собрал конструктор торговых ботов для фьючерсов без кода и прогнал бенчмарк: 231 984 комбинации стратегий на 30 ликвидных парах. Результат меня удивил. 🧵

**2/7**
Стек: Python + Next.js, 58 блоков-фильтров (тренд, паттерны, RSI/MACD/Stoch, объёмы, волатильность, уровни). Собираешь правило из блоков, жмёшь «Бэктест» — видишь сделки, winrate, PnL и просадку на 15m/1h.

**3/7**
Дальше paper-режим: виртуальные сделки по публичным свечам. Без API-ключей, без реальных ордеров, статистика настоящая. Здесь большинство «продавцов ботов» перестают показывать данные.

**4/7**
Мы публикуем и убытки. После комиссии, проскальзывания 0.02% на сторону и funding большинство из 231 984 конфигураций теряет — и это видно в отчётах, а не спрятано за «лучшим скриншотом месяца».

**5/7**
Одиночный фильтр shooting_star дал +0.59% на коротком OOS. На 180 днях и трёх мажорах он убыточен даже без комиссий. Так выглядит честный бэктест.

**6/7**
Попробуй сам — конструктор и лидерборд без регистрации:
http://62.144.33.85/?utm_source=x&utm_medium=social&utm_campaign=launch&utm_content=thread

**7/7**
Лицензии от 49 USDT (пробный период 7 дней, реферальные 25%). Это инфраструктура для проверки своих гипотез — не «печатный станок».
Не инвестиционная рекомендация. Фьючерсы — высокий риск потери средств.

---

## 7. Приоритетный порядок запуска (органика, бесплатно)

1. **GitHub SEO** — sitemap, robots, OG/Twitter meta, JSON-LD, topics (сделано автономно).
2. **X-тред** — нужен аккаунт/API. Публиковать не залпом, а по 1-2 твита в день.
3. **Reddit** — сначала value-пост в r/algotrading (без прямой ссылки в заголовке), затем r/cryptocurrency, r/Daytrading. Нужен аккаунт с кармой.
4. **Product Hunt** — запуск в понедельник/вторник, нужен аккаунт maker.
5. **HN Show HN** — разовый пост, нужен аккаунт; self-promo допускается в Show HN.
6. **Форумы/Indie Hackers** — копия выше, по правилам площадок.

> Везде: ссылка на конструктор/лидерборд (бесплатно, без регистрации) конвертит лучше, чем сразу на оплату. Дисклеймер обязателен в каждом посте.
