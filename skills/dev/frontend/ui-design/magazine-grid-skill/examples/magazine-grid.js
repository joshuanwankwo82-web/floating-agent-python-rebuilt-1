/**
 * magazine-grid.js — Skill #16: Magazine / Editorial Grid (universal port)
 *
 * The layout itself is CSS-only (grid-template-areas + subgrid). This port
 * adds the two things CSS cannot do:
 *   createMagazineFront(el, opts) — registers a front grid AND runs the
 *     reading-order guard: grid-area placement must never scramble the
 *     document order a screen reader follows.
 *   initMagazine(root) / <magazine-front> / <mag-story> / <mag-pullquote> /
 *     <mag-picks>  / window.MagazineGrid
 */

/* ------------------------- front grid + order guard ------------------------ */
const AREA_ORDER = ['lead', 'quote', 's1', 's2', 'p1', 'p2', 'p3', 'p4', 'picks'];

/**
 * Reading-order guard: every element that carries a grid area must appear
 * in AREA_ORDER within its band. Warns (dev-time console) when a lead story
 * is not the first story in the DOM, or when band order inverts — visual
 * placement hides this from sighted review, but not from a screen reader.
 */
export function checkReadingOrder(frontEl) {
  const stories = frontEl.querySelectorAll('[data-mag-area]');
  const order = Array.from(stories).map((el) => el.dataset.magArea);
  const problems = [];
  const firstIdx = order.findIndex((a) => AREA_ORDER.includes(a));
  if (firstIdx !== -1 && order[firstIdx] !== 'lead') {
    problems.push(
      'DOM order: "' + order[firstIdx] + '" renders before the lead story. ' +
      'Screen readers follow the DOM, not the grid — reorder the markup.'
    );
  }
  let lastIdx = -1;
  for (const area of order) {
    const idx = AREA_ORDER.indexOf(area);
    if (idx === -1) {
      problems.push('Unknown area "' + area + '" — not in the template map.');
    } else if (idx < lastIdx) {
      problems.push('"' + area + '" inverts the reading band order.');
    } else {
      lastIdx = idx;
    }
  }
  for (const p of problems) console.warn('[magazine-grid] ' + p);
  return problems;
}

/**
 * Enhance a container into the front grid. Children keep their markup —
 * nothing is moved, wrapped, or re-parented (content never moves into
 * decoration).
 */
export function createMagazineFront(el, opts = {}) {
  el.classList.add('mag-front');
  if (opts.guard !== false) checkReadingOrder(el);
  return { el, problems: opts.guard === false ? [] : undefined };
}

/* ---------------------------- auto-init ------------------------------------ */
export function initMagazine(root = document) {
  for (const el of root.querySelectorAll('[data-magazine-front]')) {
    createMagazineFront(el, { guard: el.dataset.guard !== 'false' });
  }
}

/* ---------------------------- Web Components ------------------------------- */
class MagazineFrontElement extends HTMLElement {
  connectedCallback() {
    createMagazineFront(this, { guard: this.dataset.guard !== 'false' });
  }
}
class MagStoryElement extends HTMLElement {
  connectedCallback() {
    // Upgrade to a real article + heading skeleton once, idempotently.
    if (this.querySelector(':scope > article')) return;
    const area = this.dataset.magArea || 's1';
    this.dataset.magArea = area;
    const article = document.createElement('article');
    article.className = 'mag-story mag-' + area;
    while (this.firstChild) article.appendChild(this.firstChild);
    this.appendChild(article);
  }
}
class MagPullquoteElement extends HTMLElement {
  connectedCallback() {
    if (this.querySelector(':scope > figure')) return;
    const fig = document.createElement('figure');
    fig.className = 'mag-quote mag-pullquote';
    while (this.firstChild) fig.appendChild(this.firstChild);
    this.appendChild(fig);
  }
}
class MagPicksElement extends HTMLElement {
  connectedCallback() {
    this.classList.add('mag-picks', 'mag-rail');
    if (this.querySelector(':scope > ol')) return;
    const ol = document.createElement('ol');
    while (this.firstChild) ol.appendChild(this.firstChild);
    this.appendChild(ol);
  }
}
if (!customElements.get('magazine-front')) customElements.define('magazine-front', MagazineFrontElement);
if (!customElements.get('mag-story')) customElements.define('mag-story', MagStoryElement);
if (!customElements.get('mag-pullquote')) customElements.define('mag-pullquote', MagPullquoteElement);
if (!customElements.get('mag-picks')) customElements.define('mag-picks', MagPicksElement);

/* ---------------------------- exports -------------------------------------- */
const MagazineGrid = { createMagazineFront, checkReadingOrder, initMagazine };
export default MagazineGrid;
if (typeof window !== 'undefined') window.MagazineGrid = MagazineGrid;
