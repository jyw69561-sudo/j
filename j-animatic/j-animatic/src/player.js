// 재생 루프와 UI 연결. 맨 마지막에 로드됩니다.

const canvas = document.getElementById('c');
const playBtn = document.getElementById('b');
const progress = document.getElementById('p');
const timeLabel = document.getElementById('tm');

canvas.width = CFG.W;
canvas.height = CFG.H;
setContext(canvas.getContext('2d'));

let playing = false;
let lastTs = 0;
let hitIndex = 0;
let spokenIndex = -1;

function renderFrame() {
  const t = STATE.t;
  ctx.clearRect(0, 0, CFG.W, CFG.H);
  drawScene(t);
  drawCaption(t);
  if (t < 26) {
    // 필름 입자 노이즈
    ctx.fillStyle = 'rgba(255,255,255,.04)';
    for (let i = 0; i < 40; i++) ctx.fillRect(Math.random() * CFG.W, Math.random() * CFG.H, 2, 2);
  }
  progress.style.width = (t / CFG.DURATION) * 100 + '%';
  const s = Math.floor(t);
  timeLabel.textContent = '0:' + String(s).padStart(2, '0') + ' / 0:' + CFG.DURATION;
}

function tick(now) {
  if (!playing) return;
  STATE.t += (now - lastTs) / 1000;
  lastTs = now;

  if (STATE.t >= CFG.DURATION) {
    STATE.t = CFG.DURATION;
    playing = false;
    playBtn.textContent = '↻ 다시 재생';
    stopAudio();
  }

  while (hitIndex < HITS.length && STATE.t >= HITS[hitIndex]) {
    hitSound(HITS[hitIndex] >= HIT_HIGH_AFTER);
    hitIndex++;
  }

  const ci = CAPTIONS.findIndex(([a, e]) => STATE.t >= a && STATE.t < e);
  if (ci >= 0 && ci !== spokenIndex) {
    spokenIndex = ci;
    speak(CAPTIONS[ci][2]);
  }

  renderFrame();
  if (playing) requestAnimationFrame(tick);
}

playBtn.onclick = () => {
  if (playing) {
    playing = false;
    playBtn.textContent = '▶ 재생';
    stopAudio();
    stopSpeech();
    return;
  }
  if (STATE.t >= CFG.DURATION) {
    STATE.t = 0;
    hitIndex = 0;
    spokenIndex = -1;
  }
  startAudio();
  playing = true;
  lastTs = performance.now();
  playBtn.textContent = '❚❚ 일시정지';
  requestAnimationFrame(tick);
};

// 폰트 로드 후 첫 프레임 표시
(document.fonts && document.fonts.load('28px Bungee') || Promise.resolve()).finally(renderFrame);
