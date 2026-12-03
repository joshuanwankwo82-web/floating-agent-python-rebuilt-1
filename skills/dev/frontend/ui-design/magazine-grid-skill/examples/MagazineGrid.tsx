/**
 * MagazineGrid.tsx — Skill #16: Magazine / Editorial Grid (React port)
 *
 * DOM ORDER IS READING ORDER: grid-area placement moves pixels, never
 * meaning. Render stories in the order a reader should meet them — lead,
 * quote, secondaries, band — and let CSS place them visually. No pointer
 * engine here: editorial motion is hover color, nothing else.
 */
import type { HTMLAttributes, ReactNode } from 'react';

export interface MagazineFrontProps extends HTMLAttributes<HTMLDivElement> {}

/**
 * The 12-column front page. Children are placed by their own `magArea`
 * prop, which maps to the named template areas in magazine-grid.css
 * (lead / quote / s1 / s2 / p1–p4 / picks). Keep DOM order = reading order.
 */
export function MagazineFront({ children, ...rest }: MagazineFrontProps) {
  return (
    <div className="mag-front" {...rest}>{children}</div>
  );
}

export interface StoryProps extends HTMLAttributes<HTMLElement> {
  /** Named grid area: lead | quote | s1 | s2 | p1..p4 | picks. */
  magArea: string;
  kicker: string;
  headline: string;
  deck?: string;
  byline?: string;
  /** Body paragraphs; the first one receives the drop cap. */
  children?: ReactNode;
}

/**
 * One story. Rendered in document flow — the CSS grid decides where it
 * lands visually. Kickers are real text (not images), headlines are h3
 * under the masthead h1, decks obey the 66ch measure.
 */
export function Story({
  magArea, kicker, headline, deck, byline, children, ...rest
}: StoryProps) {
  return (
    <article className={`mag-story mag-${magArea}`} {...rest}>
      <p className="mag-kicker">{kicker}</p>
      <h3 className="mag-headline">{headline}</h3>
      {deck ? <p className="mag-deck">{deck}</p> : null}
      {byline ? <p className="mag-byline">By <b>{byline}</b></p> : null}
      {children}
    </article>
  );
}

/**
 * Feature variant: same anatomy; the `magArea="lead"` class is what scales
 * the headline. Add className="mag-dropcap" to the opening paragraph to
 * trigger the ::first-letter / initial-letter treatment.
 */
export function FeatureStory(props: StoryProps) {
  return <Story {...props} />;
}

export interface PullQuoteProps extends HTMLAttributes<HTMLElement> {
  /** Real text lifted from the article — never fabricated teaser copy. */
  quote: string;
  attribution: string;
}

/**
 * Straddling pull quote: figure > blockquote > figcaption so the quote
 * and its source are one accessible unit at the grid intersection.
 */
export function PullQuote({ quote, attribution, ...rest }: PullQuoteProps) {
  return (
    <figure className="mag-quote mag-pullquote" {...rest}>
      <blockquote>
        <p>{quote}</p>
      </blockquote>
      <figcaption>— {attribution}</figcaption>
    </figure>
  );
}

export interface FigureProps extends HTMLAttributes<HTMLElement> {
  /** Caption rides a paper plate over the artwork (the caption-plate law). */
  caption: string;
  art?: ReactNode;
}

export function MagazineFigure({ caption, art, ...rest }: FigureProps) {
  return (
    <figure className="mag-fig" {...rest}>
      <div className="mag-art" aria-hidden="true">{art}</div>
      <figcaption className="mag-figcap">{caption}</figcaption>
    </figure>
  );
}

export interface PicksRailProps extends HTMLAttributes<HTMLElement> {
  items: { title: string; href: string }[];
}

/**
 * Editor's picks: sticky rail on desktop, scroll-snap strip on phones
 * (CSS decides; this component just ships the semantics — nav > ol > li).
 */
export function PicksRail({ items, ...rest }: PicksRailProps) {
  return (
    <nav className="mag-picks mag-rail" aria-label="Editor's picks" {...rest}>
      <h2 className="mag-rail__title">Editor's picks</h2>
      <ol>
        {items.map((item, i) => (
          <li key={item.href}>
            <a href={item.href}>
              <span className="mag-rail__n" aria-hidden="true">{i + 1}</span>
              {item.title}
            </a>
          </li>
        ))}
      </ol>
    </nav>
  );
}

/**
 * Usage (DOM order = reading order):
 *   <MagazineFront>
 *     <Story magArea="lead" kicker="Feature" headline="…" deck="…" byline="…">…</Story>
 *     <PullQuote quote="…" attribution="…" />
 *     <Story magArea="s1" kicker="Cities" headline="…" deck="…" byline="…" />
 *     <Story magArea="s2" kicker="Design" headline="…" deck="…" byline="…" />
 *     <Story magArea="p1" … /> … <Story magArea="p4" … />
 *     <PicksRail items={[{ title: '…', href: '#…' }]} />
 *   </MagazineFront>
 */
