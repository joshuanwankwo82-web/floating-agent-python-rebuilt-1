/**
 * interactive-3d.js — Skill #21: Interactive 3D Websites (universal port)
 *
 *   createPointerParallax(el) — pointer → --i3d-tilt-x/y + perspective-origin
 *   createScrollStage(el)     — scroll → eased --i3d-progress (render-on-demand:
 *                               the rAF loop STOPS once the damping settles)
 *   createOrbitGallery(el)    — desandro carousel: drag + prev/next + live region
 *   createCanvasScene(el)     — software 3D projection on 2D canvas, zero deps:
 *                               DPR-capped, paused offscreen + on hidden tab,
 *                               inertia drag, reduced-motion freezes auto-spin
 *   initInteractive3D(root)   — auto-init [data-i3d-*] elements
 *   <i3d-orbit> / <i3d-canvas> — light-DOM Web Components
 *   window.Interactive3D      — everything above
 *
 * Camera law: every motion maps to user input (scroll, pointer, drag, button)
 * except optional auto-spin, which dies under prefers-reduced-motion and is
 * pauseable (WCAG 2.2.2).
 */

const REDUCE = '(prefers-reduced-motion: reduce)';
const prefersReduce = () => window.matchMedia(REDUCE).matches;
const clamp = (v, min, max) => Math.max(min, Math.min(max, v));

/* ------------------------- pointer parallax --------------------------------- */
/**
 * Pointer tilt, capped at ±6deg, rAF-throttled, written as ONE style write per
 * move. Reduced motion: inert (camera never moves on its own — Law 5).
 */
export function createPointerParallax(el, opts = {}) {
  const maxTilt = opts.maxTilt ?? 6;
  const onMove = (e) => {
    if (prefersReduce()) return;
    const r = el.getBoundingClientRect();
    const nx = (e.clientX - r.left) / r.width;   /* 0..1 */
    const ny = (e.clientY - r.top) / r.height;
    const s = el.style;
    s.setProperty('--i3d-tilt-y', ((nx - 0.5) * 2 * maxTilt).toFixed(2));
    s.setProperty('--i3d-tilt-x', ((0.5 - ny) * 2 * maxTilt).toFixed(2));
    s.setProperty('--i3d-px', (nx * 100).toFixed(1) + '%');
    s.setProperty('--i3d-py', (ny * 100).toFixed(1) + '%');
  };
  const onLeave = () => {
    const s = el.style;
    s.setProperty('--i3d-tilt-x', '0');
    s.setProperty('--i3d-tilt-y', '0');
  };
  el.addEventListener('pointermove', onMove, { passive: true });
  el.addEventListener('pointerleave', onLeave, { passive: true });
  return {
    el,
    destroy() {
      el.removeEventListener('pointermove', onMove);
      el.removeEventListener('pointerleave', onLeave);
      onLeave();
    },
  };
}

/* ------------------------- scroll-driven camera ----------------------------- */
/**
 * The scroll camera is a pure function of ONE normalized progress value
 * (0..1 across the track), eased in a rAF loop — never computed inside the
 * scroll handler. Render-on-demand: the loop self-stops when damping settles
 * (zero work while the user reads). Reduced motion snaps instantly — the
 * user is still the one scrolling; nothing animates by itself.
 */
export function createScrollStage(track, opts = {}) {
  const damping = opts.damping ?? 0.085;
  const world = opts.world ?? track.querySelector('.i3d-scroll__world');
  if (!world) throw new Error('createScrollStage: no .i3d-scroll__world inside track');

  let target = 0, progress = 0, raf = 0, io = null, visible = true;

  const measure = () => {
    const rect = track.getBoundingClientRect();
    const span = rect.height - window.innerHeight;
    target = span > 0 ? clamp(-rect.top / span, 0, 1) : 0;
  };
  const paint = () => {
    track.style.setProperty('--i3d-progress', progress.toFixed(4));
  };
  const frame = () => {
    progress += (target - progress) * damping;
    if (Math.abs(target - progress) < 0.0005) {   /* settled → stop the loop */
      progress = target;
      paint();
      raf = 0;
      return;
    }
    paint();
    raf = requestAnimationFrame(frame);
  };
  const wake = () => {
    if (!visible || document.hidden) return;
    if (!raf) raf = requestAnimationFrame(frame);
  };
  const onScroll = () => {
    measure();
    if (prefersReduce()) { progress = target; paint(); return; }  /* snap */
    wake();
  };

  measure(); paint();
  window.addEventListener('scroll', onScroll, { passive: true });
  window.addEventListener('resize', () => { measure(); paint(); }, { passive: true });
  document.addEventListener('visibilitychange', () => { if (!document.hidden) wake(); });
  if ('IntersectionObserver' in window) {
    io = new IntersectionObserver((entries) => {
      visible = entries[0].isIntersecting;
      if (!visible && raf) { cancelAnimationFrame(raf); raf = 0; }  /* pause offscreen */
      else wake();
    }, { threshold: 0.02 });
    io.observe(track);
  }

  return {
    get progress() { return progress; },
    destroy() {
      window.removeEventListener('scroll', onScroll);
      if (raf) cancelAnimationFrame(raf);
      if (io) io.disconnect();
    },
  };
}

