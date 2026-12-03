/**
 * liquid-cursor-reveal.js — the liquid cursor reveal, universal framework
 * ports (vanilla + Web Component).
 *
 * Pairs with examples/liquid-cursor-reveal.css (style source of truth —
 * light-DOM WC). The follower, ported 1:1 from the demo driver and
 * LiquidCursorReveal.tsx: rAF lerp lag, velocity stretch (rx grows, ry
 * shrinks), collapse on pointer exit AND window blur (1.4.13), gates
 * (hover-capable && !reduced-motion), sweep button (2.1.1), tap-to-sweep.
 * The goo trail variant is a pure-CSS/JS garnish — see the demo; the WC
 * ships the governed mask follower.
 *
 * Framework map: React → LiquidCursorReveal.tsx; plain HTML/Vue/Svelte/
 * Angular → <liquid-reveal reveal-text="…">; imperative → createLiquidReveal.
 */

/* ------------------------------ vanilla engine --------------------------- */

/**
 * Enhance a frame with the liquid reveal. The base content stays as-is;
 * a reveal twin is built from `revealText` (or cloned from base markup)
 * and masked by the follower.
 * @param {HTMLElement} el
 * @param {{radius?: number, lag?: number, stretch?: number, revealText?: string, sweepLabel?: string}} [opts]
 */
export function createLiquidReveal(el, opts = {}) {
  const radius = opts.radius ?? 160;
  const lag = opts.lag ?? 0.16;
  const stretch = opts.stretch ?? 0.5;

  // The twin: aria-hidden decoration, pointer-events none (CSS carries it).
  const baseText = el.textContent.trim();
  const twin = document.createElement('p');
  twin.className = 'lcr__layer lcr__layer--reveal';
  twin.setAttribute('aria-hidden', 'true');
  twin.textContent = opts.revealText || baseText;
  el.appendChild(twin);

  const sweepBtn = document.createElement('button');
  sweepBtn.type = 'button';
  sweepBtn.className = 'lcr__btn';
  sweepBtn.textContent = opts.sweepLabel || 'Sweep the liquid reveal';
  const controls = document.createElement('div');
  controls.className = 'lcr__controls';
  controls.appendChild(sweepBtn);
  el.after(controls);

  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)');
  const canHover = window.matchMedia('(hover: hover) and (pointer: fine)');
  let enabled = canHover.matches && !reduce.matches;   // magnetic.tsx guard
  const RADIUS = radius;
  const f = { tx: 0, ty: 0, fx: -RADIUS * 2, fy: -RADIUS * 2, px: 0, py: 0, r: 0, tr: 0, s: 0, sweeping: false, sweepT: 0 };
  let started = false;

  function paint() {
    twin.style.setProperty('--lcr-x', `${f.fx}px`);
    twin.style.setProperty('--lcr-y', `${f.fy}px`);
    twin.style.setProperty('--lcr-rx', `${f.r * (1 + f.s)}px`);
    twin.style.setProperty('--lcr-ry', `${Math.max(8, f.r * (1 - f.s * 0.6))}px`);
  }
  let raf = 0;
  function tick(now) {
    if (f.sweeping) {
      const p = Math.min(1, (now - f.sweepT) / (reduce.matches ? 1 : 1200));
      const eased = 1 - (1 - p) ** 3;
      f.fx = -RADIUS * 2 + (el.clientWidth + RADIUS * 4) * eased;
      f.fy = el.clientHeight / 2;
      f.tr = RADIUS;
      if (p >= 1) { f.sweeping = false; f.tr = 0; sweepBtn.textContent = opts.sweepLabel || 'Sweep the liquid reveal'; }
    } else {
      f.fx += (f.tx - f.fx) * (reduce.matches ? 1 : lag);
      f.fy += (f.ty - f.fy) * (reduce.matches ? 1 : lag);
      f.tr = enabled ? RADIUS : 0;
    }
    f.r += (f.tr - f.r) * 0.14;
    f.s = reduce.matches ? 0 : Math.min(0.6, Math.max(f.s * 0.9, (Math.hypot(f.fx - f.px, f.fy - f.py) / 40) * stretch));
    f.px = f.fx; f.py = f.fy;
    paint();
    raf = requestAnimationFrame(tick);
  }
  raf = requestAnimationFrame(tick);

  el.addEventListener('pointermove', (e) => {
    const rect = el.getBoundingClientRect();
    f.tx = e.clientX - rect.left;
    f.ty = e.clientY - rect.top;
    if (!started) { f.fx = f.tx; f.fy = f.ty; started = true; }  // no sweep-in
  });
  el.addEventListener('pointerenter', () => { if (enabled) f.tr = RADIUS; });
  el.addEventListener('pointerleave', () => { f.tr = 0; });            // 1.4.13
  window.addEventListener('blur', onBlur);                             // never stale
  function onBlur() { f.tr = 0; }
  // Touch: tap-to-sweep from the tap point.
  el.addEventListener('pointerdown', (e) => {
    if (canHover.matches) return;
    const rect = el.getBoundingClientRect();
    f.fx = f.tx = e.clientX - rect.left;
    f.fy = f.ty = e.clientY - rect.top;
    f.sweepT = performance.now(); f.sweeping = true;
    sweepBtn.textContent = 'Sweeping…';
  });
  sweepBtn.addEventListener('click', () => {
    if (reduce.matches) {                    // reduce: instant toggle
      const full = f.r > RADIUS / 2;
      f.r = full ? 0 : RADIUS;
      if (!full) { f.fx = 120; f.fy = 120; }
      paint();
      return;
    }
    f.sweepT = performance.now(); f.sweeping = true;
    sweepBtn.textContent = 'Sweeping…';
  });
  const syncGates = () => { enabled = canHover.matches && !reduce.matches; if (reduce.matches) f.s = 0; };
  reduce.addEventListener('change', syncGates);
  canHover.addEventListener('change', syncGates);

  return {
    el,
    destroy() {
      cancelAnimationFrame(raf);
      window.removeEventListener('blur', onBlur);
      controls.remove(); twin.remove();
    },
  };
}

