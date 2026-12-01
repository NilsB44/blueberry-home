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

## When something's off

- **The phone can't find `hub.example.com`:** it isn't asking Pi-hole. Turn off Android's
  Private DNS or iCloud Private Relay for the Wi-Fi, or check the router gives out the Pi as DNS.
- **`API token ... appears invalid` in the logs:** the token in `.env` is wrong or has quotes
  around it.
- **Away access over Tailscale:** a `*.ts.net` name can't get a certificate this way, so keep
  `HUB_HOSTNAME` to your domain only while `HUB_TLS=cloudflare`.
