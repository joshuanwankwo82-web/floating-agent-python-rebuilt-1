/**
 * spatial-scene.js — spatial UI, universal framework ports (vanilla + Web Component).
 *
 * Pairs with examples/spatial.css (style source of truth — light-DOM WC).
 * Doctrine carried over (SKILL.md): depth scale −40/40/80/120 @ perspective
 * 1200px, ONE perspective root (scene = camera), stacking-context +
 * fixed-containing-block caveat (modals live OUTSIDE the scene), CTA #2563eb
 * 5.17:1 baked into tokens.
 *
 * Framework map: React → SpatialScene.tsx; plain HTML/Vue/Svelte/Angular →
 * <spatial-scene> + <spatial-layer>; imperative → createSpatialScene.
 */

/* ------------------------------ vanilla engine --------------------------- */

/**
 * Create a spatial scene (the ONE perspective root).
 * @param {HTMLElement} el - gets .space
 * @param {{perspective?: number}} [opts]
 */
export function createSpatialScene(el, opts = {}) {
  el.classList.add('space');
  el.style.setProperty('--space-persp', `${opts.perspective ?? 1200}px`);
  return {
    el,
    destroy() { el.classList.remove('space'); el.style.removeProperty('--space-persp'); },
  };
}

/**
 * Place a layer on the depth scale. Depth = translateZ (px, negative = away).
 * @param {HTMLElement} el
 * @param {{depth?: number, parallax?: boolean}} [opts]
 */
export function createSpatialLayer(el, opts = {}) {
  el.classList.add('space__layer');
  const depth = opts.depth ?? 0;
  el.style.setProperty('--space-z', `${depth}px`);
  if (opts.parallax && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    // Pointer parallax on the SCENE, applied to layers via a shared var —
    // one listener per scene, transform-only (no layout reads in the loop).
    const scene = el.closest('.space');
    if (scene && !scene.__spatialParallax) {
      scene.__spatialParallax = true;
      scene.addEventListener('pointermove', (e) => {
        const r = scene.getBoundingClientRect();
        const nx = (e.clientX - r.left) / r.width - 0.5;
        const ny = (e.clientY - r.top) / r.height - 0.5;
        scene.style.setProperty('--space-tilt-x', `${(-ny * 6).toFixed(2)}deg`);
        scene.style.setProperty('--space-tilt-y', `${(nx * 6).toFixed(2)}deg`);
      });
      scene.addEventListener('pointerleave', () => {
        scene.style.setProperty('--space-tilt-x', '0deg');
        scene.style.setProperty('--space-tilt-y', '0deg');
      });
    }
  }
  return {
    el,
    set depth(v) { el.style.setProperty('--space-z', `${v}px`); },
    destroy() { el.classList.remove('space__layer'); el.style.removeProperty('--space-z'); },
  };
}

/** Auto-init: `[data-space]` scene, children `[data-depth]` layers. */
export function initSpatial(root = document) {
  const scenes = [];
  root.querySelectorAll('[data-space]').forEach((scene) => {
    scenes.push(createSpatialScene(scene, { perspective: Number(scene.dataset.space) || undefined }));
    scene.querySelectorAll(':scope [data-depth]').forEach((layer) =>
      createSpatialLayer(layer, { depth: Number(layer.dataset.depth) || 0, parallax: layer.hasAttribute('data-parallax') }),
    );
  });
  return scenes;
}

/* ---------------------------- Web Components ----------------------------- */

class SpatialSceneElement extends HTMLElement {
  static get observedAttributes() { return ['perspective']; }
  connectedCallback() { this.apply(); }
  attributeChangedCallback() { this.apply(); }
  apply() { createSpatialScene(this, { perspective: Number(this.getAttribute('perspective')) || undefined }); }
}
class SpatialLayerElement extends HTMLElement {
  static get observedAttributes() { return ['depth', 'parallax']; }
  connectedCallback() { this.apply(); }
  attributeChangedCallback() { this.apply(); }
  apply() {
    createSpatialLayer(this, {
      depth: Number(this.getAttribute('depth')) || 0,
      parallax: this.hasAttribute('parallax'),
    });
  }
}
if (!customElements.get('spatial-scene')) customElements.define('spatial-scene', SpatialSceneElement);
if (!customElements.get('spatial-layer')) customElements.define('spatial-layer', SpatialLayerElement);

if (typeof window !== 'undefined') {
  window.SpatialUI = { createSpatialScene, createSpatialLayer, initSpatial, SpatialSceneElement, SpatialLayerElement };
}

/**
 * Usage (plain HTML — requires spatial.css):
 *
 *   <spatial-scene perspective="1200">
 *     <spatial-layer depth="-40">background plane</spatial-layer>
 *     <spatial-layer depth="80" parallax>hero card</spatial-layer>
 *   </spatial-scene>
 *
 * Caveat (SKILL.md): the scene's perspective root creates a stacking
 * context and a fixed-containing block — portals/modals go OUTSIDE it.
 */
