/**
 * progressive-blur.js — Skill #19: Progressive Blur UI (universal port)
 *
 * The band is GENERATED, not authored: createProgressiveEdge builds the
 * 7-layer masked stack from the canon arrays, so layers/radii/height are
 * options instead of hand-written CSS.
 *   createProgressiveEdge(el, opts) — one variable-blur edge
 *   initProgressiveBlur(root)       — auto-init [data-pb-edge]
 *   <progressive-edge>              — light-DOM Web Component
 *   window.ProgressiveBlur          — everything above
 */

/* ------------------------- the edge generator ------------------------------- */
const RADII = [48, 32, 16, 8, 4, 2, 1];   // canon; scaled by maxBlur/48

/**
 * Build one progressive-blur edge inside `el` (the band host — absolutely
 * positioned by the stylesheet). Options:
 *   position: 'top' | 'bottom'   — which edge the band hugs
 *   height:   px                 — band height (default 96)
 *   maxBlur:  px                 — strongest layer radius (default 48)
 *   layers:   1..7               — stack depth (default 7; 5 on small screens)
 *   tint:     boolean            — contrast tint above the stack (default true)
 * The host gets aria-hidden + pointer-events:none (the tablecloth law).
 */
export function createProgressiveEdge(el, opts = {}) {
  const position = opts.position ?? el.dataset.pbEdge ?? 'top';
  const height = opts.height ?? Number(el.dataset.pbHeight ?? 96);
  const maxBlur = opts.maxBlur ?? Number(el.dataset.pbMaxBlur ?? 48);
  const layers = opts.layers ?? Number(el.dataset.pbLayers ?? 7);
  const tint = opts.tint ?? el.dataset.pbTint !== 'false';

  const reduceMQ = window.matchMedia('(prefers-reduced-transparency: reduce)');
  const supported = typeof CSS !== 'undefined' &&
    (CSS.supports?.('backdrop-filter: blur(1px)') ||
      CSS.supports?.('-webkit-backdrop-filter: blur(1px)') || false);

  el.classList.add('pb-band', 'pb-band--' + position);
  el.setAttribute('aria-hidden', 'true');
  el.style.height = height + 'px';
  el.textContent = '';

  const step = 100 / layers;
  if (supported && !reduceMQ.matches) {
    for (let i = 0; i < layers; i++) {
      const layer = document.createElement('div');
      layer.className = 'pb-band__layer';
      const r = Math.max(1, Math.round((RADII[i] / 48) * maxBlur));
      const coreStart = (i * step).toFixed(2);
      const coreEnd = ((i + 1) * step).toFixed(2);
      const fadeStart = Math.max(0, i * step - step).toFixed(2);
      const fadeEnd = Math.min(100, (i + 1) * step + step).toFixed(2);
      const dir = position === 'top' ? 'to bottom' : 'to top';
      const mask = `linear-gradient(${dir}, transparent ${fadeStart}%, #000 ${coreStart}%, #000 ${coreEnd}%, transparent ${fadeEnd}%)`;
      layer.style.backdropFilter = `blur(${r}px)`;
      layer.style.webkitBackdropFilter = `blur(${r}px)`;
      layer.style.webkitMaskImage = mask;
      layer.style.maskImage = mask;
      el.appendChild(layer);
    }
  }
  if (tint) {
    const t = document.createElement('div');
    t.className = 'pb-band__tint';
    el.appendChild(t);
  }

  return {
    el,
    destroy() {
      el.textContent = '';
      el.classList.remove('pb-band', 'pb-band--' + position);
      el.removeAttribute('aria-hidden');
      el.style.removeProperty('height');
    },
  };
}

/* ---------------------------- auto-init ------------------------------------- */
export function initProgressiveBlur(root = document) {
  for (const el of root.querySelectorAll('[data-pb-edge]')) {
    createProgressiveEdge(el, { position: el.dataset.pbEdge });
  }
}

/* ---------------------------- Web Components -------------------------------- */
class ProgressiveEdgeElement extends HTMLElement {
  connectedCallback() {
    createProgressiveEdge(this, { position: this.dataset.pbEdge || 'top' });
  }
}
if (!customElements.get('progressive-edge')) {
  customElements.define('progressive-edge', ProgressiveEdgeElement);
}

/* ---------------------------- exports --------------------------------------- */
const ProgressiveBlur = { createProgressiveEdge, initProgressiveBlur };
export default ProgressiveBlur;
if (typeof window !== 'undefined') window.ProgressiveBlur = ProgressiveBlur;
