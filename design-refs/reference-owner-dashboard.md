# Reference: owner-supplied dashboard (design only)

- **Source:** https://anchorline-pilot.vercel.app (given by the owner, 17 Dec 2026, as "the design to use").
- **How checked:** opened and read the HTML and the single stylesheet of the home page, and looked at screenshots of its three pages (Summary, Investment desk, Family view) in the dark theme. Not read: its code repository, its data sources.
- **Owner's instruction:** take the DESIGN only. Its numbers, trades, benchmark and wording are not ours and are not used.

## Ideas worth taking
1. **Navy header with a brass accent,** serif display headings (Fraunces), body in Inter, small uppercase monospace labels (JetBrains Mono). Light theme is warm paper (`#f4f2ec`), dark theme is near-black navy.
2. **A "latest decisions" strip** under the header: ticker, passed/bought chip, headline. Shows that skipping is a decision too.
3. **Hero per audience:** small mono eyebrow ("For Karthik · Investment desk"), big serif title, one-line lede, and on the right a status box with market open/closed and a 5-day pilot tracker.
4. **Four KPI cards** under the hero; the first one is highlighted with a faint brass gradient.
5. **Section headings sit above their card,** with a one-line description; a sticky "On this page" list on the left.
6. **Tables and chips:** mono uppercase column headers, tickers in mono pills, soft chips for status.

## Not taken
- Any number, trade, ticker, benchmark (S&P 500 comparison) or sentence from it. We have no benchmark feed; our baseline is the $100,000 start and a do-nothing line.
- Its "rules held" and "from news to trades" sections: new features, not design. Not requested.

## Fit with our project rules
- Light AND dark themes with a visible toggle (the reference supports both through CSS variables: same approach).
- No login. Status is never colour alone (chips carry text). Contrast checked by screenshot in both themes.
