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

The name only needs to work at home, so add it to Pi-hole rather than to Cloudflare: in the
Pi-hole admin page, Settings → Local DNS Records, add `hub.example.com → <Pi IP>` (see
[pi-hole.md](pi-hole.md)). Devices must use Pi-hole for DNS, which they do when the router hands
out the Pi as the DNS server.

## 5. Away from home (optional)

Set up Tailscale first ([security.md](security.md), "Setting up Tailscale"). Then give the same
name a public DNS record that points at the Pi's Tailscale address, which only your own
signed-in devices can reach:

1. On the Pi, `tailscale ip -4` prints its address, e.g. `100.101.102.103`.
2. In Cloudflare, under DNS → Records, add an `A` record for your name with that address, and
   set Proxy status to **DNS only** (grey cloud).

At home, Pi-hole's record still wins, so devices go straight to the Pi. Away, a phone with
Tailscale on finds the Tailscale address and opens the same `https://` name with the same
certificate. The hub sees it as an away visit, so away access must be on (Security page).
No subnet routes and no ports on the router are needed.

## When something's off

- **The phone can't find `hub.example.com`:** it isn't asking Pi-hole. Turn off Android's
  Private DNS or iCloud Private Relay for the Wi-Fi, or check the router gives out the Pi as DNS.
- **`API token ... appears invalid` in the logs:** the token in `.env` is wrong or has quotes
  around it.
- **A `*.ts.net` name in `HUB_HOSTNAME`:** it can't get a certificate this way, so keep
  `HUB_HOSTNAME` to your domain only. Use the next section for away access instead.
