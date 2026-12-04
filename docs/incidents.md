# Incidents and failed deploys

Every time an update leaves the hub broken, it gets a line in the table and a short write-up
below: what broke, why, how it was fixed, and what stops it happening again. Add new ones at the
bottom and bump the count.

**Failed deploys so far: 2**

| # | Date | What users saw | Cause | Fix | Prevention |
| - | ---- | -------------- | ----- | --- | ---------- |
| 1 | 2026-12-02 | Nightly update stopped running | Making `data/` private (root-owned) left the update script unable to write its log | PR #98: `install-auto-update.sh` gives `data/` to the hub owner | Installer sets ownership every run |
| 2 | 2026-12-04 | Red "Can't reach the hub:" with nothing after it | A new upstream release, opentelemetry-api 1.46.0, broke FastAPI; the Pi's build ignored `uv.lock` and installed it | Hot fix on the Pi, then the image installs exactly `uv.lock` | Locked installs, API health check, auto-rollback, CI starts the stack |

## 2: Hub down after the 2026-12-04 update

**What happened.** At 18:37 the hub rebuilt after PR #125 merged. Every API request then failed
with HTTP 500, so the web app showed "Can't reach the hub:" with an empty message. Down for about
15 minutes until a hot fix.

**Cause.** None of the day's PRs. `api/Dockerfile` ran `pip install .`, which takes the newest
version of every dependency allowed by `pyproject.toml`, not the tested versions in `uv.lock`.
opentelemetry-api 1.46.0, released that day, changed `get_logger()` and FastAPI 0.165 crashes
on every request with it:

```
TypeError: get_logger() takes 1 positional argument but 3 positional arguments (and 1 keyword-only argument) were given
```

CI tested with the same unpinned install, but it had run before the release, so it was green.
The update script started the new containers without checking them, and the old image was gone.
The error was blank because HTTP/2 responses carry no status text and the 500 body was plain text.

**Recovery.** On the Pi: `docker compose exec -u root api pip install opentelemetry-api==1.45.3`
and `docker compose restart api`.

**Prevention.**
- The API image installs exactly what `uv.lock` pins, with hashes; CI installs the same. Newer
  versions only arrive through Dependabot pull requests, where CI tests them first.
- The API has a Docker health check (a real request to `/api/health`). `update-hub.sh` waits for
  it and, if the new version isn't healthy within 3 minutes, puts the previous images back.
- CI starts the built stack and fails unless the API turns healthy.
- The error screen names the HTTP status and says how to see the API log.
