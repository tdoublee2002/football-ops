# M2 registration release candidate

[390 × 844](docs/design/reviews/m2/home-390.png) · [360 × 800](docs/design/reviews/m2/home-360.png) · [Canonical A1](docs/design/references/01-matchday-a1.png).

Both home captures use approved test accounts and persisted PostgreSQL data in a local browser environment. The prepared match has a proposed time, 21 confirmed participants and one waiting participant. The status, count and queue reflect the database while retaining the approved A1 hero, full-width white surface and Option D action. Review this candidate before releasing it to real players.

# Matchday A1 · Option D

Each comparison shows the previous home, revised home and registration sheet with three guests. Chrome used 100% zoom, DPR 1 and the booked fixture.

| CSS viewport | CTA to nav gap | Nav bottom | Capture |
|---|---:|---:|---|
| 320 × 568 | 11px | 564px | [Review](docs/design/reviews/a1/option-d/320.png) |
| 360 × 800 | 46px | 719px | [Review](docs/design/reviews/a1/option-d/360.png) |
| 390 × 844 | 52px | 757px | [Review](docs/design/reviews/a1/option-d/390.png) |
| 430 × 932 | 59px | 799px | [Review](docs/design/reviews/a1/option-d/430.png) |

At 390px the panel and CTA start about 10px and 12px above the scaled canonical reference respectively. The single registration CTA and two-item dock reflect Option D. [Reference comparison](docs/design/reviews/a1/option-d/reference.png).

DevTools verified the mobile type values below and official Thai and English font binaries. No measured text clipped or overflowed horizontally. The short viewport scrolls to the fixture caption. Each viewport exercised self plus three guests, one waitlisted guest, withdrawal of self and promotion of the remaining guest. The sheet retained a reachable submit footer when the viewport height was reduced by 280px with an input focused. Physical keyboards and Safari remain unverified. Registration is in-memory fixture state and resets on reload.

# Previous typography review

[Before and after at 390 × 844](docs/design/reviews/a1/typography-390-before-after.png) · [Before and after at 360 × 800](docs/design/reviews/a1/typography-360-before-after.png) · [Canonical A1 alongside the 390px capture](docs/design/reviews/a1/comparison-390.png).

Both columns in each before-and-after pair are actual Chrome captures of the same booked fixture at 100% zoom and one output pixel per CSS pixel. The reference comparison preserves the original A1 aspect ratio.

## Computed typography

Chrome DevTools reported the same final values at both requested widths. Sizes and line heights are in CSS pixels.

| Role | Size | Weight | Line height |
|---|---:|---:|---:|
| Wordmark | 26 | 700 | 39 |
| Matchday | 40 | 700 | 54 |
| Date | 26 | 700 | 39 |
| Roster heading | 18 | 700 | 27 |
| Capacity | 32 | 700 | 41.6 |
| Body | 16 | 400 | 24 |
| Secondary | 14 | 400 | 21 |
| Status | 13 | 400 | 19.5 |
| Join button | 16 | 700 | 24 |
| Caption | 12 | 400 | 18 |

At 390px, the previous hero and date measured 48.36px and 33.74px. At 360px they measured 44.64px and 31.14px. The previous wordmark was 28/700, capacity was 36/700 and status was 14/700 at both widths.

Chrome reported custom glyphs for the sampled Thai, English and mixed text. The date used both loaded faces. Served file hashes matched the self-hosted LINE Seed Sans TH and LINE Seed Sans Regular and Bold WOFF2 files. Tracking was normal. Thai marks remained visible in the captures and the measured text fit its containers.

## Layout and controls

| CSS viewport | Sheet top, before → after | Join button top, before → after | Final CTA-to-nav gap | Final nav bottom |
|---|---:|---:|---:|---:|
| 390 × 844 | 267 → 257 | 647 → 596 | 34 | 745 |
| 360 × 800 | 252 → 235 | 619 → 566 | 30 | 706 |

At 390px, the white panel starts about 6px above the scaled reference and the join button about 7px above it. The new heading sizes follow the approved mobile scale. The reference includes device chrome and a decorative handle. The app uses the full browser viewport.

The nav stayed fully visible, clear of the CTA. Chrome also verified no horizontal overflow at 320 × 625 and 430 × 932. The roster opened with 18 entries. Join, guest, notification and profile controls opened and dismissed their existing preview notices at all four sizes. Physical iOS Safari was outside this browser check.
