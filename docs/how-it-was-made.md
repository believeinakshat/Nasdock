# How NasDock was made

How far could a stock move in three days?

| | |
|---|---|
| First version | May to July 2024 |
| Rebuilt | December 2026 |
| Design language | Liquid glass |
| Made by | Akshat Sharma |

## The idea

Everyone wants to know if a stock will go up. I tried to answer that and, honestly, I couldn't. So NasDock asks a better question: how far could it move?

Less exciting at parties. But you can test the answer.

## How it got here

1. **Tried to guess the price.** The first version was a small desktop app that tried to predict the next price.
2. **Got humbled.** Tested properly, guessing up or down did no better than saying "same as today".
3. **Changed the question.** Now it gives a range for the next three trading days, meant to hold the price 8 times out of 10.
4. **Made the network earn its place.** Nine small networks were trained, and the best one stayed. For 11 of the 100 stocks a simple average is used instead, and the page says so.
5. **Tested it on later dates.** In 49,400 checks on dates it never trained on, 78 in 100 prices ended inside the range.
6. **Let you have a go.** Guess what a made-up stock did next, and see if you beat the network.

## Ideas that didn't make it

- **An up or down prediction.** It would have looked impressive. It would also have been wrong.
- **Real prices on my Portfolio.** The price source is for personal use, so the public copy uses companies that don't exist.
- **The first logos.** A candle N, a sailboat and an anchor arrow. The one that stayed is an N and D with an arrow cut out, sitting on a boat. It is called NasDock, after all.

## Colours and look

| Colour | Code | Used for |
|---|---|---|
| Orange | `#FF9F1C` | Buttons and the boat |
| Soft amber | `#FFBF69` | Notes |
| White | `#FFFFFF` | Glass |
| Pale mint | `#CBF3F0` | Soft areas |
| Teal | `#2EC4B6` | Charts and outlines |

Clear glass that bends what's behind it. Green and red are saved for prices going up and down. Font: Manrope.

## Tools

- **Model:** Python, Keras, TensorFlow, pandas, NumPy
- **Prices:** yfinance
- **Page and game:** HTML, CSS, JavaScript
- **Tests:** pytest
- **AI assistant:** Claude Code

## Skills it took

Deep learning, Data analysis, Fair testing, Data visualisation, Interface design.

## Good to know

- It's a learning project, not investment advice. Please don't bet the rent on it.
- It only sees past prices. News and company results are a complete surprise to it.
- About 2 in 10 prices still end outside the range.

## Credits

- [yfinance](https://github.com/ranaroussi/yfinance)
- [TradingView chart widget](https://www.tradingview.com/widget/)

---

[See this page on my portfolio](https://believeinakshat.vercel.app/made/index.html#nasdock). It's written from `src/made/projects.json` in the Portfolio repo, so change it there.
