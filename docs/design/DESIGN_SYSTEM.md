# Electric Club — confirmed visual direction

Working title `ไอ้ลัค` (temporary; centralized app-name config), A1 Matchday First, mobile-first PWA. References: Playtomic (clean vivid sports utility), Gentler Streak (friendly character), Apple Invites (layered glass), Bevel (soft dimensional details). No grass green as brand, no deep muted/pale palettes, no enterprise dashboard as player home, no generic AI-looking gradients/cards. Blue hero + white content panel, curved surfaces, subtle shadows, glass-inspired floating navigation. Product name can change without repository/infrastructure rename.

## Tokens (design baseline)
| Token | Value |
|---|---|
| brand | #345BFA Electric Blue |
| accent | #C9D8FF Soft Blue |
| ink | #18202D |
| surface | #FFFFFF |
| canvas | #F4F6FA |
| success | #15805A |
| warning | #A65D08 |
| danger | #D64545 |
| information | #345BFA |

White/neutrals ~65%, brand ~25%, accent ~10% on home, flexible guideline. Use semantic status text/icons, never color alone. Check contrast of all actual foreground/background pairs (including secondary text and glass); darken semantic/secondary tokens as needed for WCAG without changing brand direction. Proposed secondary text `#667085` (rather than lighter mockup gray). No green decoration; green only success semantics.

Typography: The root layout self-hosts the official LINE Seed Sans and LINE Seed Sans TH Regular (400) and Bold (700) WOFF2 files with next/font/local. The Thai face covers U+0E00–U+0E7F and the English face supplies Latin letters, Western digits and shared punctuation. The global Tailwind sans family and typography tokens are defined in frontend/src/app/globals.css. The Matchday mobile scale uses wordmark and date 26/700, hero 40/700, section heading 18/700, capacity 32/700, body 16/400, button 16/700, secondary 14/400, status 13/400 and caption 12/400. Use normal tracking and tabular numerals where supported. Thai line heights must avoid clipped tone marks. Use 4px scale: 4,8,12,16,20,24,32,40,48. Page padding 20; card 16–20; sections 24–32. Radius small 8, input 16, card 24, sheet 32, pills full. Min touch target 44x44px, safe-area padding, keyboard and focus support.

```css
--shadow-sm: 0 2px 6px rgb(24 32 45 / 5%);
--shadow-md: 0 4px 16px rgb(24 32 45 / 8%);
--shadow-lg: 0 8px 32px rgb(24 32 45 / 12%);
--shadow-primary: 0 6px 18px rgb(52 91 250 / 24%);
```

## Materials
1. Every Electric Blue page header uses the same right-cropped football pitch outline from `frontend/public/matchday/pitch.svg`. Login and Matchday use the taller composition. Compact headers show a cropped portion behind their existing content.
2. White solid content surface overlapping hero, rounded upper corners. Main panel is normal page content, not necessarily draggable; do not show drag handle if inert (proposed accessibility refinement).
3. Soft elevation on actions and selected cards. Avoid cards within cards unless needed.
4. On Matchday A1, reserve glass for the floating navigation and circular notification button. Keep the date, roster, avatar chips, primary CTA, and full-width white sheet on solid surfaces. Use a lightweight rim and let the electric-blue pitch show through the notification control. For the two glass controls use backdrop-filter, translucent fill, subtle rim highlight, shadow, solid fallback when unsupported or reduced transparency. Native Apple Liquid Glass refraction not promised; test iOS Safari performance/contrast. Keep important text on opaque surfaces.

## Components
Base UI headless primitives, Motion for meaningful transitions (CSS for simple animation), Lucide icons, Tailwind 4 CSS custom-property tokens. Custom visual layer, not default shadcn/MUI theme. Primary pill blue/white, secondary white/blue outline or soft blue; 48–52px height. Joined state clear and reversible via withdrawal sheet. Capacity progress and avatar stack with textual counts. Use actual Facebook profile photos only if available/allowed; fallback initials. User-facing text Thai; technical labels may be English where agreed (Matchday., Action Center). Semantic badges minimal; clear loading, empty, errors, pending, disabled and focus states. Motion: press 120–150ms, state 200–250ms, progress 300–400ms, bottom sheet ~350ms. Respect reduced motion. Do not block actions unnecessarily with animation.

## Reference and visual gate (V2)
Use [`references/README.md`](references/README.md) as the visual reference index. **`references/01-matchday-a1.png` is the canonical S03 target**, reconstructed from the approved Round 8 design; `matchday.svg` is its compatibility alias. `22-component-materials.png` supplies component-level details. Other screen PNG/SVG pairs are supporting variants, not alternate themes. Follow the visual acceptance gate in the reference index before marking frontend work done. Use real responsive components, not flattened image backgrounds. Static reference chrome is presentation only. The reference images predate the webfont integration. The shipped fonts carry the [LINE attribution and SIL OFL 1.1 license](../../frontend/public/licenses/LINE-Seed.txt). Native glass is not promised.
