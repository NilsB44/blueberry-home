# Milestones

Key moments and decisions, oldest first. Add a line when something significant lands; how a
feature works belongs in the docs, not here.

## 2026-10

- 10-12 Chose a Raspberry Pi 5. Hub started: app shell, poker toolkit, language courses, file sharing.
- 10-16 Home devices get in without a login; away access over Tailscale. Tetris and the Network page.
- 10-18 Home screen with folders. Security review: DNS-rebinding guard, Dependabot, CodeQL.

## 2026-11

- 11-01 Removed the language courses and chatbot. Added the index trading helper.
- 11-09 Economy page. Plans for Pi-hole, movies and plants.
- 11-17 Pi 5 live at hub.home, updating itself every night. Bandwidth sharing: EarnApp running,
  Pawns on hold. Monthly savings added to accounts automatically every 25th.

## 2026-12

- 12-02 Decisions: away access stays Tailscale-only; Honeygain gets a phone reminder, never
  automation (bots break its terms); no broker logins on the Pi (Avanza, Nordnet stay manual),
  OKX through a read-only key; holdings priced from IG; electricity from SE3 spot prices;
  Hemnet, Booli and Prisjakt alerts to come in by email. Manual setup steps live in
  [docs/BACKLOG.md](docs/BACKLOG.md).
- 12-02 Goals page: life goals beside the money goals, with a Completed tab. Goodreads retired its
  shelf RSS, so book goals read the public shelf widget instead.
- 12-02 Project docs readable on the phone under My files → Project.
- 12-02 Privacy: weekly scan of the public repo and the Pi's file permissions. Email hidden on new
  commits; decided not to rewrite history. Making data/ private briefly broke the nightly update
  (fixed in PR #98).
- 12-02 Chess: decided not to build it; the Games folder links to chess.com instead.
- 12-02 OKX balance import live.
- 12-02 Icons for accounts, loans and subscriptions; site logos are cached on the Pi, never
  committed to the public repo.
- 12-02 Dating page (owner-only): only daily counts from Tinder and Hinge exports are saved, never
  names or messages. AI photo analysis left out; match rate per photo set is the evidence.
- 12-02 Economy Analysis tab: holdings by account, type, sector and region, as a plain SVG donut
  (no chart library). Sector and dividend yield come from Yahoo Finance monthly, accepting that
  its unofficial endpoints may break.
- 12-03 Network page renamed Monitoring, with an owner-only list of scheduled jobs and Run now.
- 12-03 Property can be left out of the economy overview's totals.
- 12-04 App in daily use. Honeygain's lucky pot is once per calendar day, resetting at midnight
  UTC (01:00 in Sweden in winter), not every 12 hours, so the daily reminder stays and is set to
  the morning.
- 12-04 Phone alerts through ntfy: internet back after an outage, Pi hot or underpowered, disk
  full, earn app stopped. Found the hub had no backup (docs said it did); a USB stick and a
  nightly restic backup are next.
- 12-04 Tomorrow's cheapest three electricity hours pushed to the phone each afternoon.
- 12-04 One ntfy topic for every push from the hub; the trading and earn pages edit the same one.
- 12-04 Holdings take a GAV per share in their own currency (SEK, EUR or USD picked from a list),
  and show no gain without one. A holding added to an account like Avanza now breaks down its
  balance in the analysis instead of adding to it; the balance still follows the prices.
- 12-04 Incident: a new opentelemetry-api release broke FastAPI and took the hub down after the
  evening update (failed deploy #2). The API image now installs exactly `uv.lock`, and updates
  roll back on their own if the API isn't healthy. Incidents are logged in
  [docs/incidents.md](docs/incidents.md).
- 12-04 Holdings take their region from where Yahoo Finance says they trade (VIE.PA: Europe), on top of type and sector.
- 12-04 Analysis shows each part's share month by month (crypto 3% → 10%, Avanza vs Nordnet), from a split of everything owned noted each month; a reusable LineChart component for future graphs.
