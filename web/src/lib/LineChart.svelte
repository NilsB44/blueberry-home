<script module lang="ts">
	export type Series = { label: string; color: string; values: (number | null)[] };
</script>

<script lang="ts">
	/** Lines over time, one per series, on a shared scale from 0. Point at or tap a time to see
	 * every series' value then (a tap keeps it); otherwise the legend shows the last. A gap where a value is null. */
	let {
		x,
		series,
		format = (v: number) => String(Math.round(v)),
		label = 'Chart'
	}: { x: string[]; series: Series[]; format?: (v: number) => string; label?: string } = $props();

	let at = $state<number | null>(null);
	// The top of the scale: a round number just above the highest value, like 0.25 or 4 000.
	const top = $derived.by(() => {
		const max = Math.max(...series.flatMap((s) => s.values.filter((v): v is number => v !== null)), 0) * 1.05;
		if (!(max > 0)) return 1;
		const step = 10 ** Math.floor(Math.log10(max));
		return [1, 2, 2.5, 5, 10].map((m) => m * step).find((t) => t >= max)!;
	});
	const px = (i: number) => (x.length > 1 ? (i / (x.length - 1)) * 300 : 150);
	const py = (v: number) => 100 - (v / top) * 100;
	// Each run of values without a gap, as the points of one polyline.
	const runs = (values: (number | null)[]) =>
		values
			.map((v, i) => (v === null ? '|' : `${px(i)},${py(v)}`))
			.join(' ')
			.split('|')
			.map((r) => r.trim())
			.filter(Boolean);
	const shown = $derived(at ?? x.length - 1);

	function point(ev: PointerEvent) {
		const box = (ev.currentTarget as SVGElement).getBoundingClientRect();
		at = Math.max(0, Math.min(x.length - 1, Math.round(((ev.clientX - box.left) / box.width) * (x.length - 1))));
	}
</script>

<div class="chart">
	<div class="plot">
		<span class="muted small top">{format(top)}</span>
		<svg viewBox="0 0 300 100" preserveAspectRatio="none" role="img" aria-label={label} onpointermove={point} onpointerdown={point} onpointerleave={(ev) => ev.pointerType === 'mouse' && (at = null)}>
			<line class="axis" x1="0" x2="300" y1="100" y2="100" />
			<line class="axis" x1="0" x2="300" y1="50" y2="50" />
			{#if at !== null}<line class="axis" x1={px(at)} x2={px(at)} y1="0" y2="100" />{/if}
			{#each series as s (s.label)}
				{#each runs(s.values) as points}<polyline {points} stroke={s.color} />{/each}
			{/each}
		</svg>
	</div>
	<div class="row muted small"><span>{x[0]}</span><strong>{x[shown]}</strong><span>{x.at(-1)}</span></div>
	<div class="legend small">
		{#each series as s (s.label)}
			<span><i style:background={s.color}></i>{s.label} <strong class="num">{s.values[shown] === null ? '–' : format(s.values[shown]!)}</strong></span>
		{/each}
	</div>
</div>

<style>
	.plot {
		position: relative;
	}
	.row {
		display: flex;
		justify-content: space-between;
		gap: 0.5rem;
	}
	.top {
		position: absolute;
		top: -0.2rem;
		left: 0;
	}
	svg {
		width: 100%;
		height: 10rem;
		touch-action: pan-y;
	}
	polyline {
		fill: none;
		stroke-width: 2;
		vector-effect: non-scaling-stroke;
	}
	.axis {
		stroke: var(--muted);
		stroke-width: 1;
		opacity: 0.3;
		vector-effect: non-scaling-stroke;
	}
	.legend {
		display: flex;
		flex-wrap: wrap;
		gap: 0.25rem 0.9rem;
	}
	i {
		display: inline-block;
		width: 0.6rem;
		height: 0.6rem;
		border-radius: 50%;
		margin-right: 0.3rem;
	}
</style>
