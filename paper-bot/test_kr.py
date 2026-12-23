import datetime
import unittest

import kr

NOW = datetime.datetime(2026, 12, 24, 10, 0)
CFG = kr.CONFIG


def hit(**over):
    h = {"symbol": "005930", "name": "삼성전자", "at": "09:55", "pct_over": 0.3,
         "or_high": 100_000, "or_low": 99_000, "last": 100_300}
    h.update(over)
    return h


class KrTest(unittest.TestCase):
    def test_buy_then_stop_and_target(self):
        for price, reason in ((98_000, "손절"), (105_000, "익절")):
            state = kr.new_state(CFG)
            self.assertEqual(len(kr.buy(state, [hit()], NOW, CFG)), 1)
            kr.sell(state, {"005930": price}, NOW, CFG)
            self.assertEqual(state["trades"][0]["reason"], reason)
            self.assertEqual(state["positions"], {})

    def test_rejects_late_chased_or_fallen(self):
        for bad in (hit(at="09:30"), hit(pct_over=2.0), hit(last=99_900), hit(last=102_000), hit(last=None)):
            state = kr.new_state(CFG)
            self.assertEqual(kr.buy(state, [bad], NOW, CFG), [], bad)

    def test_time_exit_and_no_rebuy(self):
        state = kr.new_state(CFG)
        kr.buy(state, [hit()], NOW, CFG)
        kr.sell(state, {}, NOW.replace(hour=15, minute=15), CFG)
        self.assertEqual(state["trades"][0]["reason"], "시간 정리")
        self.assertEqual(kr.buy(state, [hit()], NOW, CFG), [])

    def test_daily_limit(self):
        state = kr.new_state(CFG)
        hits = [hit(symbol=str(i)) for i in range(5)]
        self.assertEqual(len(kr.buy(state, hits, NOW, CFG)), 3)


if __name__ == "__main__":
    unittest.main()