/** Auto-init every `[data-liquid-reveal]` element under `root`. */
export function initLiquidReveal(root = document) {
  return Array.from(root.querySelectorAll('[data-liquid-reveal]')).map((el) =>
    createLiquidReveal(el, {
      revealText: el.dataset.revealText,
      radius: Number(el.dataset.radius) || undefined,
      lag: Number(el.dataset.lag) || undefined,
    }));
}

/* ---------------------------- Web Component ------------------------------ */

class LiquidRevealElement extends HTMLElement {
  static get observedAttributes() { return ['reveal-text', 'radius', 'lag', 'sweep-label']; }
  connectedCallback() {
    this._api = createLiquidReveal(this, {
      revealText: this.getAttribute('reveal-text') || undefined,
      radius: Number(this.getAttribute('radius')) || undefined,
      lag: Number(this.getAttribute('lag')) || undefined,
      sweepLabel: this.getAttribute('sweep-label') || undefined,
    });
  }
  disconnectedCallback() { this._api?.destroy(); }
}
if (!customElements.get('liquid-reveal')) customElements.define('liquid-reveal', LiquidRevealElement);

if (typeof window !== 'undefined') {
  window.LiquidRevealUI = { createLiquidReveal, initLiquidReveal, LiquidRevealElement };
}

/**
 * Usage (plain HTML — requires liquid-cursor-reveal.css):
 *
 *   <liquid-reveal reveal-text="Design that flows beneath the surface.">
 *     Design that flows beneath the surface.
 *   </liquid-reveal>
 *
 * The base text is the content; the twin is aria-hidden decoration shown
 * only through the mask. Keyboard sweeps via the button; touch taps sweep;
 * exit/blur collapses; reduced motion = instant, no stretch.
 */
