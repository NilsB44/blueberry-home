# A real certificate, nothing to install

By default the hub uses its own certificate authority, so every device has to install and trust
its root certificate once (step 7 of [pi-setup.md](pi-setup.md)). With a domain of your own,
Caddy gets a normal Let's Encrypt certificate instead, and any phone or laptop on the Wi-Fi opens
`https://hub.<your domain>` with no warning and nothing to install.

The hub stays local. Caddy proves it owns the domain by adding a temporary DNS record through
Cloudflare's API (the DNS-01 challenge), so nothing on the internet ever connects to the Pi, and
no ports are opened on the router. It renews the certificate by itself before it expires.

## 1. Buy a domain on Cloudflare

Create a Cloudflare account and buy a domain under Domain Registration (Cloudflare charges what
the registry charges, about $10 a year for a `.com`). Any name works; the hub will live at
`hub.<domain>`.

## 2. Make an API token

My Profile → API Tokens → Create Token → "Edit zone DNS" template. Under Zone Resources pick
"Specific zone" and your domain, then create it and copy the token. It can only edit that
domain's DNS records, nothing else on your account.

## 3. Tell the hub

On the Pi, in `~/hub/.env`:

```bash
HUB_HOSTNAME=hub.example.com
HUB_TLS=cloudflare
CLOUDFLARE_API_TOKEN=<the token>
HUB_ALLOWED_HOSTS=["hub.example.com"]
```

Then `docker compose up -d --build`. `docker compose logs web` should say
`certificate obtained successfully` within a minute.

## 4. Point the name at the Pi

In Cloudflare, under DNS → Records, add an `A` record `hub.example.com → <Pi IP>` (the Pi's
home address, e.g. `192.168.0.74`) with Proxy status **DNS only** (grey cloud). Every device
finds it with no setup, and outside your home that address leads nowhere. If your router drops
DNS answers that point at home addresses ("DNS rebind protection"), allow the name there, or
add the record to Pi-hole instead (Settings → Local DNS Records, see [pi-hole.md](pi-hole.md)).

## 5. Away from home (optional)

The same name works away too, through Tailscale, and home keeps working without it. Set up
Tailscale first ([security.md](security.md), "Setting up Tailscale"), then let the Pi carry
traffic for its own home address:

```bash
sudo tailscale set --advertise-routes=<Pi IP>/32 --snat-subnet-routes=false
```

In the Tailscale admin page, open the Pi's ⋯ menu → Edit route settings and approve the route.
The phone apps use approved routes by default.

Away, a phone with Tailscale on looks up the name as usual, gets the Pi's home address, and
Tailscale carries it there. The hub sees it as an away visit (a `100.x` address), so away
access must be on (Security page). At home, turn Tailscale off on the phone, or it counts as
away too.

`--snat-subnet-routes=false` matters: with it left on, away visits would look like they come
from inside the Pi and skip the away access switch. The weekly check fails if it's ever on.

## When something's off

- **The phone can't find `hub.example.com`:** check `nslookup hub.example.com` gives the Pi's
  address. If you used Pi-hole, the phone may be skipping it: turn off Android's Private DNS or
  iCloud Private Relay for the Wi-Fi.
- **`API token ... appears invalid` in the logs:** the token in `.env` is wrong or has quotes
  around it.
- **A `*.ts.net` name in `HUB_HOSTNAME`:** it can't get a certificate this way, so keep
  `HUB_HOSTNAME` to your domain only. Use the next section for away access instead.
