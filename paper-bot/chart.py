"""모의매매 총자산 그래프. state.json 을 읽어 GitHub 요약용 Mermaid 또는 HTML 을 만든다."""
import html
import sys
import time
from pathlib import Path


def sample(history, limit):
    """처음과 끝을 남기고 고르게 limit 개 이하로 줄인다."""
    if len(history) <= limit:
        return history
    step = (len(history) - 1) / (limit - 1)
    return [history[round(i * step)] for i in range(limit)]


def bounds(values):
    pad = max((max(values) - min(values)) * 0.1, 1.0)
    return min(values) - pad, max(values) + pad


def mermaid(history):
    if len(history) < 2:
        return "그래프를 그릴 기록이 아직 없습니다."
    points = sample(history, 60)
    values = [v for _, v in points]
    low, high = bounds(values)
    minutes = (points[-1][0] - points[0][0]) / 60
    return "\n".join([
        "```mermaid",
        "xychart-beta",
        '    title "모의매매 총자산 (USD)"',
        f'    x-axis "경과 시간(분)" 0 --> {max(minutes, 1):.0f}',
        f'    y-axis "USD" {low:.0f} --> {high:.0f}',
        "    line [" + ", ".join(f"{v:.2f}" for v in values) + "]",
        "```",
    ])


def page(state, start_cash):
    history = state.get("history") or [[0, start_cash]]
    points = sample(history, 600)
    values = [v for _, v in points]
    low, high = bounds(values + [start_cash])
    total = values[-1]
    color = "#4ade80" if total >= start_cash else "#f87171"

    def y(v):
        return 200 - (v - low) / (high - low) * 200

    first, span = points[0][0], max(points[-1][0] - points[0][0], 1)
    line = " ".join(f"{(t - first) / span * 600:.1f},{y(v):.1f}" for t, v in points)
    rows = "".join(
        f"<tr><td>{time.strftime('%H:%M', time.gmtime(t['time']))}</td>"
        f"<td>{html.escape(str(t['symbol']))}</td><td>{html.escape(t['reason'])}</td>"
        f"<td style='color:{'#4ade80' if t['pnl'] > 0 else '#f87171'}'>{t['pnl']:+.2f}$</td></tr>"
        for t in reversed(state["trades"][-30:]))
    wins = sum(t["pnl"] > 0 for t in state["trades"])
    return f"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>모의매매 결과</title>
<style>
body{{margin:0;padding:20px;background:#0c0c0d;color:#eee;font-family:sans-serif}}
h1{{font-size:42px;margin:4px 0}} small{{color:#999}}
svg{{width:100%;height:220px;margin:16px 0;overflow:visible}}
table{{width:100%;border-collapse:collapse}} td{{padding:8px 4px;border-top:1px solid #222}}
</style></head><body>
<small>모의매매 (가상 자금, 실제 주문 없음)</small>
<h1>${total:,.2f}</h1>
<div style="color:{color}">{total - start_cash:+.2f}$ ({total / start_cash - 1:+.1%})</div>
<small>청산 {len(state['trades'])}건 · 이익 {wins}건 · 점선은 시작 금액 ${start_cash:.0f}</small>
<svg viewBox="0 0 600 200" preserveAspectRatio="none">
<line x1="0" x2="600" y1="{y(start_cash):.1f}" y2="{y(start_cash):.1f}" stroke="#555" stroke-dasharray="4" vector-effect="non-scaling-stroke"/>
<polyline points="{line}" fill="none" stroke="{color}" stroke-width="2" vector-effect="non-scaling-stroke"/>
</svg>
<table>{rows}</table>
</body></html>
"""


def main():
    import bot
    directory = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "data"
    print(mermaid(bot.load(directory, bot.CONFIG).get("history", [])))


if __name__ == "__main__":
    main()
