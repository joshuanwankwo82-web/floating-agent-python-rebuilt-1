/**
 * parallax.js — parallax scrolling, universal framework ports (vanilla + Web Component).
 *
 * Pairs with examples/parallax.css (style source of truth — light-DOM WC).
 * The JS-parity engine, ported 1:1 from parallax.tsx and ParallaxScene.tsx:
 * progress p ∈ [0,1] as the layer crosses the viewport, symmetric ±travel
 * drift (travel = speed × 100px), loose follow spring (stiffness 120,
 * damping 30, mass 0.6), IntersectionObserver gate, reduced motion = no
 * transform. One shared rAF for all registered layers.
 *
 * Framework map: React → ParallaxScene.tsx; plain HTML/Vue/Svelte/Angular →
 * <plx-layer speed="-0.4">; imperative → createParallaxLayer / initParallax.
 * Primary engine is the CSS view() timeline in parallax.css — this file is
 * the fallback-parity engine (feature-detect before mounting).
 */

/* ------------------------------ vanilla engine --------------------------- */

/** The loose follow spring (parallax.tsx's exact constants). */
const SPRING = { stiffness: 120, damping: 30, mass: 0.6 };

const layers = [];
let rafId = 0;
let last = 0;
let reduceMq = null;

function ensureLoop() {
  if (rafId) return;
  reduceMq = window.matchMedia('(prefers-reduced-motion: reduce)');
  last = performance.now();
  const tick = (now) => {
    const dt = Math.min((now - last) / 1000, 0.1);
    last = now;
    const reduced = reduceMq.matches;
    for (const L of layers) {
      if (!L.alive) continue;
      if (!L.visible || reduced) {
        if (reduced && L.el.style.transform) { L.el.style.transform = ''; L.drift = 0; L.vel = 0; }
        continue;
      }
      const rect = L.el.getBoundingClientRect();
      const p = (window.innerHeight - rect.top) / (window.innerHeight + rect.height);
      const target = L.speed * 100 * (1 - 2 * p);         // symmetric ±travel
      if (L.spring) {
        const a = (SPRING.stiffness * (target - L.drift) - SPRING.damping * L.vel) / SPRING.mass;
        L.vel += a * dt;
        L.drift += L.vel * dt;
      } else {
        L.drift = target;
      }
      const prop = L.axis === 'x' ? 'translateX' : 'translateY';
      L.el.style.transform = `${prop}(${L.drift.toFixed(2)}px)`;
    }
    rafId = requestAnimationFrame(tick);
  };
  rafId = requestAnimationFrame(tick);
}

/**
 * Turn an element into a parallax layer (decorative content ONLY).
 * @param {HTMLElement} el
 * @param {{speed?: number, axis?: 'x'|'y', spring?: boolean}} [opts]
 *   speed: drift fraction of viewport crossing; positive = foreground
 *   (faster), negative = background (slower); 0.1–0.5 reads best.
 */
export function createParallaxLayer(el, opts = {}) {
  const L = {
    el,
    speed: opts.speed ?? -0.3,
    axis: opts.axis === 'x' ? 'x' : 'y',
    spring: opts.spring ?? true,
    drift: 0,
    vel: 0,
    visible: false,
    alive: true,
  };
  const io = new IntersectionObserver(([entry]) => { L.visible = entry.isIntersecting; },
    { rootMargin: '20% 0px' });
  io.observe(el);
  L.io = io;
  layers.push(L);
  ensureLoop();
  return {
    el,
    set speed(v) { L.speed = v; },
    destroy() {
      L.alive = false;
      io.disconnect();
      const i = layers.indexOf(L);
      if (i >= 0) layers.splice(i, 1);
      el.style.transform = '';
    },
  };
}

/** Auto-init every `[data-plx]` element under `root`. */
export function initParallax(root = document) {
  return Array.from(root.querySelectorAll('[data-plx]')).map((el) =>
    createParallaxLayer(el, {
      speed: el.dataset.speed !== undefined ? Number(el.dataset.speed) : undefined,
      axis: el.dataset.axis,
      spring: el.dataset.spring !== 'false',
    }));
}

/** True when the CSS view() timeline can drive parallax without this engine. */
export function cssTimelineSupported() {
  return typeof CSS !== 'undefined' && CSS.supports?.('animation-timeline: view()');
}

/* ---------------------------- Web Component ------------------------------ */

class PlxLayerElement extends HTMLElement {
  static get observedAttributes() { return ['speed', 'axis', 'spring']; }
  connectedCallback() {
    // Decorative by contract: the author's content is scene art.
    if (!this.hasAttribute('aria-hidden')) this.setAttribute('aria-hidden', 'true');
    this._api = createParallaxLayer(this, {
      speed: this.getAttribute('speed') !== null ? Number(this.getAttribute('speed')) : undefined,
      axis: this.getAttribute('axis') || undefined,
      spring: this.getAttribute('spring') !== 'false',
    });
  }
  disconnectedCallback() { this._api?.destroy(); }
  attributeChangedCallback() {
    if (this._api) {
      const v = this.getAttribute('speed');
      if (v !== null) this._api.speed = Number(v);
    }
  }
}
if (!customElements.get('plx-layer')) customElements.define('plx-layer', PlxLayerElement);

if (typeof window !== 'undefined') {
  window.ParallaxUI = { createParallaxLayer, initParallax, cssTimelineSupported, PlxLayerElement };
}

/**
 * Usage (plain HTML — requires parallax.css; mount ONLY when the CSS
 * timeline is unsupported):
 *
 *   <script type="module">
 *     import { cssTimelineSupported, initParallax } from './examples/parallax.js';
 *     if (!cssTimelineSupported()) initParallax();
 *   </script>
 *
 *   <plx-layer speed="-0.45" class="plx__layer plx__layer--ridge-near">
 *     <!-- scene art (aria-hidden is automatic) -->
 *   </plx-layer>
 *
 * Content never rides a layer: the stable plane carries all reading,
 * focusables, and controls; scene art is aria-hidden decoration.
 */
