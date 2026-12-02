<script lang="ts">
	import { api } from '#lib/api.ts';
	import '#lib/economy.css';
	import {
		addImport,
		addManual,
		APP_NAME,
		APPS,
		byMonth,
		byProfile,
		byWeekday,
		COUNT_NAME,
		COUNTS,
		funnel,
		isoDate,
		line,
		num,
		parseHinge,
		parseTinder,
		pct,
		pick,
		rates,
		sum,
		type App,
		type Counts,
		type DateEntry,
		type Dating,
		type Filter,
		type Profile
	} from '#lib/dating.ts';
	import { session } from '#lib/session.svelte.ts';

	const TABS = ['Overview', 'Dates', 'Profiles', 'Add data'] as const;
	let tab = $state<(typeof TABS)[number]>('Overview');
	let d = $state<Dating | null>(null);
	let error = $state('');
	let saved = $state('');
	let last = '';

	$effect(() => {
		if (session.user?.is_owner)
			api<Dating>('/dating')
				.then((r) => ((last = JSON.stringify(r)), (d = r)))
				.catch((e) => (error = e.message));
	});

	// Save a moment after each change, like the economy page.
	$effect(() => {
		if (!d) return;
		const json = JSON.stringify(d);
		if (json === last) return;
		const t = setTimeout(async () => {
			try {
				await api('/dating', { method: 'PUT', body: json, headers: { 'content-type': 'application/json' } });
				last = json;
				(error = ''), (saved = 'Saved');
			} catch (e) {
				(error = (e as Error).message), (saved = '');
			}
		}, 600);
		return () => clearTimeout(t);
	});

	// Overview
	const RANGES = { all: 'All time', 365: 'Last year', 90: '90 days', 30: '30 days' } as const;
	let range = $state<keyof typeof RANGES>('all');
	let filter = $state<Filter>({ app: 'all', from: '' });
	$effect(() => {
		filter.from = range === 'all' ? '' : isoDate(new Date(Date.now() - Number(range) * 864e5));
	});
	const days = $derived(d ? pick(d.days, filter) : []);
	const dates = $derived(d ? d.dates.filter((x) => (filter.app === 'all' || x.app === filter.app) && x.day >= filter.from) : []);
	const t = $derived(sum(days));
	const r = $derived(rates(t, dates));
	const months = $derived(byMonth(days));
	const weekdays = $derived(byWeekday(days));
	const bestDay = $derived(weekdays.filter((w) => w.likes >= 20).sort((a, b) => b.rate! - a.rate!)[0]);
	const spent = $derived(dates.reduce((s, x) => s + x.cost, 0));
	const rated = $derived(dates.filter((x) => x.rating));

	// Dates
	const blankDate = (): DateEntry => ({ day: isoDate(), app: 'tinder', who: '', nth: 1, rating: null, cost: 0, notes: '' });
	let newDate = $state(blankDate());
	function addDate() {
		d!.dates.push($state.snapshot(newDate));
		d!.dates.sort((a, b) => b.day.localeCompare(a.day));
		newDate = blankDate();
	}

	// Profiles
	const versions = $derived(d ? byProfile(d) : []);
	const blankProfile = () => ({ app: 'tinder' as App, since: isoDate(), photos: '', bio: '', notes: '' });
	let newProfile = $state(blankProfile());
	function addProfile() {
		const p = newProfile;
		const photos = p.photos.split('\n').map((s) => s.trim()).filter(Boolean).slice(0, 12);
		d!.profiles.push({ app: p.app, since: p.since, photos, bio: p.bio, notes: p.notes } satisfies Profile);
		newProfile = blankProfile();
	}

	// Add data
	let manualApp = $state<App>('bumble');
	let manualDay = $state(isoDate());
	let manual = $state<Counts>({});
	let note = $state('');
	function addCounts() {
		addManual(d!, manualApp, manualDay, $state.snapshot(manual));
		manual = {};
		note = `Added to ${APP_NAME[manualApp]} on ${manualDay}.`;
	}
	async function importFile(app: 'tinder' | 'hinge', e: Event) {
		const input = e.currentTarget as HTMLInputElement;
		const file = input.files?.[0];
		input.value = '';
		if (!file) return;
		try {
			const json = JSON.parse(await file.text());
			const res = addImport(d!, app, app === 'tinder' ? parseTinder(json) : parseHinge(json));
			note = `${APP_NAME[app]}: ${res.days} days from ${res.from} to ${res.to} imported.`;
		} catch (err) {
			note = `Couldn't import ${file.name}: ${(err as Error).message}`;
		}
	}
