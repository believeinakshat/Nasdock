"""Interactive page: how far each stock could move in the three trading days after you check.

It only listens on this computer. New prices are fetched when you open the page after a market close.
The page is given percentages only, never prices. See nasdock.export for a copy that can be put on a website.
"""
import argparse
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock

import numpy as np
import pandas as pd

from nasdock.calendar import OPEN_DAYS, next_days
from nasdock.evaluate import LEVELS, RESULTS_PATH, levels, outcome_odds
from nasdock.model import CHOOSE_END, HORIZON, examples, load_model, predict
from nasdock.prices import LISTED, PRICES_PATH, download, last_finished_day, load

WEB = Path(__file__).parent / "web"
PAGES = {
    "/": ("index.html", "text/html"),
    "/style.css": ("style.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
    "/chart.js": ("chart.js", "text/javascript"),
    "/glass.js": ("glass.js", "text/javascript"),
    "/game.js": ("game.js", "text/javascript"),
    "/odds.js": ("odds.js", "text/javascript"),
    "/record.js": ("record.js", "text/javascript"),
    "/icon.svg": ("icon.svg", "image/svg+xml"),
}
RETRY_AFTER = 10 * 60


def build(prices: pd.DataFrame, results: dict, model=None, updated: bool = True, listed: pd.DataFrame = LISTED) -> dict[str, str]:
    """The page's data files as JSON, by name. Everything is a percentage or a date, so no prices are passed on.

    data.json has the latest range for every stock. record/AAPL.json has one stock's past checks: for each day, the
    width of the range, the chances of a rise or fall of more than 2%, and how far the price really moved.
    """
    stocks, files = {}, {}
    days = prices.index[prices.index > CHOOSE_END]
    for stock, way in results["sources"].items():
        if way is None or stock not in prices:
            continue
        inputs, table = examples(prices, stock)
        widths = results["average_multiple"] * table["usual"].to_numpy()
        if way == "network":
            widths = widths * predict(model, inputs)
        level = levels(table["stock"], widths)
        tested = (table["checked"] > CHOOSE_END).to_numpy()
        moves = np.log(table["later"] / table["close"])[tested].dropna()
        percent = lambda values: (np.expm1(values) * 100).round(2).tolist()
        odds = (outcome_odds(widths, results["outcomes"]["shape"]) * 100).round(1)
        info = listed.loc[stock]
        stocks[stock] = {"name": info["name"], "exchange": info["exchange"], "source": way, "level": LEVELS[level[-1]],
                         "up": percent(widths[-1]), "down": percent(-widths[-1]),
                         "typical": percent(widths[-1] * results["typical_share"]),
                         "odds": odds[-1].tolist(),
                         "usual": percent(results["usual_move"][stock]), "inside": results["stocks"][stock]["inside"]}
        files[f"record/{stock}.json"] = json.dumps(
            {"up": percent(widths[tested]), "down": percent(-widths[tested]), "moved": percent(moves),
             "rise": odds[tested, 0].tolist(), "fall": odds[tested, 2].tolist()}, separators=(",", ":"))
    shown = ("horizon", "from", "to", "page", "network_stocks", "new", "trained", "levels")
    outcomes = {name: results["outcomes"][name] for name in ("close", "test")}
    files["data.json"] = json.dumps({
        "checked": [str(d.date()) for d in days], "next": [str(d.date()) for d in next_days(prices.index[-1], HORIZON)],
        "updated": updated, "stocks": stocks, "results": {**{name: results[name] for name in shown}, "outcomes": outcomes}}, separators=(",", ":"))
    return files


class Data:
    """Keeps the page's data, and updates it once a newer market close is available."""

    def __init__(self) -> None:
        self.lock, self.tried, self.files = Lock(), 0.0, {}
        self.results = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
        self.model = load_model() if "network" in self.results["sources"].values() else None
        self.prices = load() if PRICES_PATH.exists() else download()

    def current(self) -> dict[str, str]:
        with self.lock:
            behind = len(pd.date_range(self.prices.index[-1] + OPEN_DAYS, last_finished_day(), freq=OPEN_DAYS)) > 0
            if behind and time.time() - self.tried > RETRY_AFTER:
                self.tried = time.time()
                try:
                    self.prices = download()
                    behind = False
                except Exception as problem:
                    print(f"Could not update prices, so the saved ones are shown. ({problem})", flush=True)
                self.files = {}
            if not self.files:
                self.files = build(self.prices, self.results, self.model, not behind)
            return self.files


class Handler(BaseHTTPRequestHandler):
    data: Data

    def do_GET(self) -> None:
        path = self.path.split("?")[0]
        if path in PAGES:
            name, kind = PAGES[path]
            self.reply((WEB / name).read_bytes(), kind)
        elif path.endswith(".json") and (text := self.data.current().get(path[1:])):
            self.reply(text.encode(), "application/json")
        else:
            self.send_error(404)

    def reply(self, body: bytes, kind: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args) -> None:
        """Keep the terminal quiet."""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8060)
    port = parser.parse_args().port
    print("Getting prices...", flush=True)
    Handler.data = Data()
    Handler.data.current()
    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        print(f"NasDock: http://127.0.0.1:{port} (Ctrl+C to stop)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
