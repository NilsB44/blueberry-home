<script lang="ts">
	/** What the money is in: everything owned, or one account, split by account, holding, type,
	 * sector or region, as a donut and a list. Tap a part to see what is in it. */
	import { AVANZA_BY_AGE, monthlyChange, pieces, project, sek, shareHistory, slices, type Economy, type Piece, type Prices } from '#lib/economy.ts';
	import LineChart from '#lib/LineChart.svelte';

	let { e, prices }: { e: Economy; prices: Prices } = $props();

	const BY = [
		['account', 'Account'],
		['name', 'Holding'],
		['type', 'Type'],
		['sector', 'Sector'],
		['region', 'Region']
	] as const;
	type By = (typeof BY)[number][0];

	// '' is everything owned, NO_PROPERTY everything but property accounts; otherwise the account looked into.
	const NO_PROPERTY = '\u0001';
	let scope = $state('');
	let by = $state<By>('type');
	let picked = $state<string | null>(null);
	let hover = $state<string | null>(null);

	const all = $derived(pieces(e, prices));
	const accounts = $derived([...new Set(all.map((p) => p.account))]);
	const one = $derived(scope === NO_PROPERTY ? '' : scope);
	const property = $derived(new Set(e.accounts.filter((a) => a.kind === 'property').map((a) => a.name)));
	const keep = $derived((p: Piece) => (one ? p.account === one : !scope || !property.has(p.account)));
	const list = $derived(all.filter(keep));
	const name = $derived(one || (scope ? 'everything you own but property' : 'everything you own'));
	const total = $derived(list.reduce((s, p) => s + p.value, 0));
	// SEK a year in dividends, from what Yahoo Finance says each holding pays.
	const dividends = $derived(list.reduce((s, p) => s + (p.value * p.dividend) / 100, 0));
	const parts = $derived(slices(list, by));
	// Where each part starts around the ring, out of 100, clockwise from the top.
	const starts = $derived(parts.map((_, i) => parts.slice(0, i).reduce((s, p) => s + p.share * 100, 0)));
	const shown = $derived(parts.find((p) => p.label === (hover ?? picked)));
	const color = (i: number, label: string) => (label === 'Other' || label === 'Not set' ? 'var(--muted)' : `var(--s${i + 1})`);
	// Each part's share in every noted month, for the chart over time.
	const over = $derived(shareHistory(e, keep, by, parts.map((p) => p.label)));
	const pct = (share: number) => `${(share * 100).toFixed(1)}%`;

	// The last year of monthly change, newest first, and the average month.
	const months = $derived(monthlyChange(e, one ? [one] : e.accounts.filter((a) => a.kind !== 'loan' && !(scope && property.has(a.name))).map((a) => a.name)).slice(-12).reverse());
	const avg = $derived(months.reduce((s, m) => s + m.pct, 0) / (months.length || 1));
	const widest = $derived(Math.max(...months.map((m) => Math.abs(m.pct)), 1e-9));
	const signed = (share: number) => `${share >= 0 ? '+' : '−'}${pct(Math.abs(share))}`;

	function choose(s: string, b: By) {
		(scope = s), (by = s && s !== NO_PROPERTY && b === 'account' ? 'name' : b), (picked = null);
	}
</script>

