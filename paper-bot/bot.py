"""솔라나 밈코인 모의매매 봇. 지갑도 실제 주문도 없고, 시세를 읽기만 한다."""
import argparse
import csv
import json
import os
import time
import urllib.request
from pathlib import Path

import chart

API = "https://api.dexscreener.com"

CONFIG = {
    "start_cash": 125.0,
    "position_usd": 10.0,
    "max_positions": 5,
    "stop_loss": -0.06,
    "take_profit": 0.12,
    "max_hold_sec": 30 * 60,
    "halt_drawdown": -0.20,       # 총자산이 시작 대비 이만큼 줄면 신규 매수 중단
    "swap_fee": 0.01,             # 매수/매도 각각
    "network_fee_usd": 0.15,      # 매수/매도 각각
    "base_slippage": 0.01,
    "min_liquidity_usd": 20_000,
    "min_volume_5m_usd": 5_000,
    "min_change_5m": 3.0,         # %
    "max_change_5m": 25.0,        # %
    "min_age_sec": 30 * 60,
    "max_misses": 5,              # 연속으로 시세가 사라지면 0원 처리
}


def get_json(path):
    req = urllib.request.Request(API + path, headers={"User-Agent": "paper-bot"})
    with urllib.request.urlopen(req, timeout=15) as res:
        return json.load(res)


def parse_pair(pair):
    """DexScreener pair 객체에서 필요한 값만 꺼낸다. 값이 없으면 None."""
    try:
        return {
            "address": pair["baseToken"]["address"],
            "symbol": pair["baseToken"]["symbol"],
            "price": float(pair["priceUsd"]),
            "liquidity": float(pair["liquidity"]["usd"]),
            "volume_5m": float(pair["volume"]["m5"]),
            "change_5m": float(pair["priceChange"]["m5"]),
            "buys_5m": int(pair["txns"]["m5"]["buys"]),
            "sells_5m": int(pair["txns"]["m5"]["sells"]),
            "created_at": pair["pairCreatedAt"] / 1000,
        }
    except (KeyError, TypeError, ValueError):
        return None


def fetch_quotes(addresses):
    """토큰별로 유동성이 가장 큰 풀의 시세를 돌려준다."""
    quotes = {}
    addresses = list(addresses)
    for i in range(0, len(addresses), 30):
        for raw in get_json("/tokens/v1/solana/" + ",".join(addresses[i:i + 30])):
            q = parse_pair(raw)
            if q and q["price"] > 0:
                best = quotes.get(q["address"])
                if not best or q["liquidity"] > best["liquidity"]:
                    quotes[q["address"]] = q
    return quotes


def fetch_candidates():
    addresses = []
    for path in ("/token-profiles/latest/v1", "/token-boosts/latest/v1"):
        for item in get_json(path):
            if item.get("chainId") == "solana" and item["tokenAddress"] not in addresses:
                addresses.append(item["tokenAddress"])
    return addresses


def wants_to_buy(q, now, cfg):
    return (q["liquidity"] >= cfg["min_liquidity_usd"]
            and q["volume_5m"] >= cfg["min_volume_5m_usd"]
            and cfg["min_change_5m"] <= q["change_5m"] <= cfg["max_change_5m"]
            and q["buys_5m"] > q["sells_5m"]
            and now - q["created_at"] >= cfg["min_age_sec"])


def slippage(usd, liquidity, cfg):
    # 풀의 한쪽(유동성의 절반)에 비해 주문이 클수록 불리하게 체결된다.
    return min(1.0, cfg["base_slippage"] + usd / max(liquidity / 2, 1.0))


def sell_value(pos, price, liquidity, cfg):
    gross = pos["qty"] * price
    net = gross * (1 - slippage(gross, liquidity, cfg)) * (1 - cfg["swap_fee"])
    return max(0.0, net - cfg["network_fee_usd"])


def new_state(cfg):
    return {"cash": cfg["start_cash"], "positions": {}, "traded": [], "trades": []}


def equity(state, cfg):
    return state["cash"] + sum(sell_value(p, p["last_price"], p["last_liquidity"], cfg)
                               for p in state["positions"].values())


def close(state, address, proceeds, reason, now):
    pos = state["positions"].pop(address)
    state["cash"] += proceeds
    trade = {"time": int(now), "symbol": pos["symbol"], "address": address,
             "cost": round(pos["cost"], 4), "proceeds": round(proceeds, 4),
             "pnl": round(proceeds - pos["cost"], 4), "reason": reason}
    state["trades"].append(trade)
    return trade


