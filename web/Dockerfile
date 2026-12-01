# Builds the web app and bakes it into a Caddy image that also proxies /api.
# Built from the repository root (see compose.yml) so the home page can include MILESTONES.md.
FROM node:26-alpine AS build
WORKDIR /src
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
COPY MILESTONES.md /MILESTONES.md
ARG HUB_VERSION=""
RUN VITE_HUB_VERSION="$HUB_VERSION" npm run build

# Caddy plus the Cloudflare DNS plugin, so the hub can get a real Let's Encrypt certificate for a
# domain of your own without being reachable from the internet (see docs/real-domain.md).
FROM caddy:2-builder-alpine AS caddy
RUN xcaddy build --with github.com/caddy-dns/cloudflare@v0.2.4

FROM caddy:2-alpine
COPY --from=caddy /usr/bin/caddy /usr/bin/caddy
COPY --from=build /src/build /srv/web
COPY web/Caddyfile /etc/caddy/Caddyfile
