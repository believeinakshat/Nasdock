"""Quick tests on made-up prices. No download needed."""
import json
from http.server import ThreadingHTTPServer
from threading import Thread
from urllib.error import HTTPError
from urllib.request import urlopen

import numpy as np
import pandas as pd
import pytest

import nasdock.app as app
from nasdock.calendar import next_days
from nasdock.evaluate import compare, levels, likely_advantage, move, move_shape, outcome_odds, \
    outcome_scores, source
from nasdock.export import export
from nasdock.model import HORIZON, LONG, all_examples, average_multiple, examples, load_model, predict, range_loss, \
    size, split
from nasdock.prices import LISTED, STOCKS, TRAINED, check, finished_days

FEW = ["AAPL", "NVDA", "BRK-B"]
RESULTS = {"average_multiple": 2.0, "typical_share": 0.5, "usual_move": dict.fromkeys(FEW, 0.02),
           "sources": {"AAPL": "average", "NVDA": "average", "BRK-B": None}, "stocks": dict.fromkeys(FEW, {"inside": 0.8}),
           **dict.fromkeys(("horizon", "from", "to", "page", "network_stocks", "new", "trained", "levels")),
           "outcomes": {"close": 2.0, "shape": np.linspace(-2, 2, 201).tolist(), "test": {}}}


@pytest.fixture
def prices():
    rng = np.random.default_rng(0)
    days = pd.bdate_range("2023-10-02", periods=420)
    return pd.DataFrame({s: 100 * np.exp(rng.normal(0, 0.02, 420).cumsum()) for s in FEW}, index=days)


def test_answer_is_three_trading_days_later(prices):
    inputs, table = examples(prices, "AAPL")
    assert len(inputs) == len(table) == len(prices) - LONG
    row = table.iloc[10]
    at = prices.index.get_loc(row["checked"])
    assert row["close"] == prices["AAPL"].iloc[at] and row["later"] == prices["AAPL"].iloc[at + 3]
    assert row["end"] == prices.index[at + 3]
    assert table["later"].isna().sum() == HORIZON and table["checked"].iloc[-1] == prices.index[-1]


def test_inputs_never_see_later_days(prices):
    before, table = examples(prices, "AAPL")
    changed = prices.copy()
    changed.iloc[350:] *= np.linspace(2, 5, 70)[:, None]
    after, _ = examples(changed, "AAPL")
    earlier = (table["checked"] < prices.index[350]).to_numpy()
    assert np.array_equal(before[earlier], after[earlier])
    assert not np.array_equal(before[~earlier], after[~earlier])


def test_periods_do_not_overlap():
    days = pd.bdate_range("2021-06-01", "2025-06-30")
    _, table = all_examples(pd.DataFrame({"AAPL": 100 + np.sin(np.arange(len(days)))}, index=days))
    train, choose, test = split(table)
    assert not (train & choose).any() and not (choose & test).any()
    assert table["end"][train].max() < table["checked"][choose].min()
    assert table["end"][choose].max() < table["checked"][test].min()


def test_too_little_history_is_refused(prices):
    with pytest.raises(ValueError, match="at least 251"):
        examples(prices.iloc[:LONG], "AAPL")


def test_average_range_holds_eight_in_ten(prices):
    _, table = all_examples(prices)
    width = average_multiple(table) * table["usual"].to_numpy()
    assert np.mean(size(table) <= width) == pytest.approx(0.8, abs=0.01)


def test_range_loss_is_lowest_at_the_right_width():
    moves = np.abs(np.random.default_rng(0).normal(0, 1, 20000))
    widths = np.linspace(0.5, 2.5, 81)
    best = widths[np.argmin([range_loss(moves, w).mean() for w in widths])]
    assert best == pytest.approx(np.quantile(moves, 0.8), abs=0.05)


def test_comparison_is_fair(prices):
    _, table = all_examples(prices)
    width = 2 * table["usual"].to_numpy()
    same = compare(table, width, width)
    assert same["network"] == same["average"] and same["advantage_range"] == [0, 0]
    better = compare(table, size(table), width)
    assert better["network"]["score"] == 0 and better["advantage_range"][0] > 0


def test_no_advantage_is_not_called_one():
    low, high = likely_advantage(np.random.default_rng(1).normal(0, 1, 500))
    assert low < 0 < high


