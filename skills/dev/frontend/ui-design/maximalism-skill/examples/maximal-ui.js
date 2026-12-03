/**
 * maximal-ui.js — maximalism, universal framework ports (vanilla + Web Component).
 *
 * Pairs with examples/maximal.css (style source of truth — light-DOM WC).
 * Doctrine carried over (SKILL.md): the capped trio (#d4145a/#ffbe0b/#3a86ff),
 * the 2.2.2 pause-button LAW for marquee motion (visible toggle, first in tab
 * order, reduced motion = static), on-accent token guards (#251235-class ink).
 *
 * Framework map: React → MaximalUI.tsx; plain HTML/Vue/Svelte/Angular →
 * <max-marquee> + <max-plate>; imperative → createMaxMarquee / initMaximal.
 */

/* ------------------------------ vanilla engine --------------------------- */

const PLATE_VARIANTS = ['blue', 'pink', 'yellow', 'press'];

/**
 * Create a governed marquee: duplicated track (aria-hidden + inert), a
 * visible pause toggle FIRST in tab order, reduced motion = static.
 * @param {HTMLElement} el - container; content lives in el's children
 * @param {{speed?: number, label?: string}} [opts] - speed = seconds/loop
 */
export function createMaxMarquee(el, opts = {}) {
  el.classList.add('max-marquee');
  const speed = opts.speed ?? 30;
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)');

  // Pause control FIRST (SC 2.2.2 — maximalism's hard law).
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'max-marquee__toggle';
  btn.setAttribute('aria-pressed', 'false');
  btn.textContent = 'Pause';

  const track = document.createElement('div');
  track.className = 'max-marquee__track';
  const items = Array.from(el.childNodes);
  const dup = track.cloneNode();
  dup.setAttribute('aria-hidden', 'true');
  dup.setAttribute('inert', '');          // the loop copy is invisible to AT
  items.forEach((n) => { track.appendChild(n); dup.appendChild(n.cloneNode(true)); });
  el.prepend(track, dup);
  el.prepend(btn);
  el.style.setProperty('--max-marquee-speed', `${speed}s`);

  const setPaused = (p) => {
    [track, dup].forEach((t) => { t.style.animationPlayState = p ? 'paused' : 'running'; });
    btn.setAttribute('aria-pressed', String(p));
    btn.textContent = p ? 'Play' : 'Pause';
  };
  const toggle = () => setPaused(btn.getAttribute('aria-pressed') !== 'true');
  btn.addEventListener('click', toggle);
  const onReduce = () => { if (reduce.matches) setPaused(true); };
  reduce.addEventListener('change', onReduce);
  if (reduce.matches) setPaused(true);    // reduced motion: static on load

  return {
    el,
    set paused(v) { setPaused(v); },
    destroy() {
      btn.removeEventListener('click', toggle);
      reduce.removeEventListener('change', onReduce);
      dup.remove();
    },
  };
}

/**
 * Enhance an element as a maximal plate (the loud bordered card).
 * @param {HTMLElement} el
 * @param {{variant?: string}} [opts]
 */
export function createMaxPlate(el, opts = {}) {
  el.classList.add('max-plate');
  const variant = PLATE_VARIANTS.includes(opts.variant) ? opts.variant : 'blue';
  el.classList.add(`max-plate--${variant}`);
  return {
    el,
    destroy() { el.classList.remove('max-plate', ...PLATE_VARIANTS.map((v) => `max-plate--${v}`)); },
  };
}

/** Auto-init: `[data-max-marquee]`, `[data-max-plate]`. */
export function initMaximal(root = document) {
  root.querySelectorAll('[data-max-marquee]').forEach((el) =>
    createMaxMarquee(el, { speed: Number(el.dataset.maxMarquee) || undefined, label: el.dataset.label }));
  root.querySelectorAll('[data-max-plate]').forEach((el) =>
    createMaxPlate(el, { variant: el.dataset.maxPlate || undefined }));
}

/* ---------------------------- Web Components ----------------------------- */

class MaxMarqueeElement extends HTMLElement {
  static get observedAttributes() { return ['speed', 'paused']; }
  connectedCallback() {
    if (!this._api) {
      this._api = createMaxMarquee(this, { speed: Number(this.getAttribute('speed')) || undefined });
      this._api.el.querySelector('.max-marquee__toggle').addEventListener('click', () => {
        this.toggleAttribute('paused', this._api.el.querySelector('.max-marquee__toggle').getAttribute('aria-pressed') === 'true');
      });
    }
    if (this.hasAttribute('paused')) this._api.paused = true;
  }
  attributeChangedCallback() {
    if (this._api) this._api.paused = this.hasAttribute('paused');
  }
}
class MaxPlateElement extends HTMLElement {
  static get observedAttributes() { return ['variant']; }
  connectedCallback() { this.apply(); }
  attributeChangedCallback() { this.apply(); }
  apply() { createMaxPlate(this, { variant: this.getAttribute('variant') || undefined }); }
}
if (!customElements.get('max-marquee')) customElements.define('max-marquee', MaxMarqueeElement);
if (!customElements.get('max-plate')) customElements.define('max-plate', MaxPlateElement);

if (typeof window !== 'undefined') {
  window.MaximalUI = { createMaxMarquee, createMaxPlate, initMaximal, MaxMarqueeElement, MaxPlateElement };
}

/**
 * Usage (plain HTML — requires maximal.css):
 *
 *   <max-marquee speed="24">
 *     <span>LOUD ★</span><span>MOTION ★</span><span>MORE ★</span>
 *   </max-marquee>
 *   <max-plate variant="pink">Poster card</max-plate>
 *
 * The marquee ships its own pause button (2.2.2), aria-hidden + inert
 * duplicate track, and a static state under prefers-reduced-motion.
 */
