<!--
	What the project costs, in SEK. The costs are fixed facts written here; only the earn apps'
	totals are typed in, and they are kept with the economy page's data.
-->
<script lang="ts">
	import { api } from '#lib/api.ts';
	import { sek, type Economy } from '#lib/economy.ts';
	import { session } from '#lib/session.svelte.ts';

	// Fixed, so the numbers don't move with the exchange rate. Change it here if it drifts far.
	const USD = 9.5;
	const usd = (n: number) => Math.round(n * USD);

	const ONE_OFF = [
		{ name: 'Raspberry Pi, fan and AC adapter', paid: 'about 1,800 SEK', sek: 1800 },
		{ name: 'microSD card, 64 GB', paid: '128 SEK', sek: 128 },
		{ name: 'Domain nilshome.org on Cloudflare, first year', paid: '$8.50', sek: usd(8.5) }
	];
	const RUNNING = [
		{ name: 'Domain renewal (auto-renew, from year two)', paid: '$11.20 a year', month: usd(11.2) / 12 },
		{ name: 'Claude Pro', paid: '$20 a month', month: usd(20) }
	];
	const oneOff = ONE_OFF.reduce((s, x) => s + x.sek, 0);
	const perMonth = RUNNING.reduce((s, x) => s + x.month, 0);

	let e = $state<Economy | null>(null);
	let error = $state('');
	let saved = $state('');

	$effect(() => {
		if (session.user?.is_owner)
			api<Economy>('/economy')
				.then((r) => (e = r))
				.catch((err) => (error = err.message));
	});

	async function save() {
		if (!e) return;
		// An emptied field counts as nothing earned.
		e.earned.earnapp ||= 0;
		e.earned.honeygain ||= 0;
		try {
			await api('/economy', {
				method: 'PUT',
				body: JSON.stringify(e),
				headers: { 'content-type': 'application/json' }
			});
			error = '';
			saved = 'Saved';
		} catch (err) {
			error = (err as Error).message;
			saved = '';
		}
	}

	const earned = $derived(e ? usd(e.earned.earnapp + e.earned.honeygain) : 0);
</script>

<section>
	<div class="row">
		<h1>Costs</h1>
		<span class="muted small">{saved}</span>
	</div>
	<p class="muted">
		What the hub has cost, in SEK. Dollar prices use a fixed 1 USD = {USD.toFixed(2)} SEK.
	</p>

	<div class="card stack">
		<h2>One-off</h2>
		<table>
			<thead><tr><th>Item</th><th>Paid</th><th class="num">SEK</th></tr></thead>
			<tbody>
				{#each ONE_OFF as x}
					<tr><td>{x.name}</td><td>{x.paid}</td><td class="num">{sek(x.sek)}</td></tr>
				{/each}
				<tr><th>Total</th><td></td><th class="num">{sek(oneOff)}</th></tr>
			</tbody>
		</table>
	</div>

	<div class="card stack">
		<h2>Running</h2>
		<table>
			<thead><tr><th>Item</th><th>Paid</th><th class="num">SEK a month</th></tr></thead>
			<tbody>
				{#each RUNNING as x}
					<tr><td>{x.name}</td><td>{x.paid}</td><td class="num">{sek(x.month)}</td></tr>
				{/each}
				<tr><th>Total</th><td></td><th class="num">{sek(perMonth)}</th></tr>
			</tbody>
		</table>
		<p class="muted small">{sek(perMonth * 12)} a year.</p>
	</div>

	<div class="card stack">
		<h2>Earned</h2>
		{#if !session.user?.is_owner}
			<p class="muted">Only the hub's owner can see this.</p>
		{:else if e}
			<p class="muted small">
				The total each app has made, in dollars, from its own dashboard. Honeygain shows credits:
				1,000 credits = $1.
			</p>
			<label>
				EarnApp, $
				<input type="number" min="0" step="0.01" bind:value={e.earned.earnapp} onchange={save} />
			</label>
			<label>
				Honeygain, $
				<input type="number" min="0" step="0.01" bind:value={e.earned.honeygain} onchange={save} />
			</label>
			<p>
				Earned <strong>{sek(earned)}</strong>, so <strong>{sek(Math.max(0, oneOff - earned))}</strong>
				of the one-off cost is still to pay back.
			</p>
		{/if}
		{#if error}<p class="error">{error}</p>{/if}
	</div>
</section>

<style>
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
	.row {
		display: flex;
		align-items: baseline;
		justify-content: space-between;
	}
	.stack {
		display: grid;
		gap: 0.6rem;
		min-width: 0;
	}
	label {
		display: grid;
		gap: 0.25rem;
	}
	table {
		border-collapse: collapse;
		width: 100%;
		font-size: 0.9rem;
	}
	th,
	td {
		text-align: left;
		vertical-align: top;
		padding: 0.4rem 0.5rem;
		border-bottom: 1px solid var(--border);
	}
	thead th {
		color: var(--muted);
		font-weight: 600;
	}
	.small {
		font-size: 0.85rem;
	}
	.num {
		text-align: right;
		white-space: nowrap;
	}
</style>
