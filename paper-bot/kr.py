"""국내 주식 자동 돌파 모의매매. 주문은 내지 않고 가상으로만 기록한다.

day-trader-skill-kr 의 스캐너(시가 범위 돌파)와 토스증권 시세를 쓴다.
    python kr.py                 # 장중에 켜 두면 자동으로 돈다 (Ctrl+C 로 중단)
    python kr.py --report        # 오늘까지 결과
"""
import argparse
import datetime
import json
import os
import subprocess
import sys
import time
from pathlib import Path

CONFIG = {
    "start_cash": 5_000_000,
    "position_krw": 1_000_000,
    "max_positions": 3,
    "max_trades_per_day": 3,
    "max_daily_loss_krw": 150_000,
    "max_stop_pct": 0.015,    # 손절은 시가 범위 저가, 단 -1.5% 보다 멀지 않게
    "reward_risk": 2.0,
    "max_chase_pct": 1.0,     # 범위 고가보다 이만큼(%) 넘게 오른 건 추격하지 않음
    "max_signal_age_min": 10,
    "fee": 0.00015,
    "sell_tax": 0.002,
    "slippage": 0.001,
}
ENTRY_FROM, ENTRY_UNTIL = datetime.time(9, 20), datetime.time(14, 50)
FLAT_AT, CLOSE_AT = datetime.time(15, 15), datetime.time(15, 30)


def new_state(cfg):
    return {"cash": cfg["start_cash"], "positions": {}, "trades": [], "bought": {}}


def day_pnl(state, day):
    return sum(t["pnl"] for t in state["trades"] if t["date"] == day)


def signal_age(hit, now):
    at = datetime.datetime.combine(now.date(), datetime.datetime.strptime(hit["at"], "%H:%M").time())
    return (now - at).total_seconds() / 60