</script>

<section class="econ">
	<div class="row">
		<h1>Dating</h1>
		<span class="muted small saved">{saved}</span>
	</div>
	{#if !session.user?.is_owner}
		<p class="muted">Only the hub's owner can see this page.</p>
	{:else if d}
		<nav>
			{#each TABS as x}
				<button type="button" class="tab" class:on={tab === x} onclick={() => (tab = x)}>{x}</button>
			{/each}
		</nav>
		{#if error}<p class="error">{error}</p>{/if}

		{#if tab === 'Overview'}
			<div class="row">
				<select bind:value={filter.app} aria-label="App">
					<option value="all">All apps</option>
					{#each APPS as a}<option value={a}>{APP_NAME[a]}</option>{/each}
				</select>
				<select bind:value={range} aria-label="Period">
					{#each Object.entries(RANGES) as [k, v]}<option value={k}>{v}</option>{/each}
				</select>
			</div>
			{#if !d.days.length}
				<p class="muted">No data yet. Import an export or type in counts under <button type="button" class="link" onclick={() => (tab = 'Add data')}>Add data</button>.</p>
			{/if}
			<div class="card tiles">
				<div><span class="muted small">Match rate</span><strong>{pct(r.matchRate)}</strong><span class="muted small">{num(r.likesPerMatch, 0)} likes a match</span></div>
				<div><span class="muted small">You like</span><strong>{pct(r.likeShare, 0)}</strong><span class="muted small">of profiles seen</span></div>
				<div><span class="muted small">Matches talked to</span><strong>{pct(r.convoRate, 0)}</strong><span class="muted small">{num(r.messagesPerMatch)} messages a match</span></div>
				<div><span class="muted small">Replies per message</span><strong>{num(r.replyRatio, 2)}</strong><span class="muted small">received ÷ sent</span></div>
				<div><span class="muted small">Matches to dates</span><strong>{pct(r.dateRate)}</strong><span class="muted small">{pct(r.secondRate, 0)} get a second</span></div>
				<div><span class="muted small">Best weekday</span><strong>{bestDay?.name ?? '–'}</strong><span class="muted small">{bestDay ? `${pct(bestDay.rate)} match rate` : 'needs more likes'}</span></div>
			</div>
			<div class="card stack">
				<h2>Funnel</h2>
				{#each funnel(t, dates) as s, i}
					<div class="step">
						<span>{s.name}</span>
						<div class="bar"><div style:width="{t.likes ? Math.max(1, (Math.log10(s.n + 1) / Math.log10(t.likes + 1)) * 100) : 0}%"></div></div>
						<span class="num">{s.n}</span>
						<span class="muted small num">{i ? pct(s.of, 0) : ''}</span>
					</div>
				{/each}
				<p class="muted small">Bars are on a log scale, so later steps stay visible.</p>
			</div>
			{#if months.length > 1}
				<div class="card stack">
					<h2>Match rate by month</h2>
					<svg viewBox="0 0 300 100" preserveAspectRatio="none" role="img" aria-label="Match rate by month">
						<polyline points={line(months.map((m) => (m.likes ? m.matches / m.likes : null)))} />
					</svg>
					<div class="row muted small"><span>{months[0].month}</span><span class="saved">{months.at(-1)!.month}</span></div>
				</div>
			{/if}
			{#if months.length}
				<div class="card stack">
					<h2>Months</h2>
					<div class="scroll">
						<table>
							<thead><tr><th>Month</th><th>Likes</th><th>Passes</th><th>Matches</th><th>Rate</th><th>Sent</th><th>Got</th></tr></thead>
							<tbody>
								{#each months.toReversed() as m}
									<tr><td>{m.month}</td><td>{m.likes}</td><td>{m.passes}</td><td>{m.matches}</td><td>{pct(m.likes ? m.matches / m.likes : null)}</td><td>{m.sent}</td><td>{m.received}</td></tr>
								{/each}
							</tbody>
						</table>
					</div>
				</div>
				<div class="card stack">
					<h2>Weekdays</h2>
					<div class="scroll">
						<table>
							<thead><tr><th></th>{#each weekdays as w}<th>{w.name}</th>{/each}</tr></thead>
							<tbody>
								<tr><td>Likes</td>{#each weekdays as w}<td>{w.likes}</td>{/each}</tr>
								<tr><td>Matches</td>{#each weekdays as w}<td>{w.matches}</td>{/each}</tr>
								<tr><td>Rate</td>{#each weekdays as w}<td>{pct(w.rate, 0)}</td>{/each}</tr>
							</tbody>
						</table>
					</div>
				</div>
			{/if}
			<div class="card totals">
				{#each COUNTS as k}<span class="muted">{COUNT_NAME[k]}</span><span class="num">{t[k]}</span>{/each}
				<span class="muted">Dates</span><span class="num">{dates.length}</span>
				<span class="muted">Spent on dates</span><span class="num">{spent} kr</span>
				<span class="muted">Average date rating</span><span class="num">{num(rated.length ? rated.reduce((s, x) => s + x.rating!, 0) / rated.length : null)}</span>
			</div>

		{:else if tab === 'Dates'}
			<form class="card stack" onsubmit={(e) => (e.preventDefault(), addDate())}>
				<h2>Add a date</h2>
				<div class="grid">
					<label>Day <input type="date" bind:value={newDate.day} required /></label>
					<label>Met on <select bind:value={newDate.app}>{#each APPS as a}<option value={a}>{APP_NAME[a]}</option>{/each}</select></label>
					<label>Who <input bind:value={newDate.who} maxlength="40" placeholder="Nickname or initials" /></label>
					<label>Date number <input type="number" min="1" bind:value={newDate.nth} /></label>
					<label>Rating 1–10 <input type="number" min="1" max="10" bind:value={newDate.rating} /></label>
					<label>Cost (kr) <input type="number" min="0" bind:value={newDate.cost} /></label>
				</div>
				<label>Notes <textarea bind:value={newDate.notes} maxlength="500" rows="2"></textarea></label>
				<button>Add date</button>
			</form>
			{#each d.dates as x, i}
				<div class="card stack">
					<div class="row">
						<strong>{x.who || 'Someone'}</strong>
						<span class="muted small">{x.nth === 1 ? 'first' : `date ${x.nth}`} · {APP_NAME[x.app]} · {x.day}</span>
						<button type="button" class="ghost saved" onclick={() => d!.dates.splice(i, 1)}>Remove</button>
					</div>
					<span class="muted small">{x.rating ? `${x.rating}/10` : 'Not rated'}{x.cost ? ` · ${x.cost} kr` : ''}</span>
					{#if x.notes}<p>{x.notes}</p>{/if}
				</div>
			{/each}

		{:else if tab === 'Profiles'}
			<p class="muted">Note each change to your photos or bio. Each version is credited with the likes and matches from its first day until the next version for the same app, so you can see which photo set works.</p>
			{#each versions as v, i}
				<div class="card stack">
					<div class="row">
						<strong>{APP_NAME[v.profile.app]}</strong>
						<span class="muted small">from {v.profile.since}{v.until ? ` to ${v.until}` : ', live now'}</span>
						<button type="button" class="ghost saved" onclick={() => d!.profiles.splice(d!.profiles.indexOf(v.profile), 1)}>Remove</button>
					</div>
					<p><strong>{pct(v.matchRate)}</strong> match rate <span class="muted small">· {v.matches} matches from {v.likes} likes over {v.days} active days</span></p>
					{#if i < versions.length - 1}
						{@const prev = versions.slice(i + 1).find((p) => p.profile.app === v.profile.app)}
						{#if prev && v.matchRate !== null && prev.matchRate !== null}
							<span class="small" class:ok={v.matchRate >= prev.matchRate} class:no={v.matchRate < prev.matchRate}>
								{v.matchRate >= prev.matchRate ? '▲' : '▼'} {(Math.abs(v.matchRate - prev.matchRate) * 100).toFixed(1)} percentage points against the version before
							</span>
						{/if}
					{/if}
					{#if v.profile.photos.length}
						<ol class="small">{#each v.profile.photos as p}<li>{p}</li>{/each}</ol>
					{/if}
					{#if v.profile.bio}<p class="muted small">Bio: {v.profile.bio}</p>{/if}
					{#if v.profile.notes}<p class="muted small">{v.profile.notes}</p>{/if}
				</div>
			{/each}
			<form class="card stack" onsubmit={(e) => (e.preventDefault(), addProfile())}>
				<h2>New profile version</h2>
				<div class="grid">
					<label>App <select bind:value={newProfile.app}>{#each APPS as a}<option value={a}>{APP_NAME[a]}</option>{/each}</select></label>
					<label>Live from <input type="date" bind:value={newProfile.since} required /></label>
				</div>
				<label>Photos, in order, one per line <textarea bind:value={newProfile.photos} rows="4" placeholder={'Smiling, hiking, close-up\nWith friends at a wedding'}></textarea></label>
				<label>Bio or prompts <textarea bind:value={newProfile.bio} maxlength="500" rows="2"></textarea></label>
				<label>Notes <input bind:value={newProfile.notes} maxlength="500" /></label>
				<button>Add version</button>
			</form>

		{:else}
			{#if note}<p class="card">{note}</p>{/if}
			<div class="card stack">
				<h2>Import an export</h2>
				<p class="muted small">
					The file is read on this device and only daily counts are saved. Your matches' names and messages stay in the file.
					Import a newer export any time: it replaces that app's days it covers. How to request one is in the setup backlog.
				</p>
				<label>Tinder: <code>data.json</code> from the zip <input type="file" accept=".json,application/json" onchange={(e) => importFile('tinder', e)} /></label>
				<label>Hinge: <code>matches.json</code> from the zip <input type="file" accept=".json,application/json" onchange={(e) => importFile('hinge', e)} /></label>
				{#if d.imports.length}
					<div class="totals small">
						{#each d.imports.toReversed().slice(0, 10) as x}
							<span class="muted">{x.at} · {APP_NAME[x.app]}</span><span class="num">{x.from} to {x.to}</span>
						{/each}
					</div>
				{/if}
			</div>
			<form class="card stack" onsubmit={(e) => (e.preventDefault(), addCounts())}>
				<h2>Type in counts</h2>
				<p class="muted small">For apps without an export, or until the next one. Counts add to that day; a later import of the same days replaces them.</p>
				<div class="grid">
					<label>App <select bind:value={manualApp}>{#each APPS as a}<option value={a}>{APP_NAME[a]}</option>{/each}</select></label>
					<label>Day <input type="date" bind:value={manualDay} required /></label>
					{#each COUNTS as k}
						<label>{COUNT_NAME[k]} <input type="number" min="0" bind:value={manual[k]} /></label>
					{/each}
				</div>
				<button>Add counts</button>
			</form>
		{/if}
	{:else if error}
		<p class="error">{error}</p>
	{/if}
</section>

<style>
	.tiles {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(9rem, 1fr));
		gap: 1rem;
	}
	.tiles div {
		display: grid;
		gap: 0.1rem;
	}
	.tiles strong {
		font-size: 1.5rem;
	}
	.step {
		display: grid;
		grid-template-columns: 7.5rem 1fr 3.5rem 2.5rem;
		align-items: center;
		gap: 0.5rem;
	}
	.grid {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(9rem, 1fr));
		gap: 0.6rem;
	}
	label {
		display: grid;
		gap: 0.2rem;
	}
	.scroll {
		overflow-x: auto;
	}
	table {
		border-collapse: collapse;
		width: 100%;
		font-variant-numeric: tabular-nums;
	}
	th,
	td {
		padding: 0.25rem 0.5rem;
		text-align: right;
		white-space: nowrap;
	}
	th:first-child,
	td:first-child {
		text-align: left;
	}
	svg {
		width: 100%;
		height: 100px;
	}
	polyline {
		fill: none;
		stroke: var(--accent);
		stroke-width: 2;
		vector-effect: non-scaling-stroke;
	}
	button.link {
		background: none;
		border: 0;
		padding: 0;
		color: var(--accent);
		text-decoration: underline;
	}
</style>
