"""Train a few small networks and keep the one whose ranges score best on 2023 and 2024.

The final test dates, from 2025 on, are never used here. See nasdock.evaluate.
"""
import json
from pathlib import Path

import numpy as np

from nasdock.model import CHOOSE_END, HORIZON, MODEL_PATH, SHARE, TRAIN_END, WINDOW, all_examples, average_multiple, \
    predict, range_loss, size, split
from nasdock.prices import TRAINED, load

CHOICES_PATH = Path(__file__).parent.parent / "reports" / "choices.json"
SEEDS = (1, 2, 3)
SHAPES = ("dense", "convolution", "lstm")


def build(shape: str, multiple: float):
    from keras import Sequential, layers, ops, optimizers, regularizers

    def loss(actual, answer):
        gap = actual - multiple * ops.exp(answer)
        return ops.mean(ops.maximum(SHARE * gap, (SHARE - 1) * gap))

    inner = {
        "dense": [layers.Flatten(), layers.Dense(16, activation="relu", kernel_regularizer=regularizers.l2(1e-3))],
        "convolution": [layers.Conv1D(12, 5, activation="relu"), layers.AveragePooling1D(4), layers.Flatten()],
        "lstm": [layers.LSTM(16)],
    }[shape]
    # Starting at zero means the network begins as the 60-day average and has to earn any change.
    model = Sequential([layers.Input((WINDOW, 3)), *inner, layers.Dropout(0.2), layers.Dense(1, kernel_initializer="zeros")])
    model.compile(optimizer=optimizers.Adam(5e-4), loss=loss)
    return model


def score(table, multiple) -> float:
    """Average range score in percentage points. Lower is better."""
    return float(range_loss(size(table), multiple * table["usual"].to_numpy()).mean() * 100)


def main() -> None:
    import keras
    import tensorflow as tf

    tf.config.threading.set_intra_op_parallelism_threads(4)
    inputs, table = all_examples(load()[TRAINED])
    train, choose, _ = split(table)
    multiple = average_multiple(table[train])
    answers = (size(table) / table["usual"]).to_numpy("float32")
    held = table[choose]
    simple = score(held, multiple)
    print(f"{train.sum()} training examples, {choose.sum()} for choosing. 60-day average scores {simple:.4f}", flush=True)

    results, best = [], None
    for shape in SHAPES:
        for seed in SEEDS:
            keras.utils.set_random_seed(seed)
            model = build(shape, multiple)
            stop = keras.callbacks.EarlyStopping(patience=4, restore_best_weights=True)
            history = model.fit(inputs[train], answers[train], epochs=25, batch_size=256, verbose=0,
                                validation_data=(inputs[choose], answers[choose]), callbacks=[stop])
            mine = score(held, multiple * predict(model, inputs[choose]))
            results.append({"shape": shape, "seed": seed, "epochs": len(history.history["loss"]), "score": mine})
            print(f"{shape:12} seed {seed}: {mine:.4f}", flush=True)
            if best is None or mine < best[0]:
                best = mine, shape, seed, model
    MODEL_PATH.parent.mkdir(exist_ok=True)
    best[3].save(MODEL_PATH)
    CHOICES_PATH.parent.mkdir(exist_ok=True)
    CHOICES_PATH.write_text(json.dumps({
        "horizon": HORIZON, "share": SHARE, "trained_to": TRAIN_END, "chosen_to": CHOOSE_END,
        "training_examples": int(train.sum()), "average_multiple": multiple, "average_score": simple,
        "chosen": {"shape": best[1], "seed": best[2], "score": best[0]}, "tried": results}, indent=2) + "\n",
        encoding="utf-8", newline="\n")
    print(f"Kept {best[1]}, seed {best[2]}")


if __name__ == "__main__":
    main()