/* ------------------------- orbit gallery ------------------------------------ */
/**
 * desandro carousel math: cell i gets rotateY(i*360/n) translateZ(r); the ring
 * gets translateZ(-r) rotateY(turn). drag = pointer; arrows = keyboard
 * alternative (WCAG 2.5.7); a live region announces position.
 */
export function createOrbitGallery(el, opts = {}) {
  const ring = opts.ring ?? el.querySelector('.i3d-orbit__ring');
  const cells = [...(ring ?? el).querySelectorAll('.i3d-orbit__cell')];
  const n = cells.length;
  if (!ring || n === 0) throw new Error('createOrbitGallery: needs .i3d-orbit__ring with cells');

  cells.forEach((cell, i) => cell.style.setProperty('--i3d-i', String(i)));
  el.style.setProperty('--i3d-n', String(n));

  let index = 0;
  const step = 360 / n;

  let status = el.querySelector('.i3d-orbit__status');
  if (!status) {
    status = document.createElement('p');
    status.className = 'i3d-orbit__status';
    status.setAttribute('aria-live', 'polite');
    el.appendChild(status);
  }

  const paint = () => {
    ring.style.setProperty('--i3d-turn', String(-index * step));
    const name = cells[index].dataset.i3dName || `slide ${index + 1}`;
    status.textContent = `Slide ${index + 1} of ${n}: ${name}`;
  };
  const goTo = (i, announce = true) => {
    index = ((i % n) + n) % n;
    paint();
    if (announce) status.textContent = status.textContent; /* re-trigger live */
  };

  /* drag-to-orbit with snap (accumulated pointer delta, released to nearest cell) */
  let dragging = false, delta = 0, lastX = 0;
  const onDown = (e) => {
    dragging = true; lastX = e.clientX; delta = 0;
    ring.classList.add('is-dragging');
  };
  const onDragMove = (e) => {
    if (!dragging) return;
    delta += e.clientX - lastX;
    lastX = e.clientX;
    ring.style.setProperty('--i3d-turn', String(-index * step - delta * 0.35));
  };
  const onUp = () => {
    if (!dragging) return;
    dragging = false;
    ring.classList.remove('is-dragging');
    goTo(index + Math.round(-delta / (el.clientWidth / n * 0.6)));
    delta = 0;
  };

  ring.addEventListener('pointerdown', onDown);
  window.addEventListener('pointermove', onDragMove, { passive: true });
  window.addEventListener('pointerup', onUp, { passive: true });
  ring.addEventListener('dragstart', (e) => e.preventDefault());

  paint();
  return {
    get index() { return index; },
    next: () => goTo(index + 1),
    prev: () => goTo(index - 1),
    goTo,
    destroy() {
      window.removeEventListener('pointermove', onDragMove);
      window.removeEventListener('pointerup', onUp);
    },
  };
}

/* ------------------------- software 3D canvas ------------------------------- */
/**
 * Tier 2: real 3D math on a 2D canvas — rotation matrices, perspective divide,
 * depth-shaded wireframe — with ZERO dependencies. Frame budget baked in:
 * DPR capped at 2, loop pauses when offscreen or tab hidden, dt clamped after
 * stalls, reduced-motion freezes auto-spin (drag still works — user input).
 */
