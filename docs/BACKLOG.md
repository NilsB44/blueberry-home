# Setup backlog

Things only Nils can do at the computer (or on the Pi), one at a time, top to bottom. Each item
has the exact commands or clicks. When one is done, delete it here and, if it matters, add a
line to [MILESTONES.md](../MILESTONES.md).

Claude: when a change needs a manual step (a key, an `.env` line, a script to run on the Pi),
add it here in the same PR. Remove an item once Nils says it is done.

SSH to the Pi first for the Pi steps: `ssh hub`, then `cd ~/hub`.

## 1. SSH from the phone (Termius)

1. Termius: **Keychain → + → Generate key**, type **ED25519**, name it `phone`. Open the key and
   copy its public key (one line starting `ssh-ed25519`).
2. From the laptop, where `ssh hub` already works:
   ```bash
   ssh hub
   echo 'ssh-ed25519 AAAA...paste... phone' >> ~/.ssh/authorized_keys
   ```
3. Termius: new host `hub.home`, user = your Pi user, key = `phone`. Connect.

Away from home it needs Tailscale on the phone (see [security.md](security.md)).

## 2. IG prices for Holdings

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

## 3. Mailbox for Hemnet, Booli and Prisjakt alerts

1. Make a new Gmail account just for the hub.
2. Turn on 2-step verification, then make an app password at
   https://myaccount.google.com/apppasswords (name it `hub`). Keep the 16 letters for the
   `.env` once the email feature lands.
3. Point the saved searches on Hemnet, Booli and Prisjakt at the new address (or forward them
   there from your own mailbox with a Gmail filter).
4. When one alert of each has arrived: open it in Gmail, **⋮ → Download message**, and upload
   the three `.eml` files in the project chat, so the parser is built on real mails.

## 4. Optional: decide on bank import (Enable Banking)

Bank balances could be fetched through Enable Banking (PSD2), but only cash, and BankID consent
has to be renewed every 90 to 180 days. Decide yes or no; no means banks stay typed in by hand.

## 5. Dating page: request your Tinder and Hinge data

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

## 6. USB stick for nightly backups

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
