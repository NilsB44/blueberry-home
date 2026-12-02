# Setup backlog

Things only Nils can do at the computer (or on the Pi), one at a time, top to bottom. Each item
has the exact commands or clicks. When one is done, delete it here and, if it matters, add a
line to [MILESTONES.md](../MILESTONES.md).

Claude: when a change needs a manual step (a key, an `.env` line, a script to run on the Pi),
add it here in the same PR. Remove an item once Nils says it is done.

SSH to the Pi first for the Pi steps: `ssh hub`, then `cd ~/hub`.

## 1. Turn on "Update now" and the nightly update

```bash
cd ~/hub && git pull && sudo scripts/install-auto-update.sh
```

This replaces the old 15-minute check with one update every night around 05:00, and makes the
**Update now** button on the Network page work. Check it: `systemctl list-timers hub-update.timer`.

## 2. Keep your email out of the public repo

Your Gmail is the author on past commits, and the repo is public. Stop it on new ones:

1. GitHub: **Settings → Emails**, tick **Keep my email addresses private** and **Block command
   line pushes that expose my email**. Note the `...@users.noreply.github.com` address it shows.
2. On every computer you commit from:
   ```bash
   git config --global user.email "<the noreply address>"
   ```

## 3. Make the hub's data private on the Pi

The weekly check now warns if other accounts on the Pi can read your data. Do this once:

```bash
cd ~/hub && sudo chmod o-rwx .env data && sudo systemctl start hub-security-check
```

If you set `HUB_FILES_PATH` in `.env` (e.g. the SSD), also `sudo chmod o-rwx /mnt/ssd/files`. Then
**Security → Run the check now**: "Private data" should be green.

## 4. SSH from the phone (Termius)

1. Termius: **Keychain → + → Generate key**, type **ED25519**, name it `phone`. Open the key and
   copy its public key (one line starting `ssh-ed25519`).
2. From the laptop, where `ssh hub` already works:
   ```bash
   ssh hub
   echo 'ssh-ed25519 AAAA...paste... phone' >> ~/.ssh/authorized_keys
   ```
3. Termius: new host `hub.home`, user = your Pi user, key = `phone`. Connect.

Away from home it needs Tailscale on the phone (see [security.md](security.md)).

## 5. OKX balance (read-only key)

Needs PR #85 merged first. Full steps in [economy.md](economy.md):

1. OKX web: **Profile → API → Create API key**, permission **Read** only, bound to your home's
   public IP.
2. On the Pi, add to `~/hub/.env`:
   ```
   HUB_OKX_API_KEY=...
   HUB_OKX_SECRET_KEY=...
   HUB_OKX_PASSPHRASE=...
   ```
   (Account at www.okx.com rather than my.okx.com? Also `HUB_OKX_BASE_URL=https://www.okx.com`.)
3. `chmod 600 .env && docker compose up -d`
4. Name an account with **OKX** in it on the Economy page and press **Update from OKX**.

## 6. IG prices for Holdings

1. IG: **My Account → Settings → API keys**, make a key for the **demo** account.
2. On the Pi, add to `~/hub/.env`, then `docker compose up -d`:
   ```
   HUB_IG_API_KEY=...
   HUB_IG_USERNAME=...
   HUB_IG_PASSWORD=...
   HUB_IG_DEMO=true
   ```
3. **Economy → Holdings**: add each holding, press **Find** to pick its IG market (for USD or
   EUR markets also pick USD/SEK or EUR/SEK), then **Check prices now**.
4. A value about 100 times too big means IG quotes it in cents or öre: set its **Scale** to `0.01`.

## 7. Mailbox for Hemnet, Booli and Prisjakt alerts

1. Make a new Gmail account just for the hub.
2. Turn on 2-step verification, then make an app password at
   https://myaccount.google.com/apppasswords (name it `hub`). Keep the 16 letters for the
   `.env` once the email feature lands.
3. Point the saved searches on Hemnet, Booli and Prisjakt at the new address (or forward them
   there from your own mailbox with a Gmail filter).
4. When one alert of each has arrived: open it in Gmail, **⋮ → Download message**, and upload
   the three `.eml` files in the project chat, so the parser is built on real mails.

## 8. Optional: decide on bank import (Enable Banking)

Bank balances could be fetched through Enable Banking (PSD2), but only cash, and BankID consent
has to be renewed every 90 to 180 days. Decide yes or no; no means banks stay typed in by hand.