def test_levels_compare_a_stock_with_itself():
    stocks = pd.Series(["CALM"] * 300 + ["WILD"] * 300)
    widths = np.concatenate([np.linspace(1, 2, 300), np.linspace(20, 10, 300)])
    result = levels(stocks, widths)
    assert result[299] == 1 and result[599] == 0


def test_market_calendar_skips_weekends_and_holidays():
    assert [str(d.date()) for d in next_days(pd.Timestamp("2026-12-24"), 3)] == ["2026-12-28", "2026-12-29", "2026-12-30"]
    assert str(next_days(pd.Timestamp("2026-04-02"), 1)[0].date()) == "2026-04-06"  # Good Friday


def test_todays_unfinished_price_is_dropped():
    prices = pd.DataFrame({"AAPL": [1.0, 2.0]}, index=pd.to_datetime(["2026-12-22", "2026-12-23"]))
    assert len(finished_days(prices, pd.Timestamp("2026-12-23 11:00", tz="America/New_York"))) == 1
    assert len(finished_days(prices, pd.Timestamp("2026-12-23 17:00", tz="America/New_York"))) == 2


def full(prices):
    return pd.concat({stock: prices["AAPL"] for stock in STOCKS}, axis=1)


def test_bad_downloads_are_refused(prices):
    with pytest.raises(ValueError, match="complete for only"):
        check(full(prices).drop(columns="AAPL"))
    with pytest.raises(ValueError, match="repeated"):
        check(full(pd.concat([prices, prices.iloc[-1:]])))


def test_only_complete_stocks_are_kept(prices):
    given = full(prices)
    given.iloc[100, given.columns.get_loc("KO")] = np.nan  # a missing day in the middle
    given.iloc[100, given.columns.get_loc("PG")] = 0
    given.iloc[:50, given.columns.get_loc("COIN")] = np.nan  # listed later, which is fine
    kept = check(given)
    assert set(STOCKS) - set(kept) == {"KO", "PG"}
    assert len(examples(kept, "COIN")[0]) == len(prices) - 50 - LONG


def test_stock_list_is_tidy():
    assert LISTED.index.is_unique and LISTED["name"].is_unique
    assert set(TRAINED) <= set(LISTED.index) and set(LISTED["exchange"]) <= {"NASDAQ", "NYSE", "AMEX"}


def test_each_stock_uses_the_better_range():
    way = lambda network, average: source({"network": dict(zip(("score", "inside"), network)),
                                           "average": dict(zip(("score", "inside"), average))})
    assert way((0.8, 0.80), (0.9, 0.80)) == "network"
    assert way((0.9, 0.80), (0.8, 0.80)) == "average"
    assert way((0.8, 0.95), (0.9, 0.80)) == "average"
    assert way((0.9, 0.80), (0.8, 0.60)) is None


def test_page_data_lines_up(prices):
    files = app.build(prices, RESULTS)
    assert set(files) == {"data.json", "record/AAPL.json", "record/NVDA.json"}
    data, record = json.loads(files["data.json"]), json.loads(files["record/AAPL.json"])
    tested = prices.index[prices.index > "2024-12-31"]
    assert data["checked"] == [str(d.date()) for d in tested]
    assert len(data["next"]) == HORIZON and data["next"][0] > data["checked"][-1]
    assert len(record["up"]) == len(record["down"]) == len(tested) and len(record["moved"]) == len(tested) - HORIZON
    at = prices.index.get_loc(tested[0])
    real = (prices["AAPL"].iloc[at + 3] / prices["AAPL"].iloc[at] - 1) * 100
    assert record["moved"][0] == pytest.approx(real, abs=0.006)
    rise, stay, fall = data["stocks"]["AAPL"]["odds"]
    assert rise + stay + fall == pytest.approx(100, abs=0.2) and (rise, fall) == (record["rise"][-1], record["fall"][-1])
    assert data["stocks"]["AAPL"]["up"] == record["up"][-1] > 0 > record["down"][-1] == data["stocks"]["AAPL"]["down"]


