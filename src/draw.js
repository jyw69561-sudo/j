// 그리기 도구 모음: 블록형 캐릭터, 하늘/동네 배경, 카메라, 비네팅, 플래시.
// 전역 상태 STATE.t(현재 시간)와 캔버스 컨텍스트 ctx를 사용합니다.

const STATE = { t: 0 };
let ctx = null;

function setContext(c) {
  ctx = c;
}

function rect(a, b, w, h, col) {
  ctx.fillStyle = col;
  ctx.fillRect(a, b, w, h);
}

// 결정적인 가짜 노이즈 (카메라 흔들림, 깜빡임에 사용)
function noise(s) {
  return Math.sin(s * 91.7) * Math.cos(s * 37.3);
}

function eyes(px, py, s, col, glow) {
  ctx.save();
  if (glow) {
    ctx.shadowColor = col;
    ctx.shadowBlur = 30 * s;
  }
  rect(px - 15 * s, py - 4 * s, 9 * s, 9 * s, col);
  rect(px + 6 * s, py - 4 * s, 9 * s, 9 * s, col);
  ctx.restore();
}

// 로블록스풍 블록 캐릭터. opts: { run, red, skin, leg, eye }
function person(px, py, s, col, opts = {}) {
  const t = STATE.t;
  const run = opts.run ? Math.sin(t * 22) * 14 * s : 0;
  const leg = opts.leg || '#2b3a67';
  rect(px - 20 * s, py - 45 * s, 18 * s, 45 * s, leg);
  rect(px + 2 * s, py - 45 * s, 18 * s, 45 * s, leg);
  rect(px - 27 * s, py - 100 * s, 54 * s, 58 * s, col);
  rect(px - 40 * s, py - 98 * s + run, 13 * s, 48 * s, col);
  rect(px + 27 * s, py - 98 * s - run, 13 * s, 48 * s, col);
  rect(px - 22 * s, py - 142 * s, 44 * s, 42 * s, opts.skin || '#e8c9a0');
  if (opts.red) eyes(px, py - 122 * s, s, CFG.RED, 1);
  else eyes(px, py - 122 * s, s, opts.eye || '#111', 0);
}

// 밤 하늘 + 집 실루엣 + 가로등
function sky() {
  const { W, H } = CFG;
  const g = ctx.createLinearGradient(0, 0, 0, H * 0.65);
  g.addColorStop(0, '#060818');
  g.addColorStop(1, '#1a2352');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, W, H);

  ctx.fillStyle = '#e8ecff';
  ctx.beginPath();
  ctx.arc(430, 120, 34, 0, 7);
  ctx.fill();

  for (let i = 0; i < 4; i++) {
    const hx = -30 + i * 150;
    const hy = 430 + (i % 2) * 30;
    rect(hx, hy, 130, 230 - (i % 2) * 30, '#0c1030');
    ctx.fillStyle = '#0a0d24';
    ctx.beginPath();
    ctx.moveTo(hx - 10, hy);
    ctx.lineTo(hx + 65, hy - 70);
    ctx.lineTo(hx + 140, hy);
    ctx.fill();
    if (i === 2 || noise(i) > 0.5) rect(hx + 30, hy + 60, 28, 36, '#d89b3a'); // 켜진 창문
  }

  rect(0, 660, W, H, '#0b1226');
  rect(0, 660, W, 50, '#10261a');

  const lg = ctx.createRadialGradient(90, 560, 5, 90, 600, 240);
  lg.addColorStop(0, 'rgba(255,170,60,.45)');
  lg.addColorStop(1, 'rgba(255,170,60,0)');
  ctx.fillStyle = lg;
  ctx.fillRect(0, 300, 330, 600);
  rect(86, 520, 6, 160, '#222');
  rect(70, 510, 40, 12, '#ffb347');
}

// 화면 가장자리를 어둡게
function vignette(a) {
  const { W, H } = CFG;
  const g = ctx.createRadialGradient(W / 2, H / 2, 150, W / 2, H / 2, 620);
  g.addColorStop(0, 'rgba(0,0,0,0)');
  g.addColorStop(1, 'rgba(0,0,0,' + a + ')');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, W, H);
}

// 카메라: 줌 z, 초점 (fx, fy), 회전 rot, 흔들림 sh. 호출 전후로 save/restore 하세요.
function camera(z, fx, fy, rot, sh) {
  const { W, H } = CFG;
  const t = STATE.t;
  ctx.translate(W / 2, H / 2);
  ctx.rotate(rot || 0);
  ctx.scale(z, z);
  ctx.translate(-fx + (sh ? noise(t * 40) * sh : 0), -fy + (sh ? noise(t * 53 + 9) * sh : 0));
}

// 화면 번쩍임. u: 경과 시간, len: 지속 시간
function flash(u, len, col) {
  if (u >= 0 && u < len) {
    ctx.fillStyle = col || '#fff';
    ctx.globalAlpha = 1 - u / len;
    ctx.fillRect(0, 0, CFG.W, CFG.H);
    ctx.globalAlpha = 1;
  }
}
