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


def mermaid(history, title, low, high):
    if len(history) < 2:
        return "그래프를 그릴 기록이 아직 없습니다."
    points = sample(history, 60)
    minutes = (points[-1][0] - points[0][0]) / 60
    return "\n".join([
        "```mermaid",
        "xychart-beta",
        f'    title "{title}"',
        f'    x-axis "경과 시간(분)" 0 --> {max(minutes, 1):.0f}',
        f'    y-axis "USD" {low:.0f} --> {high:.0f}',
        "    line [" + ", ".join(f"{v:.2f}" for _, v in points) + "]",
        "```",
    ])


def scale(rows, start_cash):
    """규칙끼리 눈으로 비교할 수 있게 모두 같은 세로축을 쓴다."""
    return bounds([start_cash] + [v for r in rows for _, v in r["history"]])


def markdown(rows, start_cash):
    lines = ["| 규칙 | 총자산 | 수익률 | 청산 | 이익 |", "|---|---|---|---|---|"]
    lines += [f"| {r['name']} | ${r['equity']:.2f} | {r['equity'] / start_cash - 1:+.1%} "
              f"| {r['trades']}건 | {r['wins']}건 |" for r in rows]
    lines += ["", "청산이 규칙마다 수십 건은 되어야 비교에 의미가 있습니다.", ""]
    low, high = scale(rows, start_cash)
    lines += [mermaid(r["history"], r["name"], low, high) for r in rows]
    return "\n".join(lines)


def graph(history, start_cash, low, high):
    points = sample(history, 600) or [[0, start_cash]]

    def y(v):
        return 160 - (v - low) / (high - low) * 160

    first, span = points[0][0], max(points[-1][0] - points[0][0], 1)
    line = " ".join(f"{(t - first) / span * 600:.1f},{y(v):.1f}" for t, v in points)
    color = "#4ade80" if points[-1][1] >= start_cash else "#f87171"
    return f"""<svg viewBox="0 0 600 160" preserveAspectRatio="none">
<line x1="0" x2="600" y1="{y(start_cash):.1f}" y2="{y(start_cash):.1f}" stroke="#555" stroke-dasharray="4" vector-effect="non-scaling-stroke"/>
<polyline points="{line}" fill="none" stroke="{color}" stroke-width="2" vector-effect="non-scaling-stroke"/>
</svg>"""


def page(rows, start_cash):
    low, high = scale(rows, start_cash)
    sections = ""
    for r in rows:
        diff = r["equity"] - start_cash
        color = "#4ade80" if diff >= 0 else "#f87171"
        trades = "".join(
            f"<tr><td>{time.strftime('%H:%M', time.gmtime(t['time']))}</td>"
            f"<td>{html.escape(str(t['symbol']))}</td><td>{html.escape(t['reason'])}</td>"
            f"<td style='color:{'#4ade80' if t['pnl'] > 0 else '#f87171'}'>{t['pnl']:+.2f}$</td></tr>"
            for t in reversed(r["recent"]))
        sections += f"""<h2>{html.escape(r['name'])}</h2>
<b>${r['equity']:,.2f}</b> <span style="color:{color}">{diff:+.2f}$ ({diff / start_cash:+.1%})</span>
<small>· 청산 {r['trades']}건, 이익 {r['wins']}건</small>
{graph(r['history'], start_cash, low, high)}
<table>{trades}</table>"""
    return f"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>모의매매 규칙 비교</title>
<style>
body{{margin:0;padding:20px;background:#0c0c0d;color:#eee;font-family:sans-serif}}
h2{{margin:28px 0 6px;font-size:18px}} b{{font-size:30px}} small{{color:#999}}
svg{{width:100%;height:130px;margin:10px 0;overflow:visible}}
table{{width:100%;border-collapse:collapse;font-size:14px}} td{{padding:5px 4px;border-top:1px solid #222}}
</style></head><body>
<small>모의매매 (가상 자금, 실제 주문 없음) · 점선은 시작 금액 ${start_cash:.0f} · 시각은 UTC</small>
{sections}
</body></html>
"""


def main():
    import bot
    directory = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "data"
    print(markdown(bot.compare(bot.load_all(directory)), bot.CONFIG["start_cash"]))


if __name__ == "__main__":
    main()
