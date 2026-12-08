// Fruit, bomb and half-fruit drawings shared by the game (play.html) and the
// landing page (index.html). Sizes are design pixels for a 1280x720 screen;
// S scales them to the window. Objects: {kind, bomb, special, r, angle, t}.
const TAU = Math.PI * 2;

export const FRUITS = {
  apple:      {r: 38, skin: '#d62b2b', dark: '#8f1414', flesh: '#fff1c2', inner: '#fffbe8', juice: '#fff2a1', detail: 'stem'},
  orange:     {r: 40, skin: '#ff9a1a', dark: '#d86e00', flesh: '#ffb54a', inner: '#ffe2b0', juice: '#ffa21f', detail: 'dots'},
  lime:       {r: 34, skin: '#76b82a', dark: '#4a7f14', flesh: '#c9eb8f', inner: '#f1fadf', juice: '#b6e35c', detail: 'dots'},
  lemon:      {r: 36, skin: '#f5cf1b', dark: '#c09a00', flesh: '#fff07a', inner: '#fffbd6', juice: '#ffe94d', detail: 'dots'},
  plum:       {r: 34, skin: '#7b2d8f', dark: '#4b1159', flesh: '#ffcf3d', inner: '#fff3c4', juice: '#c06bd4', detail: 'stem'},
  watermelon: {r: 55, skin: '#2e7d32', dark: '#174d1b', flesh: '#e8344e', inner: '#ff6b7d', juice: '#ff2e4d', detail: 'stripes'},
  // Specials: spawned on purpose, never at random, and dropping them costs nothing
  frost:      {r: 36, skin: '#8fd0ff', dark: '#4c9be0', flesh: '#e1f4ff', inner: '#ffffff', juice: '#bfe8ff', detail: 'snow', special: true, glow: '#d9f1ff'},
  golden:     {r: 34, skin: '#ffc21a', dark: '#c98a00', flesh: '#ffe58a', inner: '#fff6cc', juice: '#ffd84d', detail: 'sparkle', special: true, glow: '#fff0a8'},
};
export const NORMAL = ['apple', 'orange', 'lime', 'lemon', 'plum', 'watermelon'];

