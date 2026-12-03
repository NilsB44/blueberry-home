# Milestones

Key moments in the project, oldest first. Add a line when something significant lands.

- 2026-10-12 Chose a Raspberry Pi 5. Hub started: app shell, poker toolkit, French and Mandarin courses, file sharing.
- 2026-10-16 Home devices get in without a login; away access over Tailscale. Tetris and the Network page added.
- 2026-10-18 Home screen redesign with folders. Security review: DNS-rebinding guard, Dependabot, CodeQL.
- 2026-11-01 Removed the language courses and chatbot. Added the index trading helper.
- 2026-11-09 Economy page. Plans for Pi-hole, movies and plants (Plants page).
- 2026-11-17 Pi 5 set up and live at hub.home, updating itself every night. Bandwidth sharing: EarnApp running, Pawns on hold. Earn apps page.
- 2026-11-17 Economy page: monthly savings per account, added automatically every 25th.
- 2026-12-02 Decisions: away access stays on Tailscale only; Honeygain gets a daily reminder
  instead of automation; no broker logins on the Pi (Avanza, Nordnet stay manual), OKX through a
  read-only key; holdings valued with IG prices; electricity priced from SE3 spot prices;
  Hemnet, Booli and Prisjakt alerts will come in by email to a hub mailbox. Setup steps to do at
  the computer are tracked in [docs/BACKLOG.md](docs/BACKLOG.md).
- 2026-12-02 Goals page: life goals (counts or steps, with deadlines) beside the money goals,
  which moved there from the economy page with their projections and What if.
- 2026-12-02 Goodreads retired its shelf RSS feeds (Oct 2026), so book goals read the public shelf
  widget instead. It has no read dates, so a goal counts books added to Read after it was set.
- 2026-12-02 Goals reaching 100% move to a Completed tab on the goals page, newest first.
- 2026-12-02 Project docs (backlog, milestones, plan, guides) appear under My files → Project on the
  hub, refreshed with every update, for reading on the phone.
- 2026-12-02 Weekly privacy scan: GitHub checks the public repo's history for keys and personal
  data, and the Pi checks that `.env`, the database and your files are private to you. Found
  Nils's Gmail on past commit authors; decided to hide it for new commits rather than rewrite
  history.
- 2026-12-02 Chess: decided against building it in the hub. The Games folder links to Nils's
  chess.com profile instead, so guests can add and challenge them there.
- 2026-12-02 On the Pi: nightly auto-update and Update now installed, hub data made private.
  Email kept private on GitHub.
- 2026-12-02 OKX balance import live with a read-only key. That evening's update failed because
  making data/ private (chmod o-rwx on the root-owned folder) locked the updater out; fixed in
  PR #98.
- 2026-12-02 Icons for accounts, loans and subscriptions: an emoji or a website per entry. A
  website's logo is fetched once through DuckDuckGo's icon service and cached in data/logos, so
  no brand logos are committed to the public repo. Decided against a separate icon library in
  Files: icons already used are offered again in the picker.
- 2026-12-02 CodeQL flagged 3 world-readable files. The Wi-Fi device list and the Pi security
  report are now owner-only (0600, owned like data/api). Uploaded shared files stay 0644 on
  purpose so Samba and Jellyfin can read them; that alert is dismissed as won't fix.
- 2026-12-02 Dating page (owner-only): Tinder and Hinge exports are read in the browser and only
  daily counts are saved, never the matches' names or messages. Counts can also be typed in, dates
  logged, and profile versions (photo order, bio) compared by match rate. Photo analysis by AI
  left out for now: match rate per photo set is the evidence that counts.

- 2026-12-02 Analysis tab on the economy page: everything owned, or one account, as a donut by
  account, holding, type, sector or region. Sector and region are tagged by hand from fixed lists
  (IG gives neither); no chart library, the donut is plain SVG. Accounts now keep a typed "rest"
  beside their IG-priced holdings so the Overview balance follows share prices, and funds IG can't
  price are holdings with a typed value.
- 2026-12-02 Analysis follow-ups: type and region are worked out (region from the currency a
  holding is priced in), and a month-by-month card shows each month's change, savings taken off.
  Sector and dividend yield come from Yahoo Finance once a month, Nils's choice over picking them
  by hand, accepting that Yahoo's unofficial endpoints may break. The goals' dividend yield is now
  the value-weighted yield of the holdings instead of a fixed 3%.
- 2026-12-03 Network page renamed Monitoring and given an owner-only "Scheduled jobs" list: each
  job's schedule, last and next run, last error, and a Run now button that reuses the job's
  existing endpoint (Update now still only writes the trigger file). The Pi-side jobs (Wi-Fi scan,
  earn status, the Pi's own security check) are listed without a button, so no new host access.
- 2026-12-03 Economy overview got a "Count property" checkbox (shown once a property account
  exists), saved with the economy. Off leaves property accounts, like the home's estimated value,
  out of the overview's net worth, its history line and the breakdown. Loans, including the
  mortgage, still count; goals and Analysis are unchanged (goals pick their own accounts).
