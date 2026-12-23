import tempfile
import unittest
from pathlib import Path

import bot
import chart

CFG = bot.CONFIG
NOW = 1_000_000.0


def quote(**over):
    q = {"address": "A", "symbol": "AAA", "price": 1.0, "liquidity": 100_000.0,
         "volume_5m": 10_000.0, "change_5m": 10.0, "buys_5m": 20, "sells_5m": 5,
         "created_at": NOW - 3600}
    q.update(over)
    return q


def bought():
    state = bot.new_state(CFG)
    bot.step(state, {"A": quote()}, NOW, CFG)
    return state


class BotTest(unittest.TestCase):
    def test_buy_costs_money_immediately(self):
        state = bought()
        self.assertEqual(len(state["positions"]), 1)
        self.assertLess(bot.equity(state, CFG), CFG["start_cash"])

    def test_filters_reject(self):
        for bad in ({"liquidity": 100.0}, {"change_5m": 80.0}, {"sells_5m": 30},
                    {"created_at": NOW - 60}):
            state = bot.new_state(CFG)
            bot.step(state, {"A": quote(**bad)}, NOW, CFG)
            self.assertEqual(state["positions"], {}, bad)

    def test_stop_loss_fills_at_observed_price(self):
        state = bought()
        bot.step(state, {"A": quote(price=0.5)}, NOW + 15, CFG)
        self.assertEqual(state["trades"][0]["reason"], "손절")
        self.assertLess(state["trades"][0]["pnl"], -4)

    def test_take_profit_and_no_rebuy(self):
        state = bought()
        bot.step(state, {"A": quote(price=1.2)}, NOW + 15, CFG)
        self.assertGreater(state["trades"][0]["pnl"], 0)
        self.assertEqual(state["positions"], {})

    def test_time_limit(self):
        state = bought()
        bot.step(state, {"A": quote()}, NOW + CFG["max_hold_sec"], CFG)
        self.assertEqual(state["trades"][0]["reason"], "시간 초과")

    def test_vanished_token_is_total_loss(self):
        state = bought()
        for i in range(CFG["max_misses"]):
            bot.step(state, {}, NOW + i, CFG)
        self.assertEqual(state["trades"][0]["proceeds"], 0)

    def test_halt_after_drawdown(self):
        state = bot.new_state(CFG)
        state["cash"] = 90.0
        bot.step(state, {"A": quote()}, NOW, CFG)
        self.assertEqual(state["positions"], {})

    def test_save_and_load(self):
        state = bought()
        with tempfile.TemporaryDirectory() as d:
            bot.save(state, Path(d))
            self.assertEqual(bot.load(Path(d), CFG), state)

    def test_chart(self):
        history = [[i * 15, 125 - i / 100] for i in range(500)]
        self.assertEqual(len(chart.sample(history, 60)), 60)
        self.assertEqual(chart.sample(history, 60)[-1], history[-1])
        self.assertIn("xychart-beta", chart.mermaid(history, "t", 100, 130))
        self.assertNotIn("xychart", chart.mermaid([], "t", 100, 130))

    def test_variants_trade_independently(self):
        with tempfile.TemporaryDirectory() as d:
            states = bot.load_all(Path(d))
            bot.tick(states, {"A": quote(symbol="<b>")}, NOW, Path(d))
            self.assertEqual(states["base"]["positions"]["A"]["cost"], 10.15)
            self.assertEqual(states["big"]["positions"]["A"]["cost"], 25.15)
            self.assertEqual(states["safe"]["positions"], {})  # 생긴 지 1시간이라 제외
            bot.tick(states, {"A": quote(symbol="<b>", price=1.2)}, NOW + 15, Path(d))
            self.assertEqual(states["base"]["positions"], {})
            self.assertIn("A", states["wide"]["positions"])  # 30%까지 기다림
            self.assertEqual(bot.load_all(Path(d)), states)
            page = (Path(d) / "chart.html").read_text(encoding="utf-8")
            self.assertIn("&lt;b&gt;", page)
            self.assertNotIn("<b><", page)
            self.assertIn("|", chart.markdown(bot.compare(states), 125.0))

    def test_parse_pair_missing_field(self):
        self.assertIsNone(bot.parse_pair({"priceUsd": "1"}))


if __name__ == "__main__":
    unittest.main()
