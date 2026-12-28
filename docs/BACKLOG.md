# Setup backlog

Things only Nils can do at the computer (or on the Pi), one at a time, top to bottom. Each item
has the exact commands or clicks. When one is done, delete it here and, if it matters, add a
line to [MILESTONES.md](../MILESTONES.md).

Claude: when a change needs a manual step (a key, an `.env` line, a script to run on the Pi),
add it here in the same PR. Remove an item once Nils says it is done.

SSH to the Pi first for the Pi steps: `ssh hub`, then `cd ~/hub`.

## Add the missed 25 December saving by hand (2026-12-28)

Accounts with holdings linked to them (like Avanza) lost their monthly saving each month until
the fix for that merged, so December's never landed. Once the hub has updated: Economy → edit
each such account → add its monthly amount (Avanza: 5 000 kr) to the balance shown → Save.
Next month's 25th is then added on its own.

## Clear the Pi security warnings (2026-12-28)

The "Open ports" warning about port 61861 was Tailscale's own port, wrongly flagged; the fix
needs no step. The other two need this on the Pi:
```bash
sudo chmod o-rwx ~/hub/data/files   # only you (and the hub) can read your files
sudo reboot                         # finishes the installed updates; ssh back in after a minute
```
Once the hub has updated (the port fix ships with it) and you're back in after the reboot:
```bash
sudo systemctl start hub-security-check.service   # re-run the Pi's part now, not on Sunday
```
Then press **Run the check now** on the security page; all three should be green.

## Check the safer update on the Pi (after the 2026-12-04 outage)

Once the "lock API versions" PR has merged, this replaces the hot fix with a proper build and
tries the new health check and rollback:
```bash
docker compose version          # needs 2.20 or newer for --wait-timeout
scripts/update-hub.sh
docker compose ps               # the api line should say (healthy)
```
If the update ever fails from now on, the hub stays on the previous version and
`journalctl -u hub-update -n 80` shows why.

## Check why Honeygain gets no work (2026-12-11)

The Pi's Honeygain shows ~24 MB a day on the hub but almost nothing credited. Tell Claude what
each step shows:
1. dashboard.honeygain.com → the Pi device → its traffic per day: any day above zero?
2. Is Honeygain installed on any other computer or phone at home? Uninstall it there.
3. On the Pi:
   ```bash
   getent hosts api.honeygain.com
   curl -s -o /dev/null -w '%{http_code} %{time_total}s\n' https://api.honeygain.com/
   command -v pihole && pihole -q honeygain.com
   docker stats --no-stream bandwidth-honeygain-1
   ```

## 1. Pi-hole (ad blocking and `hub.home` for every device)

Full guide with the why: [pi-hole.md](pi-hole.md). It runs natively next to the hub, not in
Docker, with its admin page on 8080 so it never fights Caddy for 80/443.

1. On the Pi (it needs the fixed IP from pi-setup.md step 3). Read the installer, then run it and
   pick Quad9 or Cloudflare as upstream:
   ```bash
   curl -sSL https://install.pi-hole.net -o pihole-install.sh
   less pihole-install.sh
   sudo bash pihole-install.sh
   sudo pihole-FTL --config webserver.port '8080'
   sudo systemctl restart pihole-FTL
   sudo pihole setpassword
   sudo ufw allow from 192.168.1.0/24 to any port 53
   sudo ufw allow from 192.168.1.0/24 to any port 8080 proto tcp
   ```
   Use your own subnet if it isn't `192.168.1.x`.
2. Open `http://<Pi IP>:8080/admin`. **Settings → Local DNS Records**: add `hub.home → <Pi IP>`.
   **Settings → DNS → Conditional forwarding**: on, with your subnet, the router's IP and its
   domain (often `lan`).
3. Try it on your own phone first for a few days: Wi-Fi settings → DNS → manual → the Pi's IP.
   Allow-list anything that breaks in the admin page.
4. Before switching the house, find the router's DNS setting and note what it is now. That is
   the rollback: if the Pi is down, nobody can reach any website until it's set back to automatic.
