<script lang="ts">
	/** Try other savings, returns and yields on the money goals, and compare with others your age. */
	import {
		AVANZA_BY_AGE,
		label,
		monthName,
		plan,
		project,
		sek,
		span,
		withExtra,
		type Economy
	} from '#lib/economy.ts';

	let { e }: { e: Economy } = $props();

	// Never saved: starts from the saved assumptions, as the page is opened.
	let w = $state({ extra: 0, return_pct: 7, dividend_pct: 3 });
	$effect.pre(() => {
		w = { extra: 0, ...$state.snapshot(e.growth) };
	});
</script>

<div class="card stack">
	<h2>What if</h2>
	<label>
		<span class="row">Extra invested each month <span class="saved">{sek(w.extra)}</span></span>
		<input type="range" min="0" max="20000" step="250" bind:value={w.extra} />
	</label>
	<label>
		<span class="row">Yearly return <span class="saved">{w.return_pct}%</span></span>
		<input type="range" min="0" max="15" step="0.5" bind:value={w.return_pct} />
	</label>
	<label>
		<span class="row">Dividend yield <span class="saved">{w.dividend_pct}%</span></span>
		<input type="range" min="0" max="8" step="0.25" bind:value={w.dividend_pct} />
	</label>
	<button type="button" class="ghost" onclick={() => (w = { extra: 0, ...e.growth })}>Reset</button>
	<p class="muted small">Nothing here is saved. The extra goes into investments, so it doesn't pay off loans.</p>
</div>
<div class="card stack">
	{#each e.goals as g}
		{@const now = plan(g, e).reached}
		{@const alt = plan(g, e, w, w.extra).reached}
		<div class="row">
			<span>{label(g)}</span>
			<span class="saved num">
				{alt === 0 ? 'Reached' : alt === null ? 'Not in 50 years' : monthName(alt)}
				{#if now !== null && alt !== null && now !== alt}
					<span class="small" class:ok={alt < now} class:no={alt > now}>
						{span(Math.abs(now - alt))} {alt < now ? 'sooner' : 'later'}
					</span>
				{/if}
			</span>
		</div>
	{:else}
		<p class="muted">Add goals on the Money tab to see how these change them.</p>
	{/each}
</div>
<div class="card stack">
	<h2>Compared with Avanza savers</h2>
	<label class="inline small">
		Born <input class="short" type="number" min="1900" max="2100" bind:value={e.born} aria-label="Birth year" />
	</label>
	{#if e.born}
		{@const inv = project({ name: '', kind: 'investments', target: Infinity }, withExtra(e, w.extra), w).points}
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
			"You" is your investments, projected with the numbers above. Median and average are what Avanza's
			customers of that age held there in October 2021. Sweden has no public statistics for total net
			worth by age since 2007, so this compares investments only.
		</p>
	{/if}
</div>
