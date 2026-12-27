"""Write a copy of the whole page that uses invented companies, so it can be shown on a public website.

The prices are simulated, so no provider's data is passed on. The ranges and chances come from the real model.
Run `python -m nasdock.sample ../Portfolio/public/nasdock` to update the portfolio. index.html?card is the game alone.
"""
import argparse
import html
import json
from pathlib import Path

import numpy as np
import pandas as pd

from nasdock.app import build
from nasdock.calendar import OPEN_DAYS
from nasdock.evaluate import RESULTS_PATH
from nasdock.export import export
from nasdock.model import HORIZON, load_model

HOME_MARK = "<!-- home -->"
PORTFOLIO = 'href="https://believeinakshat.vercel.app/"'  # on the logo
MADE = 'href="https://believeinakshat.vercel.app/made/'  # on the light bulb
REAL, INVENTED = "Pick one of 100 well-known US stocks and see", "Pick a made-up company and see"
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
    data = json.loads(files["data.json"])
    for code in codes:
        data["stocks"][code]["inside"] = inside(json.loads(files[f"record/{code}.json"]))
    files["data.json"] = json.dumps({**data, "sample": True}, separators=(",", ":"))
    return files


def inside(record: dict) -> float:
    """How often the simulated price ended inside its range."""
    held = [down <= moved <= up for up, down, moved in zip(record["up"], record["down"], record["moved"])]
    return round(sum(held) / len(held), 4)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="where to write the copy")
    parser.add_argument("--home", default="/#project-nasdock", help="where the 'Back to portfolio' link goes")
    args = parser.parse_args()
    folder = args.folder
    count = export(folder, sample())
    page = folder / "index.html"
    text = page.read_text(encoding="utf-8")
    for old, new in ((HOME_MARK, f'<p class="home"><a href="{html.escape(args.home)}">Back to portfolio</a></p>'),
                     (PORTFOLIO, f'href="{html.escape(args.home)}"'),
                     (MADE, 'href="/made/'), (REAL, INVENTED)):
        if old not in text:
            raise ValueError(f"index.html no longer contains: {old}")
        text = text.replace(old, new, 1)
    page.write_text(text, encoding="utf-8", newline="\n")
    print(f"Wrote {count} files to {folder}")


if __name__ == "__main__":
    main()
