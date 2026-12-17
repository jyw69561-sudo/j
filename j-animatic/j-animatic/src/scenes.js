// 장면 정의. 각 장면은 { from, to, draw } 입니다.
// draw(u)는 장면 안에서의 경과 시간 u(초)를 받아 캔버스에 그립니다.
// 장면을 추가/수정하려면 SCENES 배열만 바꾸면 됩니다.

const BLUE = '#3a7bd5';
const MONSTER = '#4a1c1c';

const SCENES = [
  {
    // 0~3초: 가로등 아래 서 있는 이웃, 눈이 빨갛게 켜지고 점점 다가오는 줌
    from: 0, to: 3,
    draw(u) {
      ctx.save();
      const z = u < 2.2 ? 1 + u * 0.3 : 1.66 + (u - 2.2) * 5;
      camera(z, 270, u < 2.2 ? 470 : 560, 0, 0);
      sky();
      person(270, 720, 2.2, '#6b2d2d', {
        red: u > 1.2 && !(u > 1.4 && u < 1.55), // 눈 깜빡임
        skin: '#d7b88f',
      });
      ctx.restore();
      vignette(0.8);
    },
  },
  {
    // 3~7초: 집 창문 -> 지하실 불이 켜짐
    from: 3, to: 7,
    draw(u) {
      const t = STATE.t;
      ctx.save();
      if (u < 1.8) {
        rect(0, 0, CFG.W, CFG.H, '#0e1226');
        rect(120, 250, 300, 400, '#1b2142');
        rect(140, 270, 260, 360, '#05060d');
        for (let i = 0; i < 9; i++) rect(140, 270 + i * 40, 260, 8, '#171c36');
        ctx.shadowColor = '#fff';
        ctx.shadowBlur = 10;
        rect(240, 380, 6, 5, '#fff');
        rect(270, 380, 6, 5, '#fff');
        ctx.shadowBlur = 0;
      } else {
        sky();
        rect(120, 470, 300, 200, '#0c1030');
        const gl = 0.6 + 0.4 * noise(t * 30);
        ctx.fillStyle = 'rgba(255,200,90,' + gl + ')';
        ctx.shadowColor = '#ffb347';
        ctx.shadowBlur = 40;
        ctx.fillRect(200, 640, 110, 22);
        ctx.shadowBlur = 0;
        rect(256, 520, 28, 30, '#05060d');
        flash(u - 1.8, 0.3, '#fff');
      }
      ctx.restore();
      vignette(0.8);
    },
  },
  {
    // 7~12초: 손전등을 들고 울타리를 따라 걸어감
    from: 7, to: 12,
    draw(u) {
      const px = 40 + u * 85;
      ctx.save();
      camera(1.15, 270, 520 + Math.sin(u * 9) * 4, 0, 0);
      sky();
      for (let i = 0; i < 12; i++) rect(i * 60 - 10, 640, 8, 90, '#08101e');
      rect(0, 680, CFG.W, 16, '#08101e');
      ctx.fillStyle = 'rgba(255,240,170,.22)'; // 손전등 빛
      ctx.beginPath();
      ctx.moveTo(px + 30, 610);
      ctx.lineTo(px + 420, 540);
      ctx.lineTo(px + 420, 780);
      ctx.fill();
      person(px, 780 + Math.abs(Math.sin(u * 9)) * -6, 1.5, BLUE, {});
      ctx.restore();
      vignette(0.85);
    },
  },
  {
    // 12~17초: 지하실, 실종된 아이들 + 내 이름표 (조명 깜빡임)
    from: 12, to: 17,
    draw(u) {
      const t = STATE.t;
      ctx.save();
      camera(1 + u * 0.06, 270, 560, 0, 0);
      rect(0, 0, CFG.W, CFG.H, '#0a0a10');
      rect(0, 720, CFG.W, 240, '#14141c');
      ctx.globalAlpha = noise(t * 18) > -0.2 ? 1 : 0.25;
      const names = ['MIA', 'JAX', 'LEO', 'ZOE'];
      for (let i = 0; i < 5; i++) {
        const px = 70 + i * 100;
        person(px, 740, 0.95, '#8a8f9c', { leg: '#5b5f6b', skin: '#a9adb8', eye: '#444' });
        ctx.fillStyle = i === 4 ? CFG.RED : '#cfd2da';
        ctx.font = '700 15px system-ui';
        ctx.textAlign = 'center';
        ctx.fillText(i === 4 ? 'YOU' : names[i], px, 560);
      }
      ctx.globalAlpha = 1;
      ctx.restore();
      vignette(0.9);
    },
  },
  {
    // 17~20초: 뒤에 나타난 이웃 -> 눈 클로즈업
    from: 17, to: 20,
    draw(u) {
      ctx.save();
      if (u < 1.8) {
        camera(1, 270, 520, -0.12, 8);
        sky();
        person(190, 800, 1.6, BLUE, {});
        person(350, 960, 2 + u * 0.8, MONSTER, { red: 1, skin: '#c9a67c' });
      } else {
        camera(1 + (u - 1.8) * 8, 270, 300, 0, 12);
        rect(0, 0, CFG.W, CFG.H, '#000');
        eyes(270, 300, 4, CFG.RED, 1);
      }
      ctx.restore();
      flash(u, 0.25, '#fff');
      vignette(0.7);
    },
  },
  {
    // 20~26초: 추격전 (0.5초마다 4개 샷을 순환)
    from: 20, to: 26,
    draw(u) {
      const t = STATE.t;
      const k = Math.floor(u / 0.5) % 4;
      ctx.save();
      if (k === 0) {
        camera(1.1, 270, 560, -0.06, 6);
        sky();
        for (let i = 0; i < 8; i++) rect(((i * 110 - u * 900) % 1000 + 1000) % 1000 - 120, 650, 10, 110, '#08101e');
        person(300, 800, 1.5, BLUE, { run: 1 });
        person(60 + Math.sin(u * 3) * 20, 820, 2.2, MONSTER, { red: 1, run: 1 });
      } else if (k === 1) {
        rect(0, 0, CFG.W, CFG.H, '#0a0e1a');
        for (let i = 0; i < 10; i++) rect(260, ((i * 130 + u * 900) % 1300) - 80, 20, 60, '#555');
        rect(215, 440, 50, 50, BLUE);
        rect(235, 520 + Math.sin(u * 9) * 10, 70, 70, MONSTER);
        eyes(270, 555, 1, CFG.RED, 1);
      } else if (k === 2) {
        camera(1.2, 270, 420, 0.1, 10);
        rect(0, 0, CFG.W, CFG.H, '#080a14');
        person(270, 900, 3.4, BLUE, { eye: '#fff' });
        rect(380, 300, 10, 22, 'rgba(120,200,255,.8)'); // 땀방울
      } else {
        camera(1.4, 270, 800, -0.1, 9);
        sky();
        for (let i = 0; i < 5; i++) rect(i * 130, 820, 12, 60, '#08101e');
        person(190, 880, 1.8, BLUE, { run: 1 });
        person(380 + Math.sin(u * 10) * 15, 900, 2.4, MONSTER, { red: 1, run: 1 });
      }
      ctx.restore();
      vignette(0.85);
      if (noise(t * 30) > 0.55) {
        ctx.fillStyle = 'rgba(255,40,40,.12)';
        ctx.fillRect(0, 0, CFG.W, CFG.H);
      }
    },
  },
  {
    // 26~28초: 문 앞에서 숨 돌림 (안전한 줄 알았는데…)
    from: 26, to: 28,
    draw(u) {
      rect(0, 0, CFG.W, CFG.H, '#07070c');
      rect(150, 180, 240, 520, '#2a1a14');
      rect(170, 200, 200, 480, '#34211a');
      rect(340, 440, 14, 14, '#d9b34a');
      if (u < 0.4) {
        ctx.fillStyle = '#fff';
        ctx.globalAlpha = 0.4;
        ctx.fillRect(0, 0, CFG.W, CFG.H);
        ctx.globalAlpha = 1;
      }
      person(230, 860, 1.7, BLUE, { eye: '#fff' });
      vignette(0.9);
    },
  },
  {
    // 28~30초: 반전. 창문 속에서 이웃의 눈이 켜지고, 내 눈도 빨개진다
    from: 28, to: 30.001,
    draw(u) {
      ctx.save();
      camera(1 + u * 0.05, 270, 480, 0, 0);
      rect(0, 0, CFG.W, CFG.H, '#080a16');
      rect(90, 200, 360, 520, '#151a38');
      rect(110, 220, 320, 480, '#0b0e22');
      rect(340, 320, 60, 110, '#1a2250');
      rect(350, 330, 18, 18, '#05060d');
      person(380, 700, 0.5, MONSTER, { red: u > 0.2, skin: '#c9a67c' });
      person(250, 820, 2.4, BLUE, { red: u > 0.8, eye: '#fff' });
      ctx.restore();
      ctx.fillStyle = 'rgba(255,255,255,.05)';
      ctx.fillRect(90, 200, 360, 520);
      vignette(0.8);
      if (u > 1.6) {
        ctx.fillStyle = '#000';
        ctx.globalAlpha = Math.min(1, (u - 1.6) / 0.4);
        ctx.fillRect(0, 0, CFG.W, CFG.H);
        ctx.globalAlpha = 1;
      }
    },
  },
];

function drawScene(t) {
  for (const s of SCENES) {
    if (t >= s.from && t < s.to) {
      s.draw(t - s.from);
      return;
    }
  }
}

function drawCaption(t) {
  for (const [a, b, s] of CAPTIONS) {
    if (t >= a && t < b) {
      ctx.save();
      ctx.font = '28px Bungee, Impact, sans-serif';
      ctx.textAlign = 'center';
      ctx.lineWidth = 8;
      ctx.lineJoin = 'round';
      ctx.strokeStyle = '#000';
      ctx.strokeText(s, CFG.W / 2, 690, 500);
      ctx.fillStyle = (t >= 20 && t < 26) || t >= 28 ? '#ff4a4a' : '#fff';
      ctx.fillText(s, CFG.W / 2, 690, 500);
      ctx.restore();
    }
  }
}
