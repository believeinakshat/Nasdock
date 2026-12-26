"""Score the ranges on dates from 2025 on, which played no part in training or choosing.

These rules were set before looking at the results they decide:
  the network  is used only if it clearly beats the 60-day average on 2023 and 2024, and again here. "Clearly" means
               the whole 95% range for its advantage is above zero.
  each stock   gets the network's ranges only if, on 2023 and 2024, they beat the average and held the price between
               72% and 88% of the time. The final test never decides this.

  the chances  of a rise, a fall or staying close are shown only if they clearly beat both simple guesses on 2023 and
               2024, and again here.

Added after seeing that some stocks failed the second rule: those get the 60-day average instead, if its own ranges
held the price between 72% and 88% of the time in 2023 and 2024. Otherwise they are left out.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from nasdock.model import HORIZON, SHARE, all_examples, average_multiple, load_model, predict, range_loss, size, split
from nasdock.prices import TRAINED, load

RESULTS_PATH = Path(__file__).parent.parent / "reports" / "results.json"
YEAR = 252
LEVELS = ("usual", "jumpy")
HELD = (0.72, 0.88)
CLOSE = 0.02  # a move of up to 2% either way counts as staying close


def likely_advantage(gain_by_day: np.ndarray, tries: int = 4000, block: int = 10) -> list[float]:
    """95% range for the average gain. Resamples two weeks at a time, because nearby days overlap and move together."""
    rng = np.random.default_rng(0)
    days = len(gain_by_day)
    starts = rng.integers(0, days, (tries, int(np.ceil(days / block))))
    picked = (starts[..., None] + np.arange(block)).reshape(tries, -1)[:, :days] % days
    return np.percentile(gain_by_day[picked].mean(axis=1), [2.5, 97.5]).tolist()


def compare(table: pd.DataFrame, network: np.ndarray, average: np.ndarray) -> dict:
    """Scores for two sets of ranges, in percentage points. Lower scores are better."""
    actual = size(table)
    lost = {name: range_loss(actual, width) * 100 for name, width in (("network", network), ("average", average))}
    gain = pd.Series(lost["average"] - lost["network"]).groupby(table["checked"].to_numpy()).mean()
    result = {"checks": len(table), "days": int(table["checked"].nunique()),
              "advantage_range": likely_advantage(gain.to_numpy())}
    for name, width in (("network", network), ("average", average)):
        result[name] = {"score": float(lost[name].mean()), "inside": float((actual <= width).mean()),
                        "width": float(np.expm1(width).mean() * 100)}
    return result


def levels(stocks: pd.Series, widths: np.ndarray) -> np.ndarray:
    """1 if a range is in the widest third of the same stock's ranges over the year up to it, otherwise 0."""
    ranks = pd.Series(widths).groupby(stocks.to_numpy()).transform(
        lambda w: w.rolling(YEAR, min_periods=YEAR // 2).rank(pct=True))
    return (ranks > 2 / 3).to_numpy().astype(int)


def source(chosen: dict) -> str | None:
    """Where a stock's ranges come from: "network", "average", or None if neither was good enough in 2023 and 2024."""
    held = {name: HELD[0] <= chosen[name]["inside"] <= HELD[1] for name in ("network", "average")}
    if held["network"] and chosen["network"]["score"] < chosen["average"]["score"]:
        return "network"
    return "average" if held["average"] else None


def move(table: pd.DataFrame) -> np.ndarray:
    """How far the price moved in three days, with its direction."""
    return np.log(table["later"] / table["close"]).to_numpy()


def move_shape(moves: np.ndarray, width: np.ndarray) -> list[float]:
    """The spread of past moves, each measured in widths of its own range: 0%, 0.5%, 1% ... 100% of them were below."""
    return np.quantile(moves / width, np.linspace(0, 1, 201)).round(5).tolist()


def outcome_odds(width: np.ndarray, shape: list[float]) -> np.ndarray:
    """Chances of rising more than CLOSE, staying within it, and falling more than it. One row for each range."""
    below = lambda edge: np.interp(np.log1p(edge) / width, shape, np.linspace(0, 1, len(shape)))
    fall, rise = below(-CLOSE), 1 - below(CLOSE)
    return np.column_stack([rise, 1 - rise - fall, fall])


def outcome_scores(table: pd.DataFrame, moves: np.ndarray, odds: np.ndarray, before: np.ndarray, rows: np.ndarray) -> dict:
    """Compares the odds on `rows` with two simple guesses taken from `before`: the same odds for every stock, and each
    stock's own history. The error is the squared gap between the chances and what happened. Lower is better."""
    happened = np.column_stack([moves > np.log1p(CLOSE), np.abs(np.expm1(moves)) <= CLOSE, moves < np.log1p(-CLOSE)]).astype(float)
    own = pd.DataFrame(happened[before]).groupby(table["stock"].to_numpy()[before]).mean()
    error = lambda guess: ((guess - happened[rows]) ** 2).sum(axis=1)
    mine, days = error(odds[rows]), table["checked"].to_numpy()[rows]
    guesses = {"same_odds": happened[before].mean(axis=0), "own_history": own.loc[table["stock"].to_numpy()[rows]].to_numpy()}
    return {"checks": int(rows.sum()), "error": float(mine.mean()),
            "right": float((odds[rows].argmax(axis=1) == happened[rows].argmax(axis=1)).mean()),
            "said": odds[rows].mean(axis=0).tolist(), "happened": happened[rows].mean(axis=0).tolist(),
            **{name: {"error": float(error(guess).mean()),
                      "advantage_range": likely_advantage(pd.Series(error(guess) - mine).groupby(days).mean().to_numpy())}
               for name, guess in guesses.items()}}


def main() -> None:
    inputs, table = all_examples(load())
    train, choose, test = split(table)
    learned = table["stock"].isin(TRAINED).to_numpy()
    multiple = average_multiple(table[train & learned])
    average = multiple * table["usual"].to_numpy()
    network = average * predict(load_model(), inputs)
    part = lambda rows: compare(table[rows].reset_index(drop=True), network[rows], average[rows])

    rows_of = {stock: (table["stock"] == stock).to_numpy() for stock in table["stock"].unique()}
    sources = {stock: source(part(choose & rows)) for stock, rows in rows_of.items()}
    chosen, by_network = part(choose & learned), table["stock"].map(sources).eq("network").to_numpy()
    final = part(test & by_network)
    if not (chosen["advantage_range"][0] > 0 and final["advantage_range"][0] > 0):
        sources = {stock: way and "average" for stock, way in sources.items()}
        by_network[:] = False
    offered = table["stock"].map(sources).notna().to_numpy()
    width = np.where(by_network, network, average)
    page = lambda rows: compare(table[rows].reset_index(drop=True), width[rows], average[rows])["network"]

    actual = size(table)
    typical_share = float(np.median(actual[choose & offered] / width[choose & offered]))
    level = levels(table["stock"], width)
    usual_move = {s: float(np.median(actual[(train | choose) & rows])) for s, rows in rows_of.items() if sources[s]}
    moves = move(table)
    shape = move_shape(moves[train & offered], width[train & offered])
    odds = outcome_odds(width, shape)
    scores = lambda rows: outcome_scores(table, moves, odds, train & offered, rows)
    tested = table[test]
    results = {
        "horizon": HORIZON, "share": SHARE, "from": str(tested["checked"].min().date()), "to": str(tested["end"].max().date()),
        "average_multiple": multiple, "typical_share": typical_share, "usual_move": usual_move, "sources": sources,
        "page": {**page(test & offered), "checks": int((test & offered).sum())},
        "choosing": chosen, "network_stocks": final, "trained": part(test & learned), "new": part(test & ~learned), "everything": part(test),
        "outcomes": {"close": CLOSE * 100, "shape": shape, "choosing": scores(choose & offered), "test": scores(test & offered)},
        "levels": {name: {"checks": int((test & offered & (level == n)).sum()),
                          "moved": float(np.expm1(actual[test & offered & (level == n)]).mean() * 100)} for n, name in enumerate(LEVELS)},
        "stocks": {s: {**page(test & rows), "checks": int((test & rows).sum())} for s, rows in rows_of.items() if sources[s]},
    }
    RESULTS_PATH.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("Page:", results["page"])
    for name in ("network_stocks", "trained", "new", "everything"):
        r = results[name]
        print(f"{name:14} checks {r['checks']}  network {r['network']['score']:.3f} average {r['average']['score']:.3f}  "
              f"advantage {r['advantage_range'][0]:.3f} to {r['advantage_range'][1]:.3f}  inside {r['network']['inside']:.1%}")
    print(results["levels"])
    for name in ("choosing", "test"):
        print("Outcomes", name, results["outcomes"][name])
    for way in ("average", None):
        print(way or "left out", [stock for stock, chosen_way in sources.items() if chosen_way == way])


if __name__ == "__main__":
    main()