def test_outcome_odds_match_the_past(prices):
    """On the moves the odds were made from, each chance must equal how often that outcome happened."""
    _, table = all_examples(prices)
    table = table.dropna()
    moves, width = move(table), average_multiple(table) * table["usual"].to_numpy()
    same = np.full(len(moves), width.mean())
    odds = outcome_odds(same, move_shape(moves, same))
    real = np.expm1(moves)
    assert odds[0] == pytest.approx([(real > 0.02).mean(), (np.abs(real) <= 0.02).mean(), (real < -0.02).mean()], abs=0.006)
    odds = outcome_odds(np.array([0.01, 0.05, 0.2]), move_shape(moves, width))
    assert odds.sum(axis=1) == pytest.approx(1) and (odds >= 0).all()
    assert odds[0, 1] > odds[1, 1] > odds[2, 1]  # a wider range means less chance of staying close
    every = np.ones(len(moves), bool)
    scores = outcome_scores(table, moves, outcome_odds(width, move_shape(moves, width)), every, every)
    assert sum(scores["happened"]) == pytest.approx(1) and scores["same_odds"]["error"] > 0


def test_no_prices_reach_the_page(prices):
    """Ten times higher prices must give exactly the same page, so prices can't be read from it."""
    assert app.build(prices, RESULTS) == app.build(prices * 10, RESULTS)


def test_exported_site_is_complete(tmp_path, prices):
    (tmp_path / "record").mkdir()
    (tmp_path / "record" / "GONE.json").write_text("{}")
    files = app.build(prices, RESULTS)
    export(tmp_path, files)
    there = {str(p.relative_to(tmp_path)).replace("\\", "/") for p in tmp_path.rglob("*") if p.is_file()}
    assert there == {name for name, _ in app.PAGES.values()} | set(files)
    page = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert 'src="/' not in page and 'href="/' not in page  # works in any folder


def make_data(monkeypatch, tmp_path, prices, finished, download):
    path = tmp_path / "results.json"
    path.write_text(json.dumps(RESULTS))
    monkeypatch.setattr(app, "RESULTS_PATH", path)
    monkeypatch.setattr(app, "PRICES_PATH", path)
    monkeypatch.setattr(app, "load", lambda: prices)
    monkeypatch.setattr(app, "last_finished_day", lambda: finished)
    monkeypatch.setattr(app, "download", download)
    return app.Data()


def test_opening_the_page_fetches_a_newer_close(monkeypatch, tmp_path, prices):
    older = prices.iloc[:-1]
    data = make_data(monkeypatch, tmp_path, older, prices.index[-1], lambda: prices)
    page = json.loads(data.current()["data.json"])
    assert page["checked"][-1] == str(prices.index[-1].date()) and page["updated"]


def test_saved_prices_are_kept_when_offline(monkeypatch, tmp_path, prices):
    tries = []

    def offline():
        tries.append(1)
        raise OSError("offline")

    data = make_data(monkeypatch, tmp_path, prices.iloc[:-1], prices.index[-1], offline)
    page = json.loads(data.current()["data.json"])
    data.current()
    assert page["checked"][-1] == str(prices.index[-2].date()) and not page["updated"]
    assert len(tries) == 1


def test_missing_network_says_what_to_do(tmp_path):
    with pytest.raises(FileNotFoundError, match="nasdock.train"):
        load_model(tmp_path / "none.keras")


def test_kept_network_loads_and_answers(prices):
    inputs, _ = examples(prices, "AAPL")
    answers = predict(load_model(), inputs)
    assert answers.shape == (len(inputs),) and (answers > 0).all() and np.isfinite(answers).all()


def test_pages_are_served(monkeypatch, tmp_path, prices):
    app.Handler.data = make_data(monkeypatch, tmp_path, prices, prices.index[-1], None)
    with ThreadingHTTPServer(("127.0.0.1", 0), app.Handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"
        for path, (name, _) in app.PAGES.items():
            assert urlopen(base + path).read() == (app.WEB / name).read_bytes()
        assert set(json.loads(urlopen(base + "/data.json").read())["stocks"]) == {"AAPL", "NVDA"}
        assert "moved" in json.loads(urlopen(base + "/record/AAPL.json").read())
        with pytest.raises(HTTPError):
            urlopen(base + "/../README.md")
        server.shutdown()


def test_public_sample_has_no_real_stocks():
    """The copy shown on a public page may only hold invented companies."""
    from nasdock.prices import STOCKS
    from nasdock.sample import COMPANIES, sample

    files = sample()
    data = json.loads(files["data.json"])
    assert data["sample"] and len(data["stocks"]) == len(COMPANIES) >= 10
    assert not set(data["stocks"]) & set(STOCKS)
    assert not {stock["name"] for stock in data["stocks"].values()} & set(STOCKS.values())
    assert set(files) == {"data.json", *(f"record/{code}.json" for code in data["stocks"])}
    assert files == sample()
