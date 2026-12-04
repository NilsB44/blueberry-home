# Notes for Claude

- When a change needs a manual step from Nils (a key, an `.env` line, a script to run on the Pi),
  add it to [docs/BACKLOG.md](docs/BACKLOG.md) in the same PR, and remove items Nils says are done.
- Add significant events and decisions to [MILESTONES.md](MILESTONES.md).
- Phone notifications all go to the hub's one ntfy topic: send with
  `app.modules.network.alerts.push` and a distinct title and tag. Never add another topic setting.
