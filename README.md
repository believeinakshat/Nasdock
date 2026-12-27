<img src="docs/believe-in-akshat.svg" alt="Believe in Akshat" width="96">

# NasDock

**How far could a stock move in the next three trading days?** Pick one of 100 well-known US stocks and NasDock shows how much its price will probably change, using a small neural network tested on dates and companies it had never seen.

It doesn't say whether a price will go up or down. I tried that first, and the network did no better than assuming the price stays the same. How far a price could move is a little easier to predict.

> Educational project, not investment advice.

The idea, the steps, the colours and the tools: [how it was made](docs/how-it-was-made.md).

## Results

49,400 checks on 100 stocks, 2 January 2025 to 24 December 2026. The aim is a range that holds the price 8 times out of 10.

| | Checks | Network score | 60-day average score | Network's range held |
|---|---|---|---|---|
| 8 stocks it learned from | 3,952 | **0.872** | 0.910 | 78.4% |
| 92 stocks new to it | 45,448 | **0.786** | 0.812 | 78.2% |

- **It works on companies it never learned from.** For those, the 95% range for its advantage over the average is 0.013 to 0.041. Lower scores are better.
- **It's a modest edge**, about 3% to 4%. Around 2 in 10 prices still end outside the range, sometimes far outside.
- **"Jumpier than usual" means something.** After that label, prices moved 3.2% in three days on average, against 2.7% otherwise.

The score is the pinball loss at 80%, in percentage points. It counts both prices outside the range and ranges that were wider than needed.

The page also shows what's more likely:

- **Up, down or close:** the chances of moving up more than 2%, down more than 2%, or staying within 2%. They come from each stock's own range and how past moves up to 2022 were spread within theirs, so they differ by stock and day. In the final test they beat giving every stock the same odds (error 0.600 against 0.640) and using each stock's own history (0.623). Lower is better.
- **It still isn't a direction forecast.** Up usually comes out ahead of down because prices have gone up more often. The likeliest outcome was right 52% of the time, against 50% for always saying "stays within 2%".

## Run it

Needs Python 3.10 to 3.12.

```
python -m venv .venv
.venv\Scripts\activate            # macOS or Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m nasdock.app             # http://127.0.0.1:8060
```

The first start downloads prices, so it needs an internet connection. The trained network is included. Opening the page after a market close fetches the new prices, and the three days are counted from the latest close.

To repeat the whole experiment:

```
python -m nasdock.prices          # download the latest prices
python -m nasdock.train           # train nine networks and keep the best, a few minutes
python -m nasdock.evaluate        # score every stock on the final test dates
python -m pytest                  # quick tests on made-up prices
```

## Putting it online

```
python -m nasdock.export site     # writes a complete website into the folder "site"
```

The copy needs no Python and works on any website host. Run the command again after each market close to update it. It holds percentages and dates only, never prices, and a test checks that.

**Before publishing, check that your price provider allows it.** The prices here come from Yahoo Finance through [yfinance](https://github.com/ranaroussi/yfinance), which says they are meant for personal use. Percentages are still worked out from those prices, so a public site needs a provider that permits this. Only `download()` in `nasdock/prices.py` would change.

The price chart on the page is a [TradingView widget](https://www.tradingview.com/widget/), loaded only when someone asks for it.

## How the test is kept fair

1. **Split by date.** Training uses answers up to 2022, choosing uses 2023 and 2024, and the final score uses 2025 on.
2. **No peeking.** Each example uses only prices up to the checked day. A test checks that changing later prices never changes earlier examples.
3. **A simple rival.** The network starts as the 60-day average and has to earn every change to it.
4. **Rules set in advance.** The network is used only if it clearly beats the average on the choosing years and again in the final test. A stock gets the network's range only if it beat the average for that stock in 2023 and 2024, with a range that held 72% to 88% of the time.

The second rule failed for 11 stocks: Microsoft, Tesla, Costco, Moderna, T-Mobile, American Express, Medtronic, Lowe's, ExxonMobil, Chevron and Honeywell. After seeing that, I added a step: they show the 60-day average instead, and the page says so.

Three designs were tried with three random starts each: dense, convolutional and LSTM. All nine beat the average on the choosing years, and an LSTM did best. Every score is in [`reports/choices.json`](reports/choices.json), and every stock's result is in [`reports/results.json`](reports/results.json).

The final dates for the first eight stocks had been used before, to score an earlier version that guessed up or down. That didn't affect how these networks were trained or chosen.

## Project layout

| Path | What it holds |
|---|---|
| `nasdock/stocks.csv` | The 100 stocks |
| `nasdock/prices.py`, `nasdock/calendar.py` | Real prices, and which days the market is open |
| `nasdock/model.py` | Turning prices into examples, and answers into ranges |
| `nasdock/train.py` | Training and choosing the network |
| `nasdock/evaluate.py` | The final test |
| `nasdock/app.py`, `nasdock/web/` | The page |
| `nasdock/export.py` | A copy of the page for a website |
| `nasdock/sample.py` | A copy of the page with invented companies and simulated prices, for the portfolio |
| `models/`, `reports/` | The trained network and its scores |
| `research/` | The original notebook, unchanged |
| `docs/` | The logo |
| `tests/` | Quick tests |

## Limits

- It only sees past closing prices. It doesn't know about company results, news or market events, which cause many of the biggest moves.
- The stocks were picked because they are well known today, and all are large and listed in the US. Smaller companies may behave differently.
- One-off market closures can't be known in advance, so the third day can occasionally be later than shown.
- Yahoo can revise past prices, so repeated runs may differ slightly.

## License

[MIT](LICENSE)
