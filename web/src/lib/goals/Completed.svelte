<script lang="ts">
	/** Goals that reached their target, money and life together, most recently completed first. */
	import { AREAS, label, sek, type Economy } from '#lib/economy.ts';

	let { e }: { e: Economy } = $props();

	const done = $derived(
		[
			...e.goals.map((g) => ({
				name: `💰 ${label(g)}`,
				what: g.kind === 'debt' ? `${sek(g.target)} owed` : sek(g.target),
				on: g.completed
			})),
			...e.life.map((g) => ({
				name: `${AREAS.find((a) => a.id === g.area)?.icon ?? '⭐'} ${g.name}`,
				what: g.steps.length ? `${g.steps.length} steps` : `${g.target}${g.unit ? ' ' + g.unit : ''}`,
				on: g.completed
			}))
		]
			.filter((g) => g.on)
			.sort((a, b) => b.on!.localeCompare(a.on!))
	);
	const day = (d: string) =>
		new Date(d + 'T00:00:00').toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' });
</script>

<div class="card stack">
	{#each done as g}
		<div class="row">
			<span>{g.name} <span class="muted small">· {g.what}</span></span>
			<span class="muted small saved">✓ {day(g.on!)}</span>
		</div>
	{:else}
		<p class="muted">No completed goals yet. A goal moves here the day it reaches 100%.</p>
	{/each}
</div>
