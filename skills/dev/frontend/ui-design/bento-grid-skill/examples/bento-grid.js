/**
 * bento-grid.js — bento grid, universal framework ports (vanilla + Web Component).
 *
 * Pairs with examples/bento.css (style source of truth — light-DOM WC).
 * Doctrine carried over (SKILL.md): DOM order IS the reading order (the W3C
 * C27 doctrine — visual placement via grid areas never reorders meaning),
 * dense flow is banned with interactive cells (focus-order chaos), scrim
 * contrast baked into tokens.
 *
 * Framework map: React → BentoGrid.tsx; plain HTML/Vue/Svelte/Angular →
 * <bento-grid> + <bento-cell>; imperative → createBentoGrid / initBento.
 */

/* ------------------------------ vanilla engine --------------------------- */

/**
 * Enhance a container as a bento grid.
 * @param {HTMLElement} el - gets .bento; author marks up cells as children
 * @param {{named?: boolean, columns?: number}} [opts]
 */
export function createBentoGrid(el, opts = {}) {
  el.classList.add('bento');
  if (opts.named) el.classList.add('bento--named');
  if (opts.columns) el.style.setProperty('--bento-cols', String(opts.columns));
  // C27 doctrine guard: dense auto-flow with interactive children is the
  // focus-order failure — refuse it loudly instead of shipping it.
  const interactive = el.querySelector('a, button, input, select, textarea, [tabindex]');
  if (el.classList.contains('bento--dense') && interactive) {
    console.warn('[bento] dense flow with interactive cells breaks tab order — removed (see SKILL.md / C27).');
    el.classList.remove('bento--dense');
  }
  return {
    el,
    destroy() { el.classList.remove('bento', 'bento--named'); el.style.removeProperty('--bento-cols'); },
  };
}

/**
 * Enhance a cell: visual placement via grid-area, DOM order untouched.
 * @param {HTMLElement} el
 * @param {{area?: string, span?: number, rowSpan?: number}} [opts]
 */
export function createBentoCell(el, opts = {}) {
  el.classList.add('bento__cell');
  if (opts.area) el.style.gridArea = opts.area;          // named area
  if (opts.span) el.style.gridColumn = `span ${opts.span}`;
  if (opts.rowSpan) el.style.gridRow = `span ${opts.rowSpan}`;
  return {
    el,
    destroy() { el.classList.remove('bento__cell'); el.style.removeProperty('grid-area', 'grid-column', 'grid-row'); },
  };
}

/** Auto-init: container `[data-bento]`, cells `[data-area]`/`[data-span]`. */
export function initBento(root = document) {
  const grids = [];
  root.querySelectorAll('[data-bento]').forEach((el) => {
    grids.push(createBentoGrid(el, { named: el.hasAttribute('data-named'), columns: Number(el.dataset.bento) || undefined }));
    el.querySelectorAll(':scope > [data-area], :scope > [data-span]').forEach((cell) =>
      createBentoCell(cell, { area: cell.dataset.area, span: Number(cell.dataset.span) || undefined, rowSpan: Number(cell.dataset.rowSpan) || undefined }),
    );
  });
  return grids;
}

/* ---------------------------- Web Components ----------------------------- */

class BentoGridElement extends HTMLElement {
  connectedCallback() {
    createBentoGrid(this, { named: this.hasAttribute('named'), columns: Number(this.getAttribute('columns')) || undefined });
  }
}
class BentoCellElement extends HTMLElement {
  static get observedAttributes() { return ['area', 'span', 'row-span']; }
  connectedCallback() { this.apply(); }
  attributeChangedCallback() { this.apply(); }
  apply() {
    createBentoCell(this, {
      area: this.getAttribute('area') || undefined,
      span: Number(this.getAttribute('span')) || undefined,
      rowSpan: Number(this.getAttribute('row-span')) || undefined,
    });
  }
}
if (!customElements.get('bento-grid')) customElements.define('bento-grid', BentoGridElement);
if (!customElements.get('bento-cell')) customElements.define('bento-cell', BentoCellElement);

if (typeof window !== 'undefined') {
  window.BentoUI = { createBentoGrid, createBentoCell, initBento, BentoGridElement, BentoCellElement };
}

/**
 * Usage (plain HTML — requires bento.css):
 *
 *   <bento-grid named columns="4">
 *     <bento-cell area="hero">…</bento-cell>
 *     <bento-cell span="2" row-span="2">…</bento-cell>
 *     <bento-cell>…</bento-cell>
 *   </bento-grid>
 *
 * The grid-area attribute moves the CELL visually; the DOM order above is
 * still what a screen reader and Tab read — keep it the reading order.
 */
