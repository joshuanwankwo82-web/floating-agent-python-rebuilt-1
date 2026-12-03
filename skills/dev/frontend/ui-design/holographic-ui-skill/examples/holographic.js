/**
 * holographic.js — Skill #15: Holographic / Iridescent UI (universal port)
 *
 * One engine, three ways to consume it:
 *   createHoloCard(el, opts)      — pointer tilt + glare, vanilla
 *   createHoloStage(el, opts)     — builds foil/sheen/grain + content plane
 *   initHolo(root)                — auto-init [data-holo-stage]/[data-holo-card]
 *   <holo-stage>/<holo-card>      — light-DOM Web Components
 *   window.HolographicUI          — everything above
 *
 * Decoration is built by JS and aria-hidden; authored content is never moved
 * into a decorative layer.
 */

/* ---------------------------- tilt engine --------------------------------- */
/**
 * Pointer tilt with a lerped follow (0.18/frame ≈ 120ms settle) and the
 * glare position riding the same loop. Skips itself live on reduced motion
 * or coarse pointers — re-checked per event, so flipping the OS setting
 * mid-session works with no teardown.
 */
export function createHoloCard(el, opts = {}) {
  const max = opts.max ?? 14;               // degrees, center → edge
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)');
  const fine = window.matchMedia('(hover: hover) and (pointer: fine)');
  const target = { rx: 0, ry: 0, gx: 50, gy: 50 };
  const state = { rx: 0, ry: 0, gx: 50, gy: 50 };
  let raf = 0;

  const apply = () => {
    el.style.setProperty('--holo-rx', state.rx.toFixed(2) + 'deg');
    el.style.setProperty('--holo-ry', state.ry.toFixed(2) + 'deg');
    el.style.setProperty('--holo-gx', state.gx.toFixed(1) + '%');
    el.style.setProperty('--holo-gy', state.gy.toFixed(1) + '%');
  };
  const tick = () => {
    let live = false;
    for (const k of Object.keys(target)) {
      const d = target[k] - state[k];
      if (Math.abs(d) > 0.05) { state[k] += d * 0.18; live = true; }
      else { state[k] = target[k]; }
    }
    apply();
    raf = live ? requestAnimationFrame(tick) : 0;
  };
  const wake = () => { if (!raf) raf = requestAnimationFrame(tick); };

  const onMove = (e) => {
    if (reduce.matches || !fine.matches) return;
    const r = el.getBoundingClientRect();
    const px = (e.clientX - r.left) / r.width;
    const py = (e.clientY - r.top) / r.height;
    target.ry = (px - 0.5) * 2 * max;
    target.rx = (0.5 - py) * 2 * max;
    target.gx = px * 100;
    target.gy = py * 100;
    el.classList.add('is-live');
    wake();
  };
  const onLeave = () => {
    el.classList.remove('is-live');
    target.rx = 0; target.ry = 0; target.gx = 50; target.gy = 50;
    wake();
  };

  el.addEventListener('pointermove', onMove);
  el.addEventListener('pointerleave', onLeave);
  el.classList.add('hol__tilt');
  return {
    destroy() {
      el.removeEventListener('pointermove', onMove);
      el.removeEventListener('pointerleave', onLeave);
      if (raf) cancelAnimationFrame(raf);
      el.classList.remove('is-live');
    },
  };
}

/* ---------------------------- stage builder -------------------------------- */
/**
 * Stage layers built in JS, in stacking order: foil (z 0, veiled) → sheen →
 * grain → glare plane → content (z 3). Original children are captured first,
 * then re-homed — never wrapped inside a decorative layer.
 */
export function createHoloStage(el, opts = {}) {
  const veiled = opts.veiled !== false;
  const authorChildren = Array.from(el.childNodes);
  el.textContent = '';
  el.classList.add('hol');

  const foil = document.createElement('div');
  foil.className = 'hol__foil' + (veiled ? ' hol__foil--veiled' : '');
  foil.setAttribute('aria-hidden', 'true');

  const sheen = document.createElement('div');
  sheen.className = 'hol__sheen';
  sheen.setAttribute('aria-hidden', 'true');

  const grain = document.createElement('div');
  grain.className = 'hol__grain';
  grain.setAttribute('aria-hidden', 'true');

  const content = document.createElement('div');
  content.className = 'hol__stage-content';
  content.style.position = 'relative';
  content.style.zIndex = '3';
  for (const node of authorChildren) content.appendChild(node);

  el.append(foil, sheen, grain, content);
  return { el, foil, sheen, grain, content };
}

/* ---------------------------- auto-init ------------------------------------ */
export function initHolo(root = document) {
  for (const el of root.querySelectorAll('[data-holo-stage]')) {
    createHoloStage(el, { veiled: el.dataset.veiled !== 'false' });
  }
  for (const el of root.querySelectorAll('[data-holo-card]')) {
    createHoloCard(el, { max: Number(el.dataset.max ?? 14) });
  }
}

/* ---------------------------- Web Components ------------------------------- */
class HoloStageElement extends HTMLElement {
  connectedCallback() {
    createHoloStage(this, { veiled: this.dataset.veiled !== 'false' });
  }
}
class HoloCardElement extends HTMLElement {
  connectedCallback() {
    createHoloCard(this, { max: Number(this.dataset.max ?? 14) });
  }
}
if (!customElements.get('holo-stage')) customElements.define('holo-stage', HoloStageElement);
if (!customElements.get('holo-card')) customElements.define('holo-card', HoloCardElement);

/* ---------------------------- exports -------------------------------------- */
const HolographicUI = { createHoloCard, createHoloStage, initHolo };
export default HolographicUI;
if (typeof window !== 'undefined') window.HolographicUI = HolographicUI;
