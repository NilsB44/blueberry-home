# Economy

Balances are typed in by hand, with one exception: an account whose name contains **OKX** gets
an **Update from OKX** button. Pressing it fetches your total OKX balance (all accounts, valued
in USD by OKX) and converts it to SEK with the ECB's daily rate. Nothing runs in the background.

## Why only OKX

Other sources were looked into (December 2026) and left manual on purpose:

- **Banks** (Danske Bank, Swedbank, SEB...): possible through PSD2 aggregators such as Enable
  Banking, but cash only, and BankID consent has to be renewed every 90 to 180 days.
- **Avanza**: no official API. The unofficial one needs your password and TOTP secret on the Pi,
  which would give full account access.
- **Nordnet**: has an official API but is not onboarding new users.
- **Trine, Enerfip, Montrose**: no public API.

## Setting up the OKX key

1. On OKX (web): Profile > API > Create API key. Pick **Read** permission only. The hub checks
   this with OKX on every fetch and refuses a key that can trade or withdraw.
2. Bind the key to your home's public IP address, so a leaked key is useless anywhere else.
3. Put the key, secret and passphrase in the `.env` next to `compose.yml` on the Pi:

   ```
   HUB_OKX_API_KEY=...
   HUB_OKX_SECRET_KEY=...
   HUB_OKX_PASSPHRASE=...
   ```

   Accounts made at my.okx.com (EU, the default) use `eea.okx.com`. For an account at
   www.okx.com, also set `HUB_OKX_BASE_URL=https://www.okx.com`.
4. Keep `.env` private: `chmod 600 .env`. It is never committed (see `.gitignore`).
5. Restart: `docker compose up -d`.

The key is only sent to OKX, signed per request, and never shown on the page or in errors.
Errors show OKX's code only, such as 50110 (IP not allowed) or 50113 (wrong signature).
To revoke access, delete the key on OKX.

## Holdings, accounts and the Analysis tab

- A holding counts toward an account (like Cencora toward Avanza). Shares priced by IG move that
  account's balance every price check. When you type the account's balance, the part its holdings
  don't cover (cash, funds IG can't price) is kept as the account's *rest*, so the total follows the
  share prices from then on.
- A share IG doesn't have (like Waste Management) is added without an IG market: its daily price
  then comes from Yahoo Finance by its symbol, at the same check times, converted to SEK with IG's
  market for the currency Yahoo quotes it in. Only a fund Yahoo has no price for either gets its
  value in SEK typed by hand.
- Tap a holding in the list to add shares you bought (like a monthly saving) without editing it;
  its GAV becomes the average of the old GAV and today's price.
- Holdings and accounts have an optional type, sector and region from fixed lists. A holding's type
  is filled in from IG's market type when picked. An account's tags describe its rest, or the whole
  account when no holdings count toward it (OKX as Crypto, Trine as Lending).
- Unpicked tags are worked out: a holding on IG is a Stock, one valued by hand a Fund; priced in
  SEK it's Sweden, USD North America, EUR/GBP/CHF Europe, NOK/DKK Nordics.
- The Analysis tab's *Month by month* shows each month's change in the chosen accounts from the
  monthly notes, with the accounts' monthly savings taken off, and the average month.
- The Analysis tab splits everything owned (loans left out), or one account, by account, holding,
  type, sector or region. Hover or tap a part to see its share and what is in it.

## Yahoo Finance (sector and dividends)

Once a month, when the economy or goals page opens, each holding is looked up on Yahoo Finance
(by its IG market name the first time, then by the symbol found, which you can correct in the
holding form). That fills in its type and sector when you haven't picked them, and its dividend
yield over the last year. The goals' dividend yield is then the yield of your investment and
pension accounts, each holding weighed by its value and the rest counted as paying nothing.

Yahoo has no official API: the hub uses the open search and chart endpoints its website uses, no
key needed. If Yahoo changes them, lookups fail quietly (a warning in the browser console), the
last values stay, and `api/app/modules/economy/yahoo.py` is the one file to fix.
