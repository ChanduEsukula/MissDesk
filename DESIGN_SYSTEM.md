# MissDesk design system

The folded M in [mark.svg](frontend/public/mark.svg) doubles as the favicon. Its paired vertical strokes frame a smaller document fold. The hero repeats the same silhouette in white across the transparent document stack.

[style.css](frontend/style.css) defines the palette, type, spacing, elevation and responsive rules. Geist Variable carries body and interface text. Instrument Serif italic highlights a single phrase or name. Local font packages supply Latin glyphs. Use system monospace for tools and identifiers.

| Token | Light | Dark | Role |
|---|---|---|---|
| --bg | #f6faf8 | #071812 | Canvas |
| --paper | #fff | #102821 | Reading surfaces |
| --ink | #0b251e | #f1fff9 | Primary text |
| --green | #006b54 | #65efc3 | Emphasis |
| --mint | #dff5ed | #153f34 | Selected or contextual content |

Use 8 px increments with 4 px optical adjustments. Reserve glass for navigation, the composer and overlays. Keep citation excerpts and notices on solid backgrounds. Pair warning colors with explicit labels. Evidence status comes from the verifier. A source count cannot establish claim support.

Shared controls include Brand, Theme, Metrics, Dialog and Official. Use buttons for commands, anchors for destinations and native disclosure controls for secondary details. Use the destructive style only for actions such as cancellation. At 960 px navigation moves into a modal. At 740 px the landing grid and question cards stack.

Design references included [Apple materials](https://developer.apple.com/design/human-interface-guidelines/materials), [Linear mobile navigation](https://linear.app/changelog/2025-10-16-mobile-app-redesign) and [Awwwards mobile guidelines](https://www.awwwards.com/mobile-excellence-guidelines.pdf).
