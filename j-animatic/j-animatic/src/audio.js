// 소리: 배경 드론, 쿵 효과음, 한국어 내레이션(브라우저 음성합성).
// 브라우저 정책상 재생 버튼을 누른 뒤에만 시작할 수 있습니다.

let audioCtx = null;
let drone1 = null;
let drone2 = null;

function startAudio() {
  try {
    audioCtx = audioCtx || new (window.AudioContext || window.webkitAudioContext)();
    if (audioCtx.state !== 'running') audioCtx.resume();

    const filter = audioCtx.createBiquadFilter();
    filter.type = 'lowpass';
    filter.frequency.value = 700;
    const gain = audioCtx.createGain();
    gain.gain.value = 0.16;
    filter.connect(gain).connect(audioCtx.destination);

    drone1 = audioCtx.createOscillator();
    drone1.type = 'sawtooth';
    drone1.frequency.value = 110;
    drone1.connect(filter);
    drone1.start();

    drone2 = audioCtx.createOscillator();
    drone2.type = 'sine';
    drone2.frequency.value = 233;
    const gain2 = audioCtx.createGain();
    gain2.gain.value = 0.05;
    drone2.connect(gain2).connect(audioCtx.destination);
    drone2.start();
  } catch (e) {
    audioCtx = null;
  }
}

function stopAudio() {
  try {
    if (drone1) drone1.stop();
    if (drone2) drone2.stop();
  } catch (e) {}
  drone1 = null;
  drone2 = null;
}

// 쿵! high=true면 더 날카로운 톤
function hitSound(high) {
  if (!audioCtx) return;
  const now = audioCtx.currentTime;
  const osc = audioCtx.createOscillator();
  const gain = audioCtx.createGain();
  osc.type = 'triangle';
  osc.frequency.setValueAtTime(high ? 320 : 170, now);
  osc.frequency.exponentialRampToValueAtTime(high ? 70 : 60, now + 0.3);
  gain.gain.setValueAtTime(high ? 0.9 : 0.7, now);
  gain.gain.exponentialRampToValueAtTime(0.001, now + 0.4);
  osc.connect(gain).connect(audioCtx.destination);
  osc.start();
  osc.stop(now + 0.45);
}

function speak(text) {
  try {
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text.replace(/[…!]+/g, '.'));
    u.lang = 'ko-KR';
    u.rate = 0.85;
    u.pitch = 0.6;
    u.volume = 1;
    speechSynthesis.speak(u);
  } catch (e) {}
}

function stopSpeech() {
  try {
    speechSynthesis.cancel();
  } catch (e) {}
}
