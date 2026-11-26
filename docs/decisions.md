# Architectural & Design Decisions — Themis

## 1. Radical Elimination of AI Slop
| Conventional Slop Pattern | Themis Human-Crafted Solution | Reason |
|---|---|---|
| Floating glowing spheres / neon blobs | Real-time procedural 3D **Adolat Mezoni (Scales of Justice)** with burnished brass PBR materials, key/fill lighting, and contact shadow | Justice is about balance, weight, and evidence. A scale is the authentic ancient and modern instrument of law. |
| Purple / indigo SaaS gradient background | Warm antique parchment (`#FAF7F2`), deep sovereign navy (`#0C1929`), and burnished bronze accents | Evokes the dignity of high judicial chambers, authentic Uzbekistan legal codices, and constitutional solemnity. |
| Centered generic hero with 3 identical cards | Asymmetrical 7/5 editorial layout with live interactive inquiry dispatch and integrated 3D interactive judicial plinth | Guides the visitor directly into solving their legal crisis without filler. |
| Generic card grids with soft blurry box-shadows | Tactile legal folios with 1px hairlines, deckle-edge paper borders, and crisp mechanical drop-shadows | Simulates physical law documents and dossiers resting on an advocate's desk. |
| Fake customer testimonials / fake star reviews | Verified advocate dossiers with official Ministry of Justice license numbers (`#ADV-xxxx`), chamber affiliations, and direct statutory citations from Lex.uz | Trust in legal matters requires verifiable state credentials, not marketing fluff. |
| Standard Inter font on everything | Editorial serif display pairing with high-contrast weight hierarchy, balanced by clean humanist reading body text and tabular monospace article references | Establishes authoritative legal pedigree and constitutional gravity. |

## 2. 3D Engineering & Performance Architecture
- **Procedural 3D Canvas:** Rather than downloading heavy 10MB GLB assets that slow mobile networks, the *Adolat Mezoni* scale is procedurally assembled using optimized Three.js geometries (lathed central pillar, balanced crossbeam, suspended brass pans, suspension chains).
- **Zero Asset Latency:** Instantly renders at 0ms network asset penalty.
- **Battery & Performance Guard:**
  - Capped DPR at 2.0 (1.5 on low power).
  - Paused when not visible via `IntersectionObserver`.
  - Full touch-action passthrough so vertical scrolling is completely unhindered on mobile devices.
  - Complete WebGL resource disposal on component unmount (`geometry.dispose()`, `material.dispose()`, `renderer.dispose()`).

## 3. Strict Uzbekistan Civic & Legal Authenticity
- Every legal quote is rooted in the Constitution of the Republic of Uzbekistan (Modda 28: Aybsizlik prezumpsiyasi, Modda 55: Har kimga malakali yuridik yordam olish huquqi kafolatlanadi).
- Sovereign motto: *"Kuch adolatdadir"* (Amir Temur's timeless maxim).
- Real statutory codes: Fuqarolik Kodeksi (FK), Jinoyat Kodeksi (JK), Oila Kodeksi (OK), Mehnat Kodeksi (MK), Soliq Kodeksi (SK).
- All pricing explicitly formatted in Uzbekistan So'm (`so'm`) with transparent escrow assurance.

