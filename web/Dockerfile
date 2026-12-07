# Builds the web app and bakes it into a Caddy image that also proxies /api.
# Built from the repository root (see compose.yml) so the home page can include MILESTONES.md.
FROM node:26-alpine@sha256:454d0b047f8c94058fee4e5c4c05c6ff84eb61989321c334cbb6f343f295a9eb AS build
WORKDIR /src
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
COPY MILESTONES.md /MILESTONES.md
ARG HUB_VERSION=""
RUN VITE_HUB_VERSION="$HUB_VERSION" npm run build

# Caddy plus the Cloudflare DNS plugin, so the hub can get a real Let's Encrypt certificate for a
# domain of your own without being reachable from the internet (see docs/real-domain.md).
FROM caddy:2-builder-alpine@sha256:86e132d1d6db8850352b2dbc15f82a4cb25363ac305ee41e11405873e5931f37 AS caddy
RUN xcaddy build --with github.com/caddy-dns/cloudflare@v0.2.4

FROM caddy:2-alpine@sha256:003a97808e781aa9f7e75cc2f43d34d461099031faf5e20faefb9f61126836f0
COPY --from=caddy /usr/bin/caddy /usr/bin/caddy
COPY --from=build /src/build /srv/web
COPY web/Caddyfile /etc/caddy/Caddyfile
