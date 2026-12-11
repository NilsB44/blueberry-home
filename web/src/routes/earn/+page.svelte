<script lang="ts">
	import { api } from '#lib/api.ts';
	import { bytes } from '#lib/network.ts';
	import { when } from '#lib/security.ts';
	import { session } from '#lib/session.svelte.ts';
	import EntryIcon from '#lib/EntryIcon.svelte';
	import ItemRow from '#lib/ItemRow.svelte';
	import LineChart from '#lib/LineChart.svelte';
	import { perWeek, weekly, withEntry } from '#lib/earn.ts';
	import type { Economy } from '#lib/economy.ts';

	type App = {
		installed: boolean;
		running: boolean;
		state: string;
		problem: string;
		today_bytes: number | null;
		total_bytes: number | null;
		counted_since: string | null;
		log: string[];
	};
	type Status = { generated_at: string | null; stale: boolean; apps: Record<string, App>; error: string };
	type Settings = { reminder: boolean; reminder_hour: number; ntfy_url: string };

	const APPS = [
		{ id: 'earnapp', name: 'EarnApp', site: 'earnapp.com', dashboard: 'https://earnapp.com/dashboard', color: '#257de0' },
		{ id: 'honeygain', name: 'Honeygain', site: 'honeygain.com', dashboard: 'https://dashboard.honeygain.com', color: '#f47230' }
	] as const;
	const README = 'https://github.com/NilsB44/blueberry-home/blob/main/bandwidth-sharing/README.md';

	let status = $state<Status | null>(null);
	let error = $state('');
	let settings = $state<Settings | null>(null);
	let notice = $state('');
	let busy = $state(false);
	// The earnings are kept with the economy page's data. totals: the two inputs while open.
	let eco = $state<Economy | null>(null);
	let totals = $state<{ earnapp: number; honeygain: number } | null>(null);
	let perPeriod = $state(false);
	const usd = (n: number) => `$${n.toFixed(2)}`;
	const log = $derived(eco?.earned.log ?? []);
	const day = (iso: string) => new Date(`${iso}T12:00`).toLocaleDateString(undefined, { month: 'short', day: 'numeric' });

	function saveTotals(ev: SubmitEvent) {
		ev.preventDefault();
		run(async () => {
			const t = { earnapp: totals!.earnapp || 0, honeygain: totals!.honeygain || 0 };
			// Today in the local calendar, as YYYY-MM-DD.
			const today = new Date().toLocaleDateString('sv-SE');
			const earned = { ...t, log: withEntry(log, { day: today, ...t }) };
			eco = await api<Economy>('/economy', { method: 'PUT', json: { ...eco!, earned } });
			totals = null;
		});
	}

	// The reminder's settings while they're open for editing, so Cancel leaves them as saved.
	let draft = $state<Settings | null>(null);

	async function run(fn: () => Promise<void>) {
		busy = true;
		error = '';
		notice = '';
		try {
			await fn();
		} catch (e) {
			error = (e as Error).message;
		} finally {
			busy = false;
		}
	}

	function save(e: SubmitEvent) {
		e.preventDefault();
		run(async () => {
			settings = await api<Settings>('/earn/settings', { method: 'PUT', json: draft });
			draft = null;
		});
	}

	const testReminder = () =>
		run(async () => {
			await api('/earn/test-reminder', { method: 'POST' });
			notice = 'Sent: check your phone.';
		});

	async function load() {
		try {
			status = await api<Status>('/earn');
		} catch (e) {
			error = (e as Error).message;
		}
	}

	$effect(() => {
		if (!session.user?.is_owner) return;
		load();
		api<Settings>('/earn/settings')
			.then((r) => (settings = r))
			.catch((e) => (error = e.message));
		api<Economy>('/economy')
			.then((r) => (eco = r))
			.catch((e) => (error = e.message));
		// The Pi reports every 5 minutes.
		const timer = setInterval(load, 60_000);
		return () => clearInterval(timer);
	});

	function pill(app: App | undefined): [string, string] {
		if (!app?.installed) return ['', 'Not installed'];
		if (app.problem) return ['warn', 'Not working'];
		return app.running ? ['ok', 'Running'] : ['fail', 'Stopped'];
	}
</script>

