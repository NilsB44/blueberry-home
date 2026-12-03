<script lang="ts">
	/** Try other savings, returns and yields on the money goals. */
	import {
		label,
		monthName,
		plan,
		sek,
		span,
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