def step(state, quotes, now, cfg):
    """한 번의 판단. 새로 생긴 사건(문자열)을 돌려준다."""
    events = []
    for address, pos in list(state["positions"].items()):
        q = quotes.get(address)
        if q is None:
            pos["misses"] += 1
            if pos["misses"] >= cfg["max_misses"]:
                t = close(state, address, 0.0, "시세 사라짐", now)
                events.append(f"손실 {t['symbol']} {t['pnl']:+.2f}$ (시세 사라짐)")
            continue
        pos.update(misses=0, last_price=q["price"], last_liquidity=q["liquidity"])
        change = q["price"] / pos["entry_price"] - 1
        if change <= cfg["stop_loss"]:
            reason = "손절"
        elif change >= cfg["take_profit"]:
            reason = "익절"
        elif now - pos["opened_at"] >= cfg["max_hold_sec"]:
            reason = "시간 초과"
        else:
            continue
        # 손절선이 아니라 지금 보이는 가격으로 체결한다. 급락하면 -6%보다 더 잃는다.
        proceeds = sell_value(pos, q["price"], q["liquidity"], cfg)
        t = close(state, address, proceeds, reason, now)
        events.append(f"매도 {t['symbol']} {t['pnl']:+.2f}$ ({reason})")

    if equity(state, cfg) <= cfg["start_cash"] * (1 + cfg["halt_drawdown"]):
        return events

    size = cfg["position_usd"]
    for address, q in quotes.items():
        if len(state["positions"]) >= cfg["max_positions"]:
            break
        if state["cash"] < size + cfg["network_fee_usd"]:
            break
        if address in state["traded"] or not wants_to_buy(q, now, cfg):
            continue
        fill = q["price"] * (1 + slippage(size, q["liquidity"], cfg))
        cost = size + cfg["network_fee_usd"]
        state["cash"] -= cost
        state["traded"].append(address)
        state["positions"][address] = {
            "symbol": q["symbol"], "qty": size * (1 - cfg["swap_fee"]) / fill,
            "entry_price": q["price"], "cost": cost, "opened_at": now,
            "last_price": q["price"], "last_liquidity": q["liquidity"], "misses": 0}
        events.append(f"매수 {q['symbol']} {size:.0f}$ @ {q['price']:.8g}")
    return events


def report(state, cfg):
    trades = state["trades"]
    wins = sum(t["pnl"] > 0 for t in trades)
    total = equity(state, cfg)
    rate = f"{wins / len(trades):.0%}" if trades else "-"
    return (f"총자산 ${total:.2f} ({total / cfg['start_cash'] - 1:+.1%}) | "
            f"현금 ${state['cash']:.2f} | 보유 {len(state['positions'])} | "
            f"청산 {len(trades)}건, 승률 {rate}, "
            f"실현손익 {sum(t['pnl'] for t in trades):+.2f}$")


def save(state, directory):
    directory.mkdir(parents=True, exist_ok=True)
    tmp = directory / "state.json.tmp"
    tmp.write_text(json.dumps(state, ensure_ascii=False))
    os.replace(tmp, directory / "state.json")
    (directory / "chart.html").write_text(chart.page(state, CONFIG["start_cash"]), encoding="utf-8")
    if state["trades"]:
        with open(directory / "trades.csv", "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=state["trades"][0].keys())
            writer.writeheader()
            writer.writerows(state["trades"])


def load(directory, cfg):
    path = directory / "state.json"
    return json.loads(path.read_text()) if path.exists() else new_state(cfg)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interval", type=float, default=15, help="시세 확인 간격(초)")
    parser.add_argument("--hours", type=float, default=9, help="실행 시간")
    parser.add_argument("--data", type=Path, default=Path(__file__).parent / "data")
    parser.add_argument("--report", action="store_true", help="지금까지의 결과만 출력")
    args = parser.parse_args()

    state = load(args.data, CONFIG)
    if args.report:
        print(report(state, CONFIG))
        return

    end = time.time() + args.hours * 3600
    try:
        while time.time() < end:
            try:
                held = list(state["positions"])
                addresses = held + [a for a in fetch_candidates() if a not in held]
                quotes = fetch_quotes(addresses)
            except (OSError, ValueError) as error:
                # 통신 실패는 '시세 사라짐'으로 세지 않는다.
                print(f"시세 조회 실패, 다시 시도: {error}", flush=True)
            else:
                for event in step(state, quotes, time.time(), CONFIG):
                    print(time.strftime("%H:%M:%S"), event, flush=True)
                state.setdefault("history", []).append(
                    [int(time.time()), round(equity(state, CONFIG), 2)])
                save(state, args.data)
                print(time.strftime("%H:%M:%S"), report(state, CONFIG), flush=True)
            time.sleep(args.interval)
    except KeyboardInterrupt:
        pass
    print(report(state, CONFIG))


if __name__ == "__main__":
    main()
