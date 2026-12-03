/**
 * liquid-glass.js — Apple Liquid Glass, universal framework ports (vanilla + Web Component).
 *
 * Pairs with examples/liquid-glass.css + displacement-map.b64 (the style and
 * asset source of truth — light-DOM WC). Doctrine carried over (SKILL.md):
 * `@supports (backdrop-filter: url(…))` gates the displacement; blur/saturation
 * tokens; NEVER animate backdrop-filter (animate the layer's transform/opacity).
 *
 * Framework map: the liquid-glass skill's demo is vanilla-first; this file adds
 * the reusable engine + <liquid-glass> for HTML/Vue/Svelte/Angular (React wraps
 * the same tag or ports the engine into a hook).
 */

/* ------------------------------ vanilla engine --------------------------- */

/**
 * Enhance an element as a liquid-glass surface.
 * @param {HTMLElement} el
 * @param {{blur?: number, saturation?: number, displacement?: string, interactive?: boolean}} [opts]
 */
export function createLiquidGlass(el, opts = {}) {
  el.classList.add('liquid-glass');
  if (opts.interactive) el.classList.add('liquid-glass--interactive');
  if (opts.blur) el.style.setProperty('--lg-blur', `${opts.blur}px`);
  if (opts.saturation) el.style.setProperty('--lg-saturation', String(opts.saturation));
  // Displacement uses the base64 map (displacement-map.b64) via the CSS
  // `@supports` gate; a custom map URL overrides the default asset.
  if (opts.displacement) el.style.setProperty('--lg-displacement', `url(${opts.displacement})`);
  return {
    el,
    destroy() {
      el.classList.remove('liquid-glass', 'liquid-glass--interactive');
      ['--lg-blur', '--lg-saturation', '--lg-displacement'].forEach((p) => el.style.removeProperty(p));
    },
  };
}

/** Auto-init every `[data-liquid-glass]` element under `root`. */
export function initLiquidGlass(root = document) {
  return Array.from(root.querySelectorAll('[data-liquid-glass]')).map((el) =>
    createLiquidGlass(el, {
      interactive: el.hasAttribute('data-interactive'),
      blur: Number(el.dataset.blur) || undefined,
      saturation: Number(el.dataset.saturation) || undefined,
    }),
  );
}

/* ---------------------------- Web Component ------------------------------ */

class LiquidGlassElement extends HTMLElement {
  static get observedAttributes() {
    return ['blur', 'saturation', 'displacement', 'interactive'];
  }
  connectedCallback() {
    this.apply();
  }
  attributeChangedCallback() {
    this.apply();
  }
  apply() {
    createLiquidGlass(this, {
      interactive: this.hasAttribute('interactive'),
      blur: Number(this.getAttribute('blur')) || undefined,
      saturation: Number(this.getAttribute('saturation')) || undefined,
      displacement: this.getAttribute('displacement') || undefined,
    });
  }
}

if (!customElements.get('liquid-glass')) {
  customElements.define('liquid-glass', LiquidGlassElement);
}

if (typeof window !== 'undefined') {
  window.LiquidGlassUI = { createLiquidGlass, initLiquidGlass, LiquidGlassElement };
}

/**
 * Usage (plain HTML — requires liquid-glass.css + the displacement map asset):
 *
 *   <liquid-glass blur="14" saturation="1.3" interactive>
 *     <nav>…floating glass toolbar…</nav>
 *   </liquid-glass>
 *
 * The displacement refraction is applied ONLY where `backdrop-filter: url()`
 * is supported (the CSS @supports gate) — elsewhere it's a clean blur glass.
 */
