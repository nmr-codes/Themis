# Motion Storyboard & Coverage Matrix — Themis

## Motion Personality & Tokens
- **Personality:** *Architectural Dignity & Mechanical Precision*
- **Primary Easing:** `cubic-bezier(0.16, 1, 0.3, 1)` (expo out — swift acceleration, dignified deceleration)
- **Secondary Easing:** `cubic-bezier(0.25, 1, 0.5, 1)` (smooth editorial settle)
- **Spring Parameters:** `stiffness: 260`, `damping: 24`, `mass: 0.8` (for tactile mechanical interactions)
- **Duration Scale:**
  - Micro (toggles, button press, hover ticks): `120ms`
  - Medium (drawers, tabs, card tilts, accordion expands): `320ms`
  - Macro (scene transitions, 3D scale balance settling): `800ms - 1000ms`

---

## Section-by-Section Storyboard

### Scene 1: Sadr (The High Chamber & Interactive Scales Hero)
- **What Enters:**
  1. Hairline top margin rules slide in from edges (`250ms`).
  2. Constitutional heading *"Adolat — davlatning eng oliy burchidir"* reveals via vertical line mask clip (`450ms`, stagger `80ms`).
  3. Interactive 3D *Adolat Mezoni* (Scales of Justice) canvas settles into equilibrium with subtle rotational inertia (`900ms`).
- **What Moves on Input / Pointer:**
  - Mouse movement over the hero creates subtle damped tilt of the 3D brass scale beam (±12 degrees maximum, damped by `0.05` per frame).
  - Typing into the instant legal triage input activates a golden pulse ring around the inquiry field and slightly tips the scale toward "Qonuniy Yechim" (Legal Solution).
- **Scroll Response:**
  - The 3D scale gently rises and recedes in parallax (`transform: translateY(-15%)`) as the user scrolls into the Legal Codex.

### Scene 2: Qonunchilik Sohasi (Interactive Legal Codex)
- **What Enters:**
  - Horizontal legal branch tabs reveal with staggered hairline underlines.
  - Category codex cards reveal with crisp page-flip opacity/elevation (`300ms`).
- **Interactive Micro-Interactions:**
  - Hovering a category (e.g. *Oila huquqi*, *Ko'chmas mulk*, *Jinoyat himoyasi*) illuminates the bronze foil border, raises the card by `3px`, and projects a crisp cast paper shadow.
  - Clicking a category filters the triage drawer and smoothly transitions the statutory citation preview.

### Scene 3: Advokatlar Palatasi (Physical Advocate Dossiers)
- **What Enters:**
  - Dossier cards slide horizontally into view with a physical ledger stagger (`80ms` interval).
- **Interactive Micro-Interactions:**
  - 3D mouse tilt on dossier cards: card rotates along X and Y axes (±6 degrees), revealing an authentic metallic sheen highlight moving across the `#ADV-xxxx` license seal.
  - Hovering the "Bog'lanish" (Consult) button triggers a tactile label slide and brass key-turn icon translation.

### Scene 4: Sun'iy Intellekt Tahlilxonasi (AI Legal Triage Workbench)
- **What Enters:**
  - Ruled workbench container unfolds like a folded parchment brief.
- **Interactive Micro-Interactions:**
  - Typing inquiries: instant token boundary analysis generates live Lex.uz citation tags that slide in from the right rail.
  - Submitting inquiry: simulated wax seal stamp animation compresses the memorandum header with official Adliya registry status.

### Scene 5: Kafolat & Xulosa (Closing Covenant & Footer)
- **What Enters:**
  - Oversized watermark *"KUCH ADOLATDADIR"* slowly reveals with soft gold luminescence.
  - Escrow assurance ledger numbers count into place with tabular numeric precision.

---

## Motion Coverage Matrix

| Component / Scene | Idle / Ambient | Hover (Fine Pointer) | Focus-Visible | Active / Press | Loading / Processing | Success / Result | Reduced Motion |
|---|---|---|---|---|---|---|---|
| **3D Scales of Justice** | Slow breathing balance (±1.5° oscillation) | Pointer-following beam tilt (damping 0.05) | Outline focus ring around canvas wrapper | Direct pointer pan tilt | Gentle equilibrium spin | Balances toward green justice indicator | Static balanced scale, no oscillation |
| **Instant Triage Input** | Subtle paper border | Bronze hairline border glow | 2px bronze offset outline | Scale down 0.995 | Progress track fill across border | Memorandum card slides up | Instant border color change |
| **Legal Codex Cards** | Hairline rule border | Card translates -3px, shadow sharpens | 2px solid bronze outline | Translate 0px, shadow collapses | Skeleton pulse | Active category tab highlighted | Instant background tint |
| **Advocate Dossier Cards**| Static paper finish | 3D perspective tilt (±6°) + foil light sheen | High-contrast 2px outline | Compress -2px | Spinner on consultation booking | Confirmation toast slides in | No tilt, flat outline |
| **Primary Buttons** | Crisp solid bronze | Label slide up + arrow glide right | 2px offset ring (contrast > 4:1) | Depress 2px into hard shadow | Label swaps to spinner | Checkmark SVG draw (`200ms`) | Instant color swap |
| **Persona Switcher** | Fixed top utility bar | Pill background shift | Standard focus ring | Tactile press down | Instant switch | Active role pill highlighted | Instant switch |
| **Lex.uz Citation Badges** | Ruled mono tag | Accent bronze underline | Outline 1px | Scale 0.98 | N/A | External link indicator glides | Instant underline |

---

## Animation Stack
- **Selected Stack:** Vanilla Three.js (`three`) for the real-time 3D Scales of Justice + Native CSS Transitions / Keyframes + React State for micro-interactions and tactile physics.
- **Justification:** Zero unnecessary bundle bloat. Three.js gives us 100% fine-grained control over procedural PBR materials, shadows, and canvas lifecycle without version incompatibilities, while CSS transforms handle the 60fps DOM animations with zero jank.