<div class="card stack analysis">
	<div class="grid">
		<label>
			Look at
			<select value={scope} onchange={(ev) => choose(ev.currentTarget.value, by)}>
				<option value="">Everything owned</option>
				{#if property.size}<option value={NO_PROPERTY}>Everything but property</option>{/if}
				{#each accounts as a}<option value={a}>{a}</option>{/each}
			</select>
		</label>
	</div>
	<div class="chips" role="group" aria-label="Split by">
		{#each BY as [id, label]}
			{#if !(one && id === 'account')}
				<button type="button" class="chip" class:on={by === id} aria-pressed={by === id} onclick={() => choose(scope, id)}>{label}</button>
			{/if}
		{/each}
	</div>

	{#if !list.length}
		<p class="muted">Nothing to split yet. Add accounts on Overview, and holdings with a price or a typed value.</p>
	{:else}
		<div class="donut">
			<svg viewBox="0 0 42 42" role="img" aria-label="Split by {by}">
				{#each parts as p, i (p.label)}
					<circle
						cx="21"
						cy="21"
						r="15.9155"
						stroke={color(i, p.label)}
						stroke-dasharray="{Math.max(0.01, p.share * 100 - (parts.length > 1 ? 0.8 : 0))} 100"
						stroke-dashoffset={-starts[i]}
						transform="rotate(-90 21 21)"
						class:dim={(hover ?? picked) !== null && (hover ?? picked) !== p.label}
						role="button"
						tabindex="-1"
						aria-label="{p.label} {pct(p.share)}"
						onmouseenter={() => (hover = p.label)}
						onmouseleave={() => (hover = null)}
						onclick={() => (picked = picked === p.label ? null : p.label)}
						onkeydown={() => {}}
					/>
				{/each}
			</svg>
			<div class="centre">
				{#if shown}
					<span class="small">{shown.label}</span>
					<strong>{pct(shown.share)}</strong>
					<span class="muted small">{sek(shown.value)}</span>
				{:else}
					<span class="muted small">{one || (scope ? 'All but property' : 'Everything')}</span>
					<strong>{sek(total)}</strong>
				{/if}
			</div>
		</div>

		<div>
			{#each parts as p, i (p.label)}
				<button
					type="button"
					class="ghost part"
					class:on={picked === p.label}
					onmouseenter={() => (hover = p.label)}
					onmouseleave={() => (hover = null)}
					onclick={() => (picked = picked === p.label ? null : p.label)}
				>
					<span class="swatch" style:background={color(i, p.label)}></span>
					<span class="grow">{p.label}</span>
					<span class="num small">{sek(p.value)}</span>
					<strong class="num">{pct(p.share)}</strong>
				</button>
				{#if picked === p.label && (p.items.length > 1 || p.items[0].name !== p.label)}
					<div class="inside">
						{#each p.items as x}
							<div class="small">
								<div class="row">
									<span class="grow">{x.name}{#if !one && by !== 'account'} <span class="muted">· {x.account}</span>{/if}</span>
									<span class="num">{sek(x.value)} · {pct(x.value / total)}</span>
								</div>
								<span class="muted">{x.type} · {x.sector} · {x.region}{x.dividend ? ` · ${x.dividend}% dividend` : ''}</span>
							</div>
						{/each}
					</div>
				{/if}
			{/each}
		</div>
		{#if over.length > 1}
			<h3 class="small">Shares over time</h3>
			<LineChart
				label="Shares of each {by} by month"
				x={over.map((m) => m.month)}
				series={parts.map((p, i) => ({ label: p.label, color: color(i, p.label), values: over.map((m) => m.shares[p.label]) }))}
				format={pct}
			/>
			<p class="muted small">From the note the page keeps of each month. Months before splits were noted show each account as one part.</p>
		{/if}
		{#if dividends > 0}
			<p>Dividends about <strong>{sek(dividends)}</strong> a year <span class="muted small">· a {pct(dividends / total)} yield on all of it</span></p>
		{/if}
		<p class="muted small">
			Shares of {one || `${name}, loans left out`}. Set each holding's and account's type, sector and
			region in its form; an account's part not in its holdings is shown as “the rest”.
		</p>
	{/if}
</div>

<div class="card stack analysis">
	<h2>Month by month</h2>
	{#if months.length}
		<p>
			Average <strong class={avg >= 0 ? 'ok' : 'no'}>{signed(avg)}</strong> a month
			<span class="muted small">· about {signed((1 + avg) ** 12 - 1)} a year</span>
		</p>
		{#each months as m (m.month)}
			<div class="month small">
				<span>{m.month}</span>
				<span class="bar" aria-hidden="true">
					<span class={m.pct >= 0 ? 'up' : 'down'} style:width="{(Math.abs(m.pct) / widest) * 50}%"></span>
				</span>
				<span class="num">{signed(m.pct)}</span>
				<span class="num muted">{m.change >= 0 ? '+' : '−'}{sek(Math.abs(m.change))}</span>
			</div>
		{/each}
		<p class="muted small">
			Change in {name} from one month's note to the next, the monthly savings set on each account
			taken off. Money put in by hand beyond that counts as change. The newest month is so far.
		</p>
	{:else}
		<p class="muted">Shows after two months of notes. The page notes each account's balance once a month when opened.</p>
	{/if}
</div>

<div class="card stack">
	<h2>Compared with Avanza savers</h2>
	<label class="inline small">
		Born <input class="short" type="number" min="1900" max="2100" bind:value={e.born} aria-label="Birth year" />
	</label>
	{#if e.born}
		{@const inv = project({ name: '', kind: 'investments', target: Infinity }, e.accounts, e.growth).points}
		<div class="ages">
			<span class="muted small">Age</span><span class="muted small num">You</span>
			<span class="muted small num">Median</span><span class="muted small num">Average</span>
			{#each AVANZA_BY_AGE as a}
				{@const m = (e.born + a.age - new Date().getFullYear()) * 12}
				{#if m >= -11 && m <= 600}
					{@const you = inv[Math.max(0, m)]}
					<span>{a.age}</span>
					<span class="num" class:ok={you >= a.median}>{sek(you)}</span>
					<span class="num">{sek(a.median)}</span><span class="num">{sek(a.mean)}</span>
				{/if}
			{/each}
		</div>
		<p class="muted small">
			"You" is your investments, projected with the goals page's assumptions. Median and average are what Avanza's
			customers of that age held there in October 2021. Sweden has no public statistics for total net
			worth by age since 2007, so this compares investments only.
		</p>
	{/if}
</div>

<style>
	/* Categorical colours in a fixed order, a step lighter on the dark surface. */
	.analysis {
		--s1: #257de0;
		--s2: #f47230;
		--s3: #00b894;
		--s4: #f2a600;
		--s5: #ee7fac;
		--s6: #008a17;
		--s7: #6a4ce2;
		--s8: #ec4647;
	}
	:global(:root[data-theme='dark']) .analysis {
		--s1: #338ced;
		--s2: #e76624;
		--s3: #00a888;
		--s4: #d28e05;
		--s5: #e24d8b;
		--s6: #0aac23;
		--s7: #9887ef;
		--s8: #eb6263;
	}
	@media (prefers-color-scheme: dark) {
		:global(:root:not([data-theme='light'])) .analysis {
			--s1: #338ced;
			--s2: #e76624;
			--s3: #00a888;
			--s4: #d28e05;
			--s5: #e24d8b;
			--s6: #0aac23;
			--s7: #9887ef;
			--s8: #eb6263;
		}
	}
	.chips {
		display: flex;
		flex-wrap: wrap;
		gap: 0.4rem;
	}
	.chip {
		background: var(--surface-2);
		color: var(--text);
		border: 1px solid var(--border);
		border-radius: 999px;
		padding: 0.35rem 0.9rem;
	}
	.chip.on {
		background: var(--accent);
		color: var(--accent-text);
		border-color: var(--accent);
	}
	.donut {
		position: relative;
		width: 240px;
		max-width: 100%;
		margin: 0 auto;
	}
	.donut svg {
		display: block;
		width: 100%;
		height: auto;
	}
	/* The page's line charts keep a thin stroke at any size; the ring's dashes are in its own units. */
	.donut circle {
		vector-effect: none;
		fill: none;
		stroke-width: 6;
		cursor: pointer;
		transition: opacity 0.15s;
	}
	.donut circle.dim {
		opacity: 0.3;
	}
	.centre {
		position: absolute;
		inset: 0;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		text-align: center;
		padding: 0 22%;
		pointer-events: none;
	}
	.part {
		display: flex;
		width: 100%;
		align-items: center;
		gap: 0.5rem;
		text-align: left;
		border-radius: 10px;
	}
	.part.on {
		background: var(--surface-2);
	}
	.swatch {
		flex: none;
		width: 0.8rem;
		height: 0.8rem;
		border-radius: 4px;
	}
	.grow {
		flex: 1;
		min-width: 0;
		overflow-wrap: anywhere;
	}
	.inside {
		padding: 0.25rem 0.5rem 0.5rem 1.8rem;
		display: grid;
		gap: 0.3rem;
	}
	.month {
		display: grid;
		grid-template-columns: 4.5rem 1fr 4rem 6.5rem;
		gap: 0.5rem;
		align-items: center;
	}
	.bar {
		position: relative;
		height: 0.7rem;
		border-left: 0;
	}
	.bar::before {
		content: '';
		position: absolute;
		left: 50%;
		top: -0.15rem;
		bottom: -0.15rem;
		border-left: 1px solid var(--border);
	}
	.bar span {
		position: absolute;
		top: 0;
		bottom: 0;
		border-radius: 4px;
	}
	.bar .up {
		left: 50%;
		background: var(--good);
	}
	.bar .down {
		right: 50%;
		background: var(--danger);
	}
	.inside .row {
		gap: 0.5rem;
		align-items: baseline;
	}
</style>
