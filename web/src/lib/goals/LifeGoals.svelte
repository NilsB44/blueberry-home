<script lang="ts">
	/** Goals outside money: a count like books read of 20, or a list of steps. Easiest first. */
	import { api } from '#lib/api.ts';
	import { AREAS, goodreadsId, isoDate, lifeProgress, pace, type Economy, type LifeGoal } from '#lib/economy.ts';

	let { e }: { e: Economy } = $props();
	const goals = $derived(e.life);

	// Goodreads goals count the books read this year, asked for when the page opens.
	type Reading = { configured: boolean; this_year: number; by_year: Record<string, number>; recent: string[] };
	let reading = $state<Reading | null>(null);
	let readingError = $state('');
	let link = $state('');
	async function countBooks() {
		try {
			reading = await api<Reading>('/economy/goodreads');
			readingError = '';
			if (reading.configured) for (const g of e.life) if (g.goodreads) g.done = booksFor(g, reading);
		} catch (err) {
			readingError = (err as Error).message;
		}
	}
	// Books read in the deadline's year (this year when there is none).
	const booksFor = (g: LifeGoal, r: Reading) =>
		r.by_year[g.deadline?.slice(0, 4) ?? String(new Date().getFullYear())] ?? 0;

	let asked = false;
	$effect(() => {
		if (!asked && e.goodreads_id && e.life.some((g) => g.goodreads)) (asked = true), countBooks();
	});

	// The goal shown in full, and the one being set up or edited (saved only with Save goal).
	let open = $state<number | null>(null);
	let draft = $state<LifeGoal | null>(null);
	let steps = $state(false);

	const sorted = $derived(
		goals.map((g, i) => ({ g, i })).sort((a, b) => lifeProgress(b.g) - lifeProgress(a.g))
	);
	const icon = (g: LifeGoal) => AREAS.find((a) => a.id === g.area)?.icon ?? '⭐';
	const count = (g: LifeGoal) =>
		g.steps.length
			? `${g.steps.filter((s) => s.done).length}/${g.steps.length} steps`
			: `${g.done}/${g.target}${g.unit ? ' ' + g.unit : ''}`;
	const longDate = (d: string) =>
		new Date(d + 'T00:00:00').toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' });

	function edit(g: LifeGoal | null) {
		draft = g
			? $state.snapshot(g)
			: { name: '', area: 'learning', done: 0, target: 10, unit: '', steps: [], added: isoDate(), deadline: null };
		steps = !!draft.steps.length;
	}

	function save() {
		const d = $state.snapshot(draft!) as LifeGoal;
		d.steps = steps ? d.steps.filter((s) => s.name.trim()) : [];
		d.goodreads = !steps && !!d.goodreads;
		if (d.goodreads && goodreadsId(link)) e.goodreads_id = goodreadsId(link);
		if (!d.deadline) d.deadline = null;
		if (open === null) open = goals.push(d) - 1;
		else goals[open] = d;
		draft = null;
		// Saved first, so the count asks for the profile on screen.
		if (d.goodreads) setTimeout(countBooks, 1000);
	}

	const bump = (g: LifeGoal, by: number) => (g.done = Math.max(0, g.done + by));
</script>