<section>
	<h1>Earn apps</h1>
	{#if !session.user?.is_owner}
		<p class="muted">Only the hub's owner can see this page.</p>
	{:else}
		{#if error}<p class="error">{error}</p>{/if}
		{#if status?.error}<p class="error">{status.error}</p>{/if}
		{#if status && !status.generated_at}
			<div class="card stack">
				<h2>Not set up yet</h2>
				<p>
					Make the EarnApp and Honeygain accounts first, then run the setup on the Pi. It installs
					the apps and the 5-minute status report this page reads.
				</p>
				<code>~/hub/bandwidth-sharing/setup.sh</code>
				<a href={README} target="_blank" rel="noopener noreferrer">Setup guide</a>
			</div>
		{:else if status}
			<p class="muted small">
				Updated {when(status.generated_at!)}. The Pi checks every 5 minutes, so this can be a few
				minutes behind.
				{#if status.stale}
					<span class="warn">That's over 20 minutes ago: is the Pi's status timer running?
						(<code>systemctl status hub-earn-status.timer</code>)</span>
				{/if}
			</p>
		{/if}

		{#if status?.generated_at}
			{#each APPS as a (a.id)}
				{@const app = status.apps[a.id]}
				{@const [cls, label] = pill(app)}
				<div class="card stack">
					<div class="row">
						<h2 class="named"><EntryIcon icon={a.site} fallback="💰" />{a.name}</h2>
						<span class="pill {cls}">{label}</span>
					</div>
					{#if app?.problem}
						<p class="warn">
							{app.problem}
							<a href={`${README}#when-somethings-off`} target="_blank" rel="noopener noreferrer">What to do</a>
						</p>
					{/if}
					{#if app?.installed}
						{#if app.total_bytes !== null && app.counted_since}
							<div class="stats">
								<div><span class="muted small">Traffic today</span><strong>{bytes(app.today_bytes ?? 0)}</strong></div>
								<div><span class="muted small">Total</span><strong>{bytes(app.total_bytes)}</strong></div>
							</div>
							<p class="muted small">
								All the app's network traffic, up and down, counted on the Pi since {app.counted_since}. This
								includes the app's own connection to its servers, so it's more than the shared traffic the
								dashboard pays for.
							</p>
						{:else}
							<p class="muted small">No traffic counted yet.</p>
						{/if}
						{#if !app.running}<p class="muted small">State: {app.state}</p>{/if}
						<details>
							<summary class="muted">Latest log lines</summary>
							{#if app.log.length}
								<pre>{app.log.join('\n')}</pre>
							{:else}
								<p class="muted small">Nothing logged.</p>
							{/if}
						</details>
					{:else}
						<p class="muted small">Not on the Pi yet: run <code>~/hub/bandwidth-sharing/setup.sh</code>.</p>
					{/if}
					<a href={a.dashboard} target="_blank" rel="noopener noreferrer">Earnings and requests on the {a.name} dashboard</a>
				</div>
			{/each}
		{/if}
		{#if eco}
			<div class="card stack">
				<div class="row">
					<h2>Earned</h2>
					{#if log.length > 1}
						<label class="inline small end"><input type="checkbox" bind:checked={perPeriod} /> Per week</label>
					{/if}
				</div>
				{#if log.length > 1}
					<LineChart
						label="Earned by each app"
						x={log.map((x) => day(x.day))}
						series={APPS.map((a) => ({ label: a.name, color: a.color, values: perPeriod ? perWeek(log, a.id) : log.map((x) => x[a.id]) }))}
						format={usd}
					/>
					<div class="stats">
						{#each APPS as a (a.id)}
							{@const w = weekly(log, a.id)}
							<div><span class="muted small">{a.name}, a week</span><strong>{w === null ? '–' : usd(w)}</strong></div>
						{/each}
					</div>
					<p class="muted small">
						{perPeriod ? 'What each app made a week between one total and the next.' : "Each app's total, as typed in."}
						The weekly average runs from {day(log[0].day)} to {day(log.at(-1)!.day)}.
					</p>
				{:else}
					<p class="muted small">
						Type in each app's total from its dashboard, say once a week. From the second time on, a chart shows
						both and what each makes a week.
					</p>
				{/if}
				{#if totals}
					<form class="stack" onsubmit={saveTotals}>
						<p class="muted small">Totals in dollars. Honeygain shows credits: 1,000 credits = $1.</p>
						<div class="stats">
							{#each APPS as a (a.id)}
								<label>{a.name}, $ <input type="number" min="0" step="0.01" bind:value={totals[a.id]} required /></label>
							{/each}
						</div>
						<div class="row">
							<button disabled={busy}>Save</button>
							<button type="button" class="ghost" onclick={() => (totals = null)}>Cancel</button>
						</div>
					</form>
				{:else}
					<button type="button" class="ghost" onclick={() => (totals = { earnapp: eco!.earned.earnapp, honeygain: eco!.earned.honeygain })}>
						Add today's totals
					</button>
				{/if}
			</div>
		{/if}
		{#if settings}
			<div class="card stack">
				{#if draft}
					<form class="stack" onsubmit={save}>
						<h2>Lucky pot reminder</h2>
						<label class="inline">
							<input type="checkbox" bind:checked={draft.reminder} /> Remind me to open Honeygain's lucky pot every day
						</label>
						<label>
							From (hour, 0 to 23)
							<input type="number" min="0" max="23" bind:value={draft.reminder_hour} required />
						</label>
						<label class="wide">
							ntfy topic URL
							<input type="url" bind:value={draft.ntfy_url} placeholder="https://ntfy.sh/a-long-random-name" maxlength="200" />
						</label>
						<div class="row">
							<button disabled={busy}>Save</button>
							<button type="button" class="ghost" onclick={() => (draft = null)}>Cancel</button>
						</div>
					</form>
				{:else}
					<ItemRow name="the lucky pot reminder" onedit={() => (draft = { ...settings! })}>
						<span>🍀</span>
						<span class="grow">
							Lucky pot reminder
							<br /><span class="muted small">Every day from {String(settings.reminder_hour).padStart(2, '0')}:00</span>
						</span>
						<span class="pill" class:ok={settings.reminder && settings.ntfy_url}>{settings.reminder && settings.ntfy_url ? 'On' : 'Off'}</span>
						{#snippet details()}
							<p class="muted small">
								The pot can be opened once per day, from midnight UTC (01:00 in Swedish winter, 02:00 in summer), so a
								morning hour catches every one. Tapping the reminder opens the Honeygain dashboard. The hub doesn't open
								the pot itself: Honeygain's terms forbid bots, and a ban would cost the whole balance.
							</p>
							<p class="muted small">
								{#if settings!.ntfy_url}Sent to <code>{settings!.ntfy_url}</code>{:else}No ntfy topic set yet: add it with the edit icon{/if}.
								Install the ntfy app and subscribe to a topic with a long random name; anyone who knows the name can read it.
								It's the hub's one topic for every push: it also gets the hub's alerts (internet back after an outage, the
								Pi too hot, an earn app stopped) and tomorrow's cheapest electricity hours.
							</p>
							<button type="button" class="ghost" disabled={busy || !settings!.ntfy_url} onclick={testReminder}>Send a test</button>
						{/snippet}
					</ItemRow>
				{/if}
				{#if notice}<p class="muted small">{notice}</p>{/if}
			</div>
		{/if}
		<p class="muted small">
			The apps don't share their earnings with the Pi, so they're typed in from each app's dashboard.
		</p>
	{/if}
</section>

<style>
	.named {
		display: flex;
		align-items: center;
		gap: 0.5rem;
	}
	section {
		padding: 1rem 16px 2rem;
		max-width: 720px;
		margin: 0 auto;
		display: grid;
		gap: 1rem;
	}
	h1,
	h2,
	p {
		margin: 0;
	}
	h2 {
		font-size: 1.15rem;
	}
	.stack {
		display: grid;
		gap: 0.6rem;
		justify-items: start;
	}
	.stack > * {
		max-width: 100%;
	}
	.row {
		display: flex;
		align-items: center;
		gap: 0.6rem;
		width: 100%;
	}
	label {
		display: grid;
		gap: 0.25rem;
		font-size: 0.9rem;
	}
	label.wide {
		width: 100%;
	}
	.inline {
		display: flex;
		align-items: center;
		gap: 0.5rem;
	}
	.end {
		margin-left: auto;
	}
	.inline input {
		width: auto;
	}
	.stats {
		display: flex;
		gap: 1.5rem;
	}
	.stats > div {
		display: grid;
	}
	.small {
		font-size: 0.85rem;
	}
	.warn {
		color: var(--near);
	}
	pre {
		margin: 0.4rem 0 0;
		font-size: 0.75rem;
		white-space: pre-wrap;
		overflow-wrap: anywhere;
	}
	.pill {
		font-size: 0.8rem;
		font-weight: 600;
		padding: 0.1rem 0.6rem;
		border-radius: 999px;
		background: var(--bg);
		border: 1px solid var(--border);
	}
	.pill.warn {
		color: var(--near);
		background: var(--near-bg);
		border-color: transparent;
	}
	.pill.ok {
		color: var(--good);
		background: var(--good-bg);
		border-color: transparent;
	}
	.pill.fail {
		color: var(--danger);
		background: var(--bad-bg);
		border-color: transparent;
	}
</style>