export function createCanvasScene(el, opts = {}) {
  const canvas = opts.canvas ?? el.querySelector('canvas')
    ?? (() => { const c = document.createElement('canvas'); el.appendChild(c); return c; })();
  const ctx = canvas.getContext('2d');
  const shape = opts.shape ?? el.dataset.i3dShape ?? 'torus';
  const dprCap = opts.dprCap ?? 2;
  const spin = { on: !prefersReduce() };

  /* geometry: torus (major/minor rings) or cube */
  const verts = [], edges = [];
  if (shape === 'cube') {
    for (let i = 0; i < 8; i++) verts.push([i & 1 ? 1 : -1, i & 2 ? 1 : -1, i & 4 ? 1 : -1]);
    for (let a = 0; a < 8; a++) for (let b = a + 1; b < 8; b++) {
      const d = (a ^ b); if (d === 1 || d === 2 || d === 4) edges.push([a, b]);
    }
  } else {
    const R = 1.0, r = 0.42, N = 26, M = 13;
    for (let i = 0; i < N; i++) for (let j = 0; j < M; j++) {
      const u = i / N * Math.PI * 2, v = j / M * Math.PI * 2;
      verts.push([
        (R + r * Math.cos(v)) * Math.cos(u),
        r * Math.sin(v),
        (R + r * Math.cos(v)) * Math.sin(u),
      ]);
    }
    for (let i = 0; i < N; i++) for (let j = 0; j < M; j++) {
      const a = i * M + j, b = i * M + (j + 1) % M, c = ((i + 1) % N) * M + j;
      edges.push([a, b], [a, c]);
    }
  }

  let ax = -0.45, ay = 0, vx = 0, vy = 0.0045;  /* angles + inertial velocities */
  let vy2drag = 0, vx2drag = 0;                 /* per-move drag deltas (rad) */
  let raf = 0, visible = true, last = 0, W = 0, H = 0;

  const resize = () => {
    const dpr = Math.min(window.devicePixelRatio || 1, dprCap);  /* frame budget */
    W = el.clientWidth; H = el.clientHeight;
    canvas.width = Math.round(W * dpr);
    canvas.height = Math.round(H * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  resize();

  const css = getComputedStyle(document.documentElement);
  const ink = css.getPropertyValue('--i3d-ink').trim() || '#f2f4f8';
  const accent = css.getPropertyValue('--i3d-accent').trim() || '#7dd3fc';

  const draw = () => {
    ctx.clearRect(0, 0, W, H);
    const cx = W / 2, cy = H / 2, f = Math.min(W, H) * 1.15;
    const cA = Math.cos(ax), sA = Math.sin(ax), cB = Math.cos(ay), sB = Math.sin(ay);
    const proj = verts.map(([x, y, z]) => {
      const y1 = y * cA - z * sA, z1 = y * sA + z * cA;      /* rotate X */
      const x2 = x * cB + z1 * sB, z2 = -x * sB + z1 * cB;   /* rotate Y */
      const p = f / (f + z2 * 90);                            /* perspective divide */
      return [cx + x2 * p * 78, cy + y1 * p * 78, z2];
    });
    ctx.lineWidth = 1.1;
    for (const [a, b] of edges) {
      const za = (proj[a][2] + proj[b][2]) / 2;
      const t = clamp((za + 1.5) / 3, 0, 1);                 /* depth shade 0..1 */
      ctx.strokeStyle = t > 0.55 ? accent : ink;
      ctx.globalAlpha = 0.14 + t * 0.62;
      ctx.beginPath();
      ctx.moveTo(proj[a][0], proj[a][1]);
      ctx.lineTo(proj[b][0], proj[b][1]);
      ctx.stroke();
    }
    ctx.globalAlpha = 1;
  };

  const frame = (now) => {
    const dt = last ? Math.min((now - last) / 1000, 1 / 30) : 1 / 60;  /* clamp stalls */
    last = now;
    if (spin.on && !prefersReduce()) {
      ay += vy * dt * 60;
      ax += vx * dt * 60;
    } else { vx = 0; }
    ay += vy2drag; vy2drag = 0;
    ax += vx2drag; vx2drag = 0;
    draw();
    raf = visible && !document.hidden ? requestAnimationFrame(frame) : 0;
  };
  const wake = () => {
    if (!raf && visible && !document.hidden) { last = 0; raf = requestAnimationFrame(frame); }
  };

  /* drag orbit + inertia (user-initiated motion — allowed under reduced-motion) */
  let dragging = false, lx = 0, ly = 0;
  canvas.addEventListener('pointerdown', (e) => {
    dragging = true; lx = e.clientX; ly = e.clientY;
    canvas.setPointerCapture(e.pointerId);
  });
  canvas.addEventListener('pointermove', (e) => {
    if (!dragging) return;
    vx2drag = (e.clientY - ly) * 0.005;
    vy2drag = (e.clientX - lx) * 0.005;
    lx = e.clientX; ly = e.clientY;
    wake();
  });
  const endDrag = () => {
    if (!dragging) return;
    dragging = false;
    if (!prefersReduce()) { vx = clamp(vx + vx2drag, -0.06, 0.06); vy = clamp(vy + vy2drag, -0.06, 0.06); }
    vx2drag = 0; vy2drag = 0;
    wake();
  };
  canvas.addEventListener('pointerup', endDrag);
  canvas.addEventListener('pointercancel', endDrag);

  window.addEventListener('resize', () => { resize(); draw(); }, { passive: true });
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) { last = 0; wake(); }   /* resume without dt jump */
  });
  let io = null;
  if ('IntersectionObserver' in window) {
    io = new IntersectionObserver((entries) => {
      visible = entries[0].isIntersecting;
      if (!visible && raf) { cancelAnimationFrame(raf); raf = 0; }
      else wake();
    }, { threshold: 0.05 });
    io.observe(el);
  }
  draw();

  return {
    setSpin(on) { spin.on = !!on; wake(); },
    get spinning() { return spin.on; },
    destroy() { if (raf) cancelAnimationFrame(raf); if (io) io.disconnect(); },
  };
}