5. Router → DHCP/LAN settings: set the DNS handed to devices to the Pi's IP only. No public
   second DNS (devices would skip the blocking at random), and turn off or repoint any IPv6 DNS.

## 2. SSH from the phone (Termius)

1. Termius: **Keychain → + → Generate key**, type **ED25519**, name it `phone`. Open the key and
   copy its public key (one line starting `ssh-ed25519`).
2. From the laptop, where `ssh hub` already works:
   ```bash
   ssh hub
   echo 'ssh-ed25519 AAAA...paste... phone' >> ~/.ssh/authorized_keys
   ```
3. Termius: new host `hub.home`, user = your Pi user, key = `phone`. Connect.

Away from home it needs Tailscale on the phone (see [security.md](security.md)).

## 3. IG prices for Holdings

1. IG: **My Account → Settings → API keys**, make a key for the **demo** account.
2. On the Pi, add to `~/hub/.env`, then `docker compose up -d`:
   ```
   HUB_IG_API_KEY=...
   HUB_IG_USERNAME=...
   HUB_IG_PASSWORD=...
   HUB_IG_DEMO=true
   ```
   `HUB_IG_DEMO` must match the key and login: `true` for a demo key, `false` for a live one.
   Check with `grep HUB_IG_DEMO ~/hub/.env`.
3. **Economy → Holdings**: add each holding, press **Find** to pick its IG market (for USD or
   EUR markets also pick USD/SEK or EUR/SEK), then **Check prices now**.
4. A value about 100 times too big means IG quotes it in cents or öre: set its **Scale** to `0.01`.

## 4. Mailbox for Hemnet, Booli and Prisjakt alerts

1. Make a new Gmail account just for the hub.
2. Turn on 2-step verification, then make an app password at
   https://myaccount.google.com/apppasswords (name it `hub`). Keep the 16 letters for the
   `.env` once the email feature lands.
3. Point the saved searches on Hemnet, Booli and Prisjakt at the new address (or forward them
   there from your own mailbox with a Gmail filter).
4. When one alert of each has arrived: open it in Gmail, **⋮ → Download message**, and upload
   the three `.eml` files in the project chat, so the parser is built on real mails.

## 5. Optional: decide on bank import (Enable Banking)

Bank balances could be fetched through Enable Banking (PSD2), but only cash, and BankID consent
has to be renewed every 90 to 180 days. Decide yes or no; no means banks stay typed in by hand.

## 6. Dating page: request your Tinder and Hinge data

Both take from a few hours to about a month to arrive by email. Request them again whenever you
want fresh numbers; each import replaces the days it covers.

1. Tinder: sign in at https://account.gotinder.com/data (or **Settings → Download my data** in the
   app), confirm the email, then download the zip from the link Tinder emails you. Unzip it.
2. Hinge: in the app, **Settings → Download my data** (under Account), then download the zip from
   the email. Unzip it.
3. On the hub, **Dating → Add data**: pick Tinder's `data.json` and Hinge's `matches.json`. Only
   daily counts are saved; the files themselves (with your matches' messages) never leave your
   device. Delete the zips after importing if you don't want to keep them.
4. Under **Profiles**, add your current photo order for each app, and a new version each time you
   change photos, so match rates can be compared per photo set.

## 7. USB stick for nightly backups

The hub has no backup yet: a dead SSD would lose the economy, goals, poker history and files.

1. Buy a USB stick or small USB disk, 64 GB or more (about 100 kr).
2. Plug it into one of the Pi's blue USB 3 ports.
3. Tell Claude in the project chat. Claude then adds a nightly backup script (the database's own
   safe copy plus `data/`, with restic) and puts the exact install commands here.

## 7. Holdings: type each GAV and the Avanza balance once more

The old "Paid in total" field is gone; each holding now takes its GAV (price per share, in its
currency). On the economy page:

1. **Holdings → ✎** on each holding: pick its currency (SEK, EUR or USD) and type its GAV as
   Avanza shows it. Leave 0 if you don't know it; then no gain is shown.
2. **Overview → Avanza → edit**: type the balance Avanza shows (all of it, funds included) and
   save. From then on new holdings break that balance down instead of adding to it.