export function drawWhole(c, o, S) {
  const r = o.r;
  c.save(); c.translate(o.x, o.y);
  if (o.special) {   // pulsing glow ring so specials stand out
    const t = FRUITS[o.kind];
    c.strokeStyle = t.glow; c.lineWidth = 3 * S; c.globalAlpha = 0.7;
    c.shadowColor = t.glow; c.shadowBlur = 18 * S;
    c.beginPath(); c.arc(0, 0, r + (8 + 3 * Math.sin(o.t * 10)) * S, 0, TAU); c.stroke();
    c.globalAlpha = 1; c.shadowBlur = 0;
  }
  c.rotate(o.angle);
  c.shadowColor = 'rgba(0,0,0,.45)'; c.shadowBlur = 18 * S; c.shadowOffsetY = 8 * S;
  if (o.bomb) {
    c.fillStyle = '#d23a2a'; c.beginPath(); c.arc(0, 0, r + 3 * S, 0, TAU); c.fill();   // red warning rim
    c.shadowColor = 'transparent';
    c.fillStyle = '#1c1c22'; c.beginPath(); c.arc(0, 0, r, 0, TAU); c.fill();
    c.fillStyle = '#3a3a44'; c.fillRect(-r * 0.25, -r * 1.15, r * 0.5, r * 0.3);
    c.strokeStyle = '#c9a98c'; c.lineWidth = 3 * S;
    c.beginPath(); c.moveTo(0, -r * 1.15); c.quadraticCurveTo(r * 0.4, -r * 1.5, r * 0.2, -r * 1.7); c.stroke();
    const fl = (5 + 4 * Math.abs(Math.sin(o.t * 25))) * S;
    c.fillStyle = '#ffcf6b'; c.beginPath(); c.arc(r * 0.2, -r * 1.7, fl, 0, TAU); c.fill();
    c.fillStyle = '#fff6d8'; c.beginPath(); c.arc(r * 0.2, -r * 1.7, fl * 0.45, 0, TAU); c.fill();
    c.fillStyle = 'rgba(255,255,255,.18)'; c.beginPath(); c.ellipse(-r * .4, -r * .45, r * .25, r * .14, -0.6, 0, TAU); c.fill();
    c.restore(); return;
  }
  const t = FRUITS[o.kind];
  c.fillStyle = t.skin; c.beginPath(); c.arc(0, 0, r, 0, TAU); c.fill();
  c.shadowColor = 'transparent'; c.shadowOffsetY = 0;
  if (t.detail === 'stripes') {
    c.save(); c.beginPath(); c.arc(0, 0, r, 0, TAU); c.clip();   // keep stripes inside the rind
    c.strokeStyle = t.dark; c.lineWidth = r * 0.14;
    for (let i = -2; i <= 2; i++) { c.beginPath(); c.ellipse(i * r * 0.36, 0, r * 0.12, r * 0.95, 0, 0, TAU); c.stroke(); }
    c.restore();
  } else if (t.detail === 'dots') {
    c.fillStyle = t.dark; c.globalAlpha = .3;
    for (let i = 0; i < 24; i++) { const a = i * 2.4, d = r * (0.3 + ((i * 37) % 60) / 100); c.beginPath(); c.arc(Math.cos(a) * d, Math.sin(a) * d, 1.6 * S, 0, TAU); c.fill(); }
    c.globalAlpha = 1;
  } else if (t.detail === 'snow') {
    c.strokeStyle = '#fff'; c.lineWidth = 3 * S; c.lineCap = 'round';
    for (let i = 0; i < 3; i++) {
      const a = i * Math.PI / 3, dx = Math.cos(a) * r * 0.6, dy = Math.sin(a) * r * 0.6;
      c.beginPath(); c.moveTo(-dx, -dy); c.lineTo(dx, dy); c.stroke();
    }
  } else if (t.detail === 'sparkle') {
    c.fillStyle = '#fff';
    for (let i = 0; i < 4; i++) {
      const a = i * Math.PI / 2, s = (2 + 2.5 * Math.abs(Math.sin(o.t * 8 + i))) * S;
      c.beginPath(); c.arc(Math.cos(a) * r * 0.5, Math.sin(a) * r * 0.5, s, 0, TAU); c.fill();
    }
  }
  const hg = c.createRadialGradient(-r * .35, -r * .4, 1, -r * .2, -r * .2, r * 1.1);
  hg.addColorStop(0, 'rgba(255,255,255,.45)'); hg.addColorStop(.35, 'rgba(255,255,255,0)'); hg.addColorStop(1, 'rgba(0,0,0,.3)');
  c.fillStyle = hg; c.beginPath(); c.arc(0, 0, r, 0, TAU); c.fill();
  if (t.detail === 'stem') {
    c.strokeStyle = '#5a3a1e'; c.lineWidth = 3 * S; c.beginPath(); c.moveTo(0, -r * .8); c.lineTo(r * .05, -r * 1.2); c.stroke();
    c.fillStyle = '#4caf50'; c.beginPath(); c.ellipse(r * .28, -r * 1.1, r * .25, r * .11, -0.5, 0, TAU); c.fill();
  }
  c.restore();
}
export function drawHalf(c, h, S) {
  const t = FRUITS[h.kind], r = h.r;
  c.save(); c.translate(h.x, h.y); c.rotate(h.angle);
  c.fillStyle = t.skin; c.beginPath(); c.arc(0, 0, r, 0, Math.PI); c.closePath(); c.fill();
  c.fillStyle = t.flesh; c.beginPath(); c.arc(0, 0, r * 0.86, 0, Math.PI); c.closePath(); c.fill();
  c.fillStyle = t.inner; c.beginPath(); c.ellipse(0, 0, r * 0.86, r * 0.12, 0, 0, TAU); c.fill();
  if (h.kind === 'watermelon') {
    c.fillStyle = '#1b1b1b';
    for (let i = 0; i < 5; i++) { c.beginPath(); c.ellipse(-r * 0.5 + i * r * 0.25, r * 0.42 + (i % 2) * r * 0.12, 2.2 * S, 3.6 * S, 0.3, 0, TAU); c.fill(); }
  } else if (t.detail === 'dots') {
    c.strokeStyle = t.inner; c.lineWidth = 1.5 * S;
    for (let i = 1; i < 6; i++) { const a = i / 6 * Math.PI; c.beginPath(); c.moveTo(0, 0); c.lineTo(Math.cos(a) * r * 0.8, Math.sin(a) * r * 0.8); c.stroke(); }
  } else if (t.detail === 'stem') {
    c.fillStyle = h.kind === 'plum' ? '#8a5a22' : '#6b4a2a'; c.beginPath(); c.ellipse(0, r * 0.3, r * 0.12, r * 0.2, 0, 0, TAU); c.fill();
  }
  c.restore();
}