/* ------------------------- auto-init ---------------------------------------- */
export function initInteractive3D(root = document) {
  const out = { parallax: [], stages: [], orbits: [], scenes: [] };
  for (const el of root.querySelectorAll('[data-i3d-parallax]'))
    out.parallax.push(createPointerParallax(el));
  for (const el of root.querySelectorAll('[data-i3d-scroll]'))
    out.stages.push(createScrollStage(el));
  for (const el of root.querySelectorAll('[data-i3d-orbit]'))
    out.orbits.push(createOrbitGallery(el));
  for (const el of root.querySelectorAll('[data-i3d-canvas]'))
    out.scenes.push(createCanvasScene(el));
  return out;
}

/* ------------------------- Web Components ----------------------------------- */
class I3dOrbitElement extends HTMLElement {
  connectedCallback() {
    this._orbit = createOrbitGallery(this);
    const prev = this.querySelector('[data-i3d-prev]');
    const next = this.querySelector('[data-i3d-next]');
    if (prev) prev.addEventListener('click', () => this._orbit.prev());
    if (next) next.addEventListener('click', () => this._orbit.next());
    this.addEventListener('keydown', (e) => {
      if (e.key === 'ArrowRight') { e.preventDefault(); this._orbit.next(); }
      if (e.key === 'ArrowLeft') { e.preventDefault(); this._orbit.prev(); }
    });
  }
  disconnectedCallback() { this._orbit?.destroy(); }
}
class I3dCanvasElement extends HTMLElement {
  connectedCallback() {
    this._scene = createCanvasScene(this);
    const spinBtn = this.querySelector('[data-i3d-spin]');
    if (spinBtn) spinBtn.addEventListener('click', () => {
      this._scene.setSpin(!this._scene.spinning);
      spinBtn.setAttribute('aria-pressed', String(!this._scene.spinning));
    });
  }
  disconnectedCallback() { this._scene?.destroy(); }
}
if (!customElements.get('i3d-orbit')) customElements.define('i3d-orbit', I3dOrbitElement);
if (!customElements.get('i3d-canvas')) customElements.define('i3d-canvas', I3dCanvasElement);

/* ------------------------- exports ------------------------------------------ */
const Interactive3D = { createPointerParallax, createScrollStage, createOrbitGallery, createCanvasScene, initInteractive3D };
export default Interactive3D;
if (typeof window !== 'undefined') window.Interactive3D = Interactive3D;
