/**
 * light-ray.js — Skill #22: Light Ray UI (universal port)
 *
 *   createSpotlight(grid)    — cursor spotlight: ONE pointermove listener on
 *     the container, rAF-throttled, writes --lr-mx/--lr-my/--lr-o on every
 *     card (the grid pattern); focus moves the light to the focused card
 *     (keyboard alternative); gated to (hover:hover) + (pointer:fine)
 *   createLightsToggle(btn)  — manual pause for animated light (WCAG 2.2.2):
 *     aria-pressed + .lr-lights-off on the scene root, mirrors the media query
 *   initLightRay(root)       — auto-init [data-lr-spotlight] / [data-lr-toggle]
 *   <lr-spotlight>           — light-DOM Web Component
 *   window.LightRay          — everything above
 *
 * Ray discs, shafts, sweeps, and beacons are pure CSS (see light-ray.css) —
 * Law 3: they animate via transform of pre-rendered layers, no JS at all.
 * JS exists only where attention moves the light.
 */

const FINE = '(hover: hover) and (pointer: fine)';
const clamp01 = (v) => Math.max(0, Math.min(1, v));

/* ------------------------- cursor spotlight --------------------------------- */
/**
 * The grid pattern (freefrontend/codefronts canon + react-spotlight-card
 * discipline): one listener on the container; every frame, every card gets
 * the pointer position relative to ITS box — so a light near card A's edge
 * also lights card B's border seam. Position is written BEFORE opacity so
 * the glow never appears one frame at the last position (corpus rule).
 */
export function createSpotlight(grid, opts = {}) {
  const cards = [...(opts.cards ?? grid.querySelectorAll('.lr-spot'))];
  if (cards.length === 0) throw new Error('createSpotlight: no .lr-spot inside container');

  const fine = window.matchMedia(FINE);
  let raf = 0, ev = null, active = false;

  const paint = () => {
    raf = 0;
    if (!ev) return;
    for (const card of cards) {
      const r = card.getBoundingClientRect();
      const x = ev.clientX - r.left;
      const y = ev.clientY - r.top;
      const inside = x >= 0 && y >= 0 && x <= r.width && y <= r.height;
      const near = inside || (x > -160 && x < r.width + 160 && y > -160 && y < r.height + 160);
      if (!near) continue;                       /* untouched cards keep state */
      card.style.setProperty('--lr-mx', x.toFixed(0) + 'px');
      card.style.setProperty('--lr-my', y.toFixed(0) + 'px');
      card.style.setProperty('--lr-o', inside ? '1' : '0');  /* border seam bleeds */
    }
  };
  const onMove = (e) => {
    if (!fine.matches) return;
    ev = e;
    if (!raf) raf = requestAnimationFrame(paint);
  };
  const onLeave = () => {
    ev = null;
    if (raf) { cancelAnimationFrame(raf); raf = 0; }
    if (!active) return;
    active = false;
    for (const card of cards) card.style.setProperty('--lr-o', '0');
  };

  /* keyboard alternative: the light parks on the focused card (WCAG 2.5.7
     cousin — the spotlight is never pointer-only) */
  const onFocusIn = (e) => {
    const card = e.target.closest('.lr-spot');
    if (!card || !cards.includes(card)) return;
    active = true;
    card.style.setProperty('--lr-mx', '50%');
    card.style.setProperty('--lr-my', '50%');
    card.style.setProperty('--lr-o', '1');
  };
  const onFocusOut = (e) => {
    const card = e.target.closest('.lr-spot');
    if (!card) return;
    card.style.setProperty('--lr-o', '0');
    if (!grid.matches(':hover')) active = false;
  };

  grid.addEventListener('pointermove', onMove, { passive: true });
  grid.addEventListener('pointerleave', onLeave, { passive: true });
  grid.addEventListener('focusin', onFocusIn);
  grid.addEventListener('focusout', onFocusOut);

  return {
    destroy() {
      if (raf) cancelAnimationFrame(raf);
      grid.removeEventListener('pointermove', onMove);
      grid.removeEventListener('pointerleave', onLeave);
      grid.removeEventListener('focusin', onFocusIn);
      grid.removeEventListener('focusout', onFocusOut);
      for (const card of cards) card.style.removeProperty('--lr-o');
    },
  };
}

/* ------------------------- lights toggle ------------------------------------ */
/**
 * Manual pause for animated light (WCAG 2.2.2): aria-pressed + the
 * .lr-lights-off class on the scene root, mirroring prefers-reduced-motion.
 * The spotlight (pointer-driven) stays; the autonomous light stops.
 */
export function createLightsToggle(btn, opts = {}) {
  const scene = opts.scene ?? btn.closest('.lr') ?? document.documentElement;
  const label = opts.label ?? ['Lights: on', 'Lights: dim'];
  const sync = () => {
    const off = scene.classList.contains('lr-lights-off');
    btn.setAttribute('aria-pressed', String(off));
    btn.textContent = off ? label[1] : label[0];
  };
  const onClick = () => { scene.classList.toggle('lr-lights-off'); sync(); };
  btn.addEventListener('click', onClick);
  sync();
  return {
    destroy() { btn.removeEventListener('click', onClick); },
  };
}

/* ------------------------- auto-init ---------------------------------------- */
export function initLightRay(root = document) {
  const grids = [];
  for (const el of root.querySelectorAll('[data-lr-spotlight]')) {
    grids.push(createSpotlight(el, { cards: el.querySelectorAll('.lr-spot') }));
  }
  const toggles = [];
  for (const el of root.querySelectorAll('[data-lr-toggle]')) {
    toggles.push(createLightsToggle(el));
  }
  return { grids, toggles };
}

/* ------------------------- Web Component ------------------------------------ */
class LrSpotlightElement extends HTMLElement {
  connectedCallback() {
    if (!this.dataset.lrBound) {
      this.dataset.lrBound = 'true';
      this._spot = createSpotlight(this, { cards: this.querySelectorAll('.lr-spot') });
    }
  }
  disconnectedCallback() { this._spot?.destroy(); }
}
if (!customElements.get('lr-spotlight')) customElements.define('lr-spotlight', LrSpotlightElement);

/* ------------------------- exports ------------------------------------------ */
const LightRay = { createSpotlight, createLightsToggle, initLightRay };
export default LightRay;
if (typeof window !== 'undefined') window.LightRay = LightRay;