{#if draft}
	{@const d = draft}
	<div class="card stack">
		<h2>{open === null ? 'New life goal' : 'Edit goal'}</h2>
		<label>Name <input bind:value={d.name} maxlength="60" placeholder="Like read 20 books, or speak Spanish" /></label>
		<div class="grid">
			<label>
				Area
				<select bind:value={d.area}>
					{#each AREAS as a}<option value={a.id}>{a.icon} {a.label}</option>{/each}
				</select>
			</label>
			<label>Deadline (optional) <input type="date" bind:value={d.deadline} /></label>
		</div>
		<div class="row">
			<button type="button" class="tab" class:on={!steps} onclick={() => (steps = false)}>Count</button>
			<button type="button" class="tab" class:on={steps} onclick={() => (steps = true)}>Steps</button>
		</div>
		{#if steps}
			{#each d.steps as s, i (i)}
				<div class="row">
					<input bind:value={s.name} maxlength="60" placeholder="Step {i + 1}" aria-label="Step {i + 1}" />
					<button type="button" class="ghost" onclick={() => d.steps.splice(i, 1)} aria-label="Remove step">✕</button>
				</div>
			{/each}
			<button type="button" class="ghost" onclick={() => d.steps.push({ name: '', done: false })}>Add a step</button>
		{:else}
			<div class="grid">
				<label>Done so far <input type="number" min="0" step="any" bind:value={d.done} disabled={d.goodreads} /></label>
				<label>Target <input type="number" min="1" step="any" bind:value={d.target} /></label>
				<label>Unit <input bind:value={d.unit} maxlength="20" placeholder="books, sessions, km" /></label>
			</div>
			<label class="inline">
				<input type="checkbox" bind:checked={d.goodreads} />
				Count books read on Goodreads (in the deadline's year, or this year)
			</label>
			{#if d.goodreads}
				<label>
					Your Goodreads profile link {e.goodreads_id ? '(saved, paste a new one to change it)' : ''}
					<input bind:value={link} placeholder="https://www.goodreads.com/user/show/…" />
				</label>
				<p class="muted small">Your "read" shelf must be public. Books count once you've set the day you read them.</p>
			{/if}
		{/if}
		<div class="row">
			<button type="button" onclick={save} disabled={!d.name.trim() || (!steps && !(d.target > 0)) || (!!d.goodreads && !steps && !e.goodreads_id && !goodreadsId(link))}
				>Save goal</button
			>
			<button type="button" class="ghost" onclick={() => (draft = null)}>Cancel</button>
			{#if open !== null}
				<button type="button" class="ghost saved" onclick={() => (goals.splice(open!, 1), (open = null), (draft = null))}>
					Remove
				</button>
			{/if}
		</div>
	</div>
{:else if open !== null && goals[open]}
	{@const g = goals[open]}
	{@const p = pace(g)}
	<div class="row">
		<button type="button" class="ghost" onclick={() => (open = null)}>← All goals</button>
		<button type="button" class="ghost saved" onclick={() => edit(g)}>Edit goal</button>
	</div>
	<div class="card stack">
		<h2>{icon(g)} {g.name}</h2>
		<p class="big">{count(g)}</p>
		<div class="bar"><div style:width="{lifeProgress(g) * 100}%"></div></div>
		{#if lifeProgress(g) >= 1}
			<p class="ok">Done!</p>
		{:else if p}
			<p class:no={p.late}>
				{#if p.late}
					The deadline, {longDate(g.deadline!)}, has passed.
				{:else}
					About <strong>{Math.round(p.perWeek * 10) / 10}</strong>
					{g.steps.length ? 'steps' : g.unit || 'more'} a week to make it by {longDate(g.deadline!)}.
				{/if}
			</p>
		{/if}
		{#if g.steps.length}
			<ul class="rules">
				{#each g.steps as s}
					<li><label class="inline"><input type="checkbox" bind:checked={s.done} /> {s.name}</label></li>
				{/each}
			</ul>
		{:else if !g.goodreads}
			<div class="row">
				<button type="button" class="ghost" onclick={() => bump(g, -1)} aria-label="One less">−1</button>
				<button type="button" onclick={() => bump(g, 1)}>+1 {g.unit}</button>
			</div>
		{/if}
		{#if g.goodreads}
			{#if readingError}
				<p class="error">{readingError}</p>
			{:else if reading?.recent.length}
				<p class="muted small">Latest: {reading.recent.join(', ')}</p>
			{/if}
			<p class="muted small">Counted from Goodreads each time you open this page.</p>
		{/if}
		<p class="muted small">Set {longDate(g.added)}.</p>
	</div>
{:else}
	<div class="card stack">
		{#each sorted as { g, i } (i)}
			<div class="life">
				<button type="button" class="option goal" onclick={() => (open = i)}>
					<span class="row">
						<span>{icon(g)} {g.name}</span>
						<span class="muted small saved">{count(g)}</span>
					</span>
					<span class="bar thin"><span style:width="{lifeProgress(g) * 100}%"></span></span>
				</button>
				{#if !g.steps.length && !g.goodreads && lifeProgress(g) < 1}
					<button type="button" class="ghost" onclick={() => bump(g, 1)} aria-label="Add one to {g.name}">+1</button>
				{/if}
			</div>
		{:else}
			<p class="muted">No life goals yet. Add one, like reading 20 books this year or training 3 times a week.</p>
		{/each}
		<button type="button" class="ghost" onclick={() => ((open = null), edit(null))}>Add a goal</button>
	</div>
{/if}

<style>
	.life {
		display: flex;
		gap: 0.4rem;
		align-items: stretch;
	}
	.life .goal {
		flex: 1;
	}
</style>
