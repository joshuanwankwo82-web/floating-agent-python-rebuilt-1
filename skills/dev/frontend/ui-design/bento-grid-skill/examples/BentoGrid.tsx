/**
 * BentoGrid.tsx — compartmentalized feature layout for React 18+.
 *
 * Pairs with examples/bento.css. CSS owns the grid math (tokens, maps,
 * breakpoints); these components own the ONE law of bento layout:
 *
 *   DOM order = reading order. The grid map is visual-only.
 *   (CSS Grid spec: placement for logical reordering is non-conforming;
 *   WCAG 1.3.2 / 2.4.3, technique C27. MDN: "tab through the section.")
 *
 * Reuse as-is: stable API. Adapt `as` typing to your polymorphic helper.
 */
import { forwardRef, type ElementType, type HTMLAttributes, type ReactNode } from 'react';

export type BentoFootprint = 'cell' | 'wide' | 'tall' | 'hero' | 'banner';
/** Named-area mode only; omit for span-based flow. */
export type BentoArea = 'hero' | 'stat1' | 'stat2' | 'media' | 'quote' | (string & {});

export interface BentoGridProps extends HTMLAttributes<HTMLElement> {
  /** Semantics first: a feature showcase is a <section>, a dashboard a <ul>. */
  as?: ElementType;
  /** Named-areas composition mode (CSS map); omit for span-flow layout. */
  named?: boolean;
  children: ReactNode;
}

export interface BentoCellProps extends HTMLAttributes<HTMLElement> {
  as?: ElementType;
  /** 1x1 (default) · wide 2x1 · tall 1x2 · hero 2x2 (ONE per grid) · banner */
  footprint?: BentoFootprint;
  /** Named-area claim (only when the parent grid uses `named`). */
  area?: BentoArea;
  /** Links render as a single cell-level anchor — one focus target per tile. */
  children: ReactNode;
}

const footprintClass: Record<BentoFootprint, string> = {
  cell: 'bento__cell',
  wide: 'bento__cell bento__cell--wide',
  tall: 'bento__cell bento__cell--tall',
  hero: 'bento__cell bento__cell--hero',
  banner: 'bento__cell bento__cell--banner',
};

export const BentoGrid = forwardRef<HTMLElement, BentoGridProps>(function BentoGrid(
  { as: Tag = 'section', named = false, className = '', children, ...rest },
  ref,
) {
  return (
    <Tag ref={ref} className={['bento', named && 'bento--named', className].filter(Boolean).join(' ')} {...rest}>
      {children}
    </Tag>
  );
});

export const BentoCell = forwardRef<HTMLElement, BentoCellProps>(function BentoCell(
  { as: Tag = 'div', footprint = 'cell', area, className = '', children, ...rest },
  ref,
) {
  return (
    <Tag
      ref={ref}
      className={[footprintClass[footprint], area && `bento__cell--${area}`, className]
        .filter(Boolean)
        .join(' ')}
      {...rest}
    >
      {children}
    </Tag>
  );
});

/**
 * Usage — author cells in MOBILE READING order:
 *
 *   <BentoGrid named aria-label="Product highlights">
 *     <BentoCell area="hero"  footprint="hero">…story…</BentoCell>
 *     <BentoCell area="stat1">…one metric…</BentoCell>
 *     <BentoCell area="stat2">…one metric…</BentoCell>
 *     <BentoCell area="media" footprint="wide">…image + scrim caption…</BentoCell>
 *     <BentoCell area="quote" footprint="wide">…pull quote…</BentoCell>
 *   </BentoGrid>
 *
 * Rules enforced by convention (see SKILL.md):
 *  - One idea per cell; no paragraphs in 1x1 tiles.
 *  - Exactly one hero (2x2) per grid; closed set — no infinite append.
 *  - Interactive tiles are ONE link (cell-level), never a link + buttons.
 *  - Never grid-auto-flow: dense with interactive cells (focus jumps DOM-
 *    order while eyes follow the map — the classic bento a11y failure).
 */
