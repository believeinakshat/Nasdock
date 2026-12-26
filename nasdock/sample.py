"""Write a small copy of the game that uses invented companies, so it can be shown on a public page.

The prices are simulated, so no provider's data is passed on. The ranges and chances come from the real model.
Run `python -m nasdock.sample ../Portfolio/public/nasdock` to update the card on the portfolio.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from nasdock.app import build
from nasdock.calendar import OPEN_DAYS
from nasdock.evaluate import RESULTS_PATH
from nasdock.export import export
from nasdock.model import HORIZON, load_model

SEED, FIRST, LAST = 7, "2023-06-01", "2026-12-24"
# Each invented company and the size of its normal daily move.
COMPANIES = {
    "Quietwater Utilities": .011, "Fernwick Foods": .013, "Marrowstone Bank": .016, "Copperkettle Coffee": .018,
    "Saltmarsh Shipping": .021, "Thistledown Airlines": .024, "Hollowhill Energy": .023, "Lanternfish Media": .027,
    "Paperkite Software": .026, "Bluepine Robotics": .032, "Nimbleoak Biotech": .037, "Moonbarge Motors": .040,
}


def simulate(daily: float, days: int, rng: np.random.Generator) -> np.ndarray:
    """Prices with calm and jumpy spells and the odd big day, as real ones have."""
    spell, moves = 0.0, np.empty(days)
    for i in range(days):
        spell = .97 * spell + .09 * rng.standard_normal()
        moves[i] = .0004 + daily * np.exp(spell - .07) * rng.standard_t(5) / np.sqrt(5 / 3)
    return 100 * np.exp(np.cumsum(moves))


def sample() -> dict[str, str]:
    rng = np.random.default_rng(SEED)
    days = pd.date_range(FIRST, LAST, freq=OPEN_DAYS)
    codes = [f"SAMPLE{i}" for i in range(1, len(COMPANIES) + 1)]
    prices = pd.DataFrame({code: simulate(daily, len(days), rng) for code, daily in zip(codes, COMPANIES.values())}, index=days)
    listed = pd.DataFrame({"name": list(COMPANIES), "exchange": ""}, index=codes)
    usual = np.log(prices).diff(HORIZON).abs().median()
    results = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
    results |= {"sources": dict.fromkeys(codes, "network"), "usual_move": usual.to_dict(),
                "stocks": dict.fromkeys(codes, {"inside": None})}
    files = build(prices, results, load_model(), listed=listed)
    files["data.json"] = json.dumps({**json.loads(files["data.json"]), "sample": True}, separators=(",", ":"))
    return files


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="where to write the card")
    folder = parser.parse_args().folder
    count = export(folder, sample())
    page = folder / "index.html"
    # This class shows the game alone, so nobody can mistake the invented companies for a real forecast.
    page.write_text(page.read_text(encoding="utf-8").replace('<html lang="en">', '<html lang="en" class="in-card">'), encoding="utf-8", newline="\n")
    print(f"Wrote {count} files to {folder}")


if __name__ == "__main__":
    main()
