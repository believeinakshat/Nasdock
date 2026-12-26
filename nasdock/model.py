"""Turn prices into examples, and the network's answers into likely ranges.

The question: starting from a day's closing price, how far will the price be from it three trading days later?
Direction is not predicted. A range is the distance the price should stay within 8 times out of 10.

The simple rival is the 60-day average: a fixed multiple of how much the stock usually moved over the last 60 days.
The network only adjusts that multiple. Nothing after the checked day is used.
"""
import os
from pathlib import Path

import numpy as np
import pandas as pd

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")

MODEL_PATH = Path(__file__).parent.parent / "models" / "nasdock.keras"
HORIZON = 3
SHARE = 0.8
WINDOW = 60
LONG = 250
TRAIN_END = "2022-12-31"
CHOOSE_END = "2024-12-31"


def examples(prices: pd.DataFrame, stock: str) -> tuple[np.ndarray, pd.DataFrame]:
    """Inputs, and a table with one row per checked day. The last three rows have no answer yet."""
    prices = prices[stock].dropna()
    close = prices.to_numpy(float)
    if len(close) < LONG + 1:
        raise ValueError(f"{stock} needs at least {LONG + 1} days of prices.")
    moves = np.diff(np.log(close))
    long_usual = np.lib.stride_tricks.sliding_window_view(moves, LONG).std(axis=1).clip(1e-6)
    windows = np.lib.stride_tricks.sliding_window_view(moves, WINDOW)[LONG - WINDOW:]
    usual = windows.std(axis=1).clip(1e-6)
    later = np.full(len(close), np.nan)
    later[:-HORIZON] = close[HORIZON:]
    ends = np.full(len(close), np.datetime64("NaT"), dtype="datetime64[ns]")
    ends[:-HORIZON] = prices.index[HORIZON:]
    table = pd.DataFrame({"stock": stock, "checked": prices.index[LONG:], "end": ends[LONG:],
                          "close": close[LONG:], "later": later[LONG:], "usual": usual})
    scaled = windows / usual[:, None]
    level = np.broadcast_to(np.log(usual / long_usual)[:, None], scaled.shape)
    return np.stack([scaled, np.abs(scaled), level], axis=-1).astype("float32"), table


def all_examples(prices: pd.DataFrame) -> tuple[np.ndarray, pd.DataFrame]:
    """Every example whose answer is known, for all stocks."""
    parts = [examples(prices, stock) for stock in prices]
    inputs, table = np.concatenate([p[0] for p in parts]), pd.concat([p[1] for p in parts], ignore_index=True)
    known = table["end"].notna().to_numpy()
    return inputs[known], table[known].reset_index(drop=True)


def split(table: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Training, choosing and final test rows. A row's checked day and answer must both fall inside its period."""
    train = table["end"] <= TRAIN_END
    choose = (table["checked"] > TRAIN_END) & (table["end"] <= CHOOSE_END)
    return train.to_numpy(), choose.to_numpy(), (table["checked"] > CHOOSE_END).to_numpy()


def size(table: pd.DataFrame) -> np.ndarray:
    """How far the price really moved in three days, either way."""
    return np.abs(np.log(table["later"] / table["close"])).to_numpy()


def average_multiple(table: pd.DataFrame) -> float:
    """The multiple of the 60-day average that held `SHARE` of these moves."""
    return float(np.quantile(size(table) / table["usual"], SHARE))


def range_loss(actual, predicted):
    """Punishes a move outside the range by how far it got, and a range that was wider than needed."""
    return np.maximum(SHARE * (actual - predicted), (SHARE - 1) * (actual - predicted))


def predict(model, inputs: np.ndarray) -> np.ndarray:
    """How much to widen or narrow the simple range. 1 means no change."""
    return np.exp(model.predict(inputs, batch_size=1024, verbose=0)[:, 0].astype(float))


def load_model(path: Path = MODEL_PATH):
    if not path.exists():
        raise FileNotFoundError("No trained model yet. Run 'python -m nasdock.train' first.")
    import keras

    return keras.saving.load_model(path, compile=False)
