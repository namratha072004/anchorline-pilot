# Design decisions (17 Dec 2026)

Tokens: palette and fonts follow `design-refs/reference-owner-dashboard.md`; our own words and data everywhere.

| Screen | Layout built | Components | States |
|---|---|---|---|
| All pages | Navy header (anchor mark, name, 4 nav pills with a sub-label, theme toggle), latest-decisions strip, footer disclaimer | `NavLinks`, `Ticker`, `ThemeToggle` | Ticker hidden if there are no decisions yet; paused on hover; no motion for reduced-motion users |
| /anand | Hero (eyebrow, title, lede, pilot-day box), 4 KPI cards, sections with headings above cards | `Hero`, `Stat`, `Card` | Empty: "No completed trades yet" text kept |
| /karthik | Hero, 4 KPI cards, left "On this page" list, one section per card (trades, positions, decisions, trust, AI cost, emails, runs) | `Hero`, `Toc`, `Card` | Status line shows last run and last snapshot; failed runs stay red with text |
| /family/demo | Hero, KPI cards, sections | same | same |
| /settings | Hero-less list of rules in cards | `Card` | n/a |

Rules respected: no login; both themes; status shown with text plus colour; tables keep real headers; page works on phone (single column, no side list).