def buy(state, hits, now, cfg):
    events, day = [], now.date().isoformat()
    bought = state["bought"].setdefault(day, [])
    if not ENTRY_FROM <= now.time() < ENTRY_UNTIL:
        return events
    for hit in sorted(hits, key=lambda h: h["at"], reverse=True):
        symbol = hit["symbol"]
        if (len(state["positions"]) >= cfg["max_positions"] or len(bought) >= cfg["max_trades_per_day"]
                or day_pnl(state, day) <= -cfg["max_daily_loss_krw"]):
            break
        if (symbol in bought or symbol in state["positions"] or hit["pct_over"] > cfg["max_chase_pct"]
                or signal_age(hit, now) > cfg["max_signal_age_min"]):
            continue
        price = hit.get("last")
        # 신호 뒤에 다시 범위 안으로 내려왔거나 너무 올라갔으면 사지 않는다.
        if not price or price <= hit["or_high"] or price > hit["or_high"] * (1 + cfg["max_chase_pct"] / 100):
            continue
        fill = price * (1 + cfg["slippage"])
        qty = int(min(cfg["position_krw"], state["cash"]) // (fill * (1 + cfg["fee"])))
        if qty < 1:
            continue
        stop = max(hit["or_low"], price * (1 - cfg["max_stop_pct"]))
        cost = qty * fill * (1 + cfg["fee"])
        state["cash"] -= cost
        bought.append(symbol)
        state["positions"][symbol] = {
            "name": hit.get("name") or symbol, "qty": qty, "cost": cost, "stop": stop,
            "target": price + (price - stop) * cfg["reward_risk"], "last": price, "date": day}
        events.append(f"매수 {state['positions'][symbol]['name']} {qty}주 @ {price:,.0f} "
                      f"(손절 {stop:,.0f}, 목표 {price + (price - stop) * cfg['reward_risk']:,.0f})")
    return events


def sell(state, prices, now, cfg):
    events = []
    for symbol, pos in list(state["positions"].items()):
        price = prices.get(symbol)
        if price:
            pos["last"] = price
        overdue = pos["date"] != now.date().isoformat() or now.time() >= FLAT_AT
        if overdue:
            reason = "시간 정리"
        elif price and price <= pos["stop"]:
            reason = "손절"
        elif price and price >= pos["target"]:
            reason = "익절"
        else:
            continue
        proceeds = pos["qty"] * pos["last"] * (1 - cfg["slippage"]) * (1 - cfg["fee"] - cfg["sell_tax"])
        del state["positions"][symbol]
        state["cash"] += proceeds
        pnl = round(proceeds - pos["cost"])
        state["trades"].append({"date": now.date().isoformat(), "time": now.strftime("%H:%M:%S"),
                                "symbol": symbol, "name": pos["name"], "pnl": pnl, "reason": reason})
        events.append(f"매도 {pos['name']} {pnl:+,}원 ({reason})")
    return events


def report(state, cfg):
    held = sum(p["qty"] * p["last"] for p in state["positions"].values())
    total = state["cash"] + held
    wins = sum(t["pnl"] > 0 for t in state["trades"])
    return (f"총자산 {total:,.0f}원 ({total / cfg['start_cash'] - 1:+.2%}) | 보유 {len(state['positions'])} | "
            f"청산 {len(state['trades'])}건, 이익 {wins}건")


def scan(skill):
    """스킬의 스캐너를 그대로 돌려 돌파 종목을 받는다."""
    res = subprocess.run(
        [sys.executable, str(skill / "trader-kr-scanner" / "scan.py"), "orb", "--json", "--no-write"],
        cwd=skill, capture_output=True, encoding="utf-8", errors="replace",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=600)
    try:
        return json.loads(res.stdout[res.stdout.index("{"):])["hits"]
    except (ValueError, KeyError):
        lines = (res.stderr or res.stdout).strip().splitlines()
        print("스캔 실패:", lines[-1] if lines else f"종료 코드 {res.returncode}", flush=True)
        return []


def log(path, line):
    """신호와 거래를 일어난 순서대로 파일에도 남긴다."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def save(state, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def main():
    parser = argparse.ArgumentParser(description="국내 주식 자동 돌파 모의매매 (주문 없음)")
    parser.add_argument("--skill", type=Path, default=Path.home() / "day-trader-skill-kr")
    parser.add_argument("--data", type=Path, default=Path(__file__).resolve().parent / "data-kr" / "state.json")
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    cfg = CONFIG
    state = json.loads(args.data.read_text(encoding="utf-8")) if args.data.exists() else new_state(cfg)
    if args.report:
        for t in state["trades"][-20:]:
            print(t["date"], t["time"], t["name"], f"{t['pnl']:+,}원", t["reason"])
        print(report(state, cfg))
        return
    if not (args.skill / "krcommon" / "toss.py").exists():
        sys.exit(f"스킬 폴더를 찾지 못했습니다: {args.skill} (--skill 로 지정)")
    events_log, stop_file = args.data.parent / "events.log", args.data.parent / "STOP"
    sys.path.insert(0, str(args.skill))
    from krcommon import krx, toss
    client = toss.Client()

    def last_prices(symbols):
        return {q["symbol"]: float(q["lastPrice"]) for q in client.prices(sorted(symbols))} if symbols else {}

    print("자동 돌파 모의매매를 시작합니다. 실제 주문은 내지 않습니다. Ctrl+C 로 중단.", flush=True)
    next_scan = 0.0
    try:
        while True:
            now = krx.kst_now()
            if now.weekday() >= 5 or now.time() >= CLOSE_AT:
                for event in sell(state, {}, now, cfg):  # 남은 보유분은 마지막 가격으로 정리
                    print(event)
                    log(events_log, f"{now:%Y-%m-%d %H:%M:%S} {event}")
                save(state, args.data)
                print("장이 끝났습니다.", report(state, cfg))
                return
            try:
                events = []
                if now.time() >= datetime.time(9, 0):
                    events = sell(state, last_prices(state["positions"]), now, cfg)
                if ENTRY_FROM <= now.time() < ENTRY_UNTIL and time.time() >= next_scan:
                    print(now.strftime("%H:%M"), "돌파 종목 찾는 중...", flush=True)
                    next_scan = time.time() + 300
                    hits = scan(args.skill)
                    prices = last_prices([h["symbol"] for h in hits])
                    for hit in hits:
                        hit["last"] = prices.get(hit["symbol"])
                    for hit in hits:
                        if signal_age(hit, now) <= cfg["max_signal_age_min"]:
                            log(events_log, f"{now:%Y-%m-%d %H:%M:%S} 신호 {hit.get('name') or hit['symbol']} "
                                            f"{hit['at']} 범위 고가 대비 {hit['pct_over']:+}%")
                    # STOP 파일이 있으면 새로 사지 않는다. 파는 것은 계속한다.
                    if stop_file.exists():
                        print("STOP 파일이 있어 새 매수를 쉽니다.", flush=True)
                    else:
                        events += buy(state, hits, krx.kst_now(), cfg)
                for event in events:
                    print(now.strftime("%H:%M:%S"), event, flush=True)
                    log(events_log, f"{now:%Y-%m-%d %H:%M:%S} {event}")
                if events:
                    print(report(state, cfg), flush=True)
                save(state, args.data)
            except (toss.TossError, OSError, subprocess.TimeoutExpired) as error:
                print("시세 조회 실패, 다시 시도:", error, flush=True)
            time.sleep(10)
    except KeyboardInterrupt:
        save(state, args.data)
        print(report(state, cfg))


if __name__ == "__main__":
    main()
