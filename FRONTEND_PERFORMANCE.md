# Frontend performance

The local Vite 8.4.4 production build reported these sizes in decimal kilobytes.

| Asset | Minified | Gzip |
|---|---:|---:|
| Entry JavaScript | 237.54 | 75.70 |
| Workspace | 33.93 | 11.86 |
| Three.js core | 556.09 | 139.66 |
| CSS | 16.69 | 5.24 |

The WOFF2 fonts add 29.40 and 22.12 kB. No runtime CDN is required. The lazy core exceeds Vite's 500 kB warning threshold. It loads on the landing route. Direct workspace links skip it. Vite also warned about unused client directives in Lucide's browser bundle. Type checking and bundling succeeded.

Headless Chrome recorded first contentful paint at 92 ms in the final loopback run. Earlier observations ranged from 112 to 1,044 ms. These are samples from a local machine, without network throttling or a controlled cache. They do not establish a field percentile or sustained frame rate.

The illustrative canvas limits redraw cadence to about 30 Hz on desktop and 20 Hz on small screens to reduce GPU use. Pixel ratio is capped at 2 and 1.25 respectively. Ordinary CSS motion follows browser scheduling. The WebGL-disabled test rendered the CSS fallback. No GPU profiling, long-session leak test or 60 FPS certification was performed.
