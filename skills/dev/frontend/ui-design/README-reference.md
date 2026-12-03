# UI Design Skill Library

21 single-trend UI skills, each following the same measured format: a 19-section
`SKILL.md` (audited WCAG palette, URL References verified in-session, line-verified
Code References) + implementation in **CSS + React TSX + universal JS (vanilla +
Web Component)** + a self-contained master demo (`examples/index.html`, zero
dependencies). Corpus research mined from live repos lives in each skill's
`research/` folder.

The writing format comes from `uploads/SKILL_TEMPLATE.md`.

## The skills

| # | Skill | Folder | Core idea (its first law) |
|---|---|---|---|
| 1 | Glassmorphism | `glassmorphism-skill/` | Translucent frosted panels over vivid backdrops — blur + border hairlines |
| 2 | Neumorphism | `neumorphism-skill/` | Soft extrusion on one monochrome base — and its measured WCAG failure mode |
| 3 | Liquid Glass | `liquid-glass-skill/` | Refractive, dynamic glass (Apple's Liquid Glass school) |
| 4 | Claymorphism | `claymorphism-skill/` | Inflated floating clay surfaces + inset highlight shadows |
| 5 | Skeuomorphism | `skeuomorphism-skill/` | Real-world material imitation — the modern restraint rules |
| 6 | Bento Grid | `bento-grid-skill/` | Modular asymmetric card grids with deliberate weighting |
| 7 | Spatial UI | `spatial-ui-skill/` | visionOS layout: depth, planes, and comfortable viewing distance |
| 8 | Maximalism | `maximalism-skill/` | More is more — controlled clash of color, type, and ornament |
| 9 | Minimalism | `minimalism-skill/` | Reduction with hierarchy — whitespace as structure |
| 10 | Flat Design | `flat-design-skill/` | 2D honesty: solid fills, no depth cues, clarity first |
| 11 | Liquid Cursor Reveal | `liquid-cursor-reveal-skill/` | Cursor-driven reveals and fluid pointer-reactive masks |
| 12 | Parallax Scrolling | `parallax-scrolling-skill/` | Layered 2.5D scroll translation (no camera, only offsets) |
| 13 | Aurora UI | `aurora-ui-skill/` | Diffuse gradient atmosphere — unsourced, soft washes |
| 14 | Holographic UI | `holographic-ui-skill/` | Rainbow diffraction, iridescent foils, spectral edges |
| 15 | Magazine Grid | `magazine-grid-skill/` | Editorial layout systems: columns, baselines, pull quotes |
| 16 | Neubrutalism | `neubrutalism-skill/` | Hard borders, raw shadows, unapologetic contrast |
| 17 | Retro-Futurism | `retro-futurism-skill/` | CRT chrome, scanlines, and tomorrow-as-imagined-yesterday |
| 18 | Progressive Blur | `progressive-blur-skill/` | Depth-of-field blur bands (iOS-style progressive chrome) |
| 19 | Soft Realism | `soft-realism-skill/` | visionOS physicality: soft materials under ONE key light, squish presses, CSS shader orb |
| 20 | Interactive 3D | `interactive-3d-skill/` | Depth is information: scroll cameras, orbit carousels, glb/fbx model tier, frame budgets |
| 21 | Light Ray | `light-ray-skill/` | Sourced light: god-ray discs, spotlight cards, sweeps, beacons — under a luminance budget |

## How to use a skill

1. Open `<skill>/SKILL.md` — front matter tells the agent when it triggers.
2. Implement from `examples/` (`.css` is framework-free; `.tsx` and `.js` emit the
   same class names and custom properties, so any port drives the same stylesheet).
3. Open `examples/index.html` for the real visual practice — fully offline.
4. Check the trend's measured laws before deviating (contrast tables, motion
   budgets, and flash limits are baked into each SKILL.md's Verification section).

## Pairings worth remembering

- `neumorphism-skill` ↔ `soft-realism-skill` — the gray extrusion vs pigmented
  materials with real contrast (the hybrid-law fix).
- `aurora-ui-skill` ↔ `light-ray-skill` — diffuse washes vs sourced, discrete rays.
- `spatial-ui-skill` + `soft-realism-skill` + `interactive-3d-skill` — the visionOS
  stack: layout system, material behavior, camera/depth.
- `glassmorphism-skill` / `liquid-glass-skill` — translucency; never mix with
  matte material skills in one scene.
