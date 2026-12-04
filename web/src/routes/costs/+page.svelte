<!--
	What the project costs, in SEK. The costs are fixed facts written here; only the earn apps'
	totals are typed in, and they are kept with the economy page's data.
-->
<script lang="ts">
	import { api } from '#lib/api.ts';
	import { sek, type Economy } from '#lib/economy.ts';
	import { slotAt, slotSpan, type Slot } from '#lib/electricity.ts';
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
	// The Pi's power, estimated: a Pi 5 with an SSD, fan and the hub's containers, around the
	// clock, plus the adapter's loss. The Pi can't measure its own draw; change it here if a plug
	// meter says otherwise.
	const WATTS = 7;
	const KWH_MONTH = (WATTS * 24 * 30) / 1000;
	// On top of the spot price: energy tax and a typical grid fee per kWh, then 25% VAT on all.
	const FEES = 0.7;
	const allIn = (spot: number) => (spot + FEES) * 1.25;

	type Electricity = { zone: string; today: Slot[]; tomorrow: Slot[]; month_average: number | null; error: string };
	let el = $state<Electricity | null>(null);
	$effect(() => {
		api<Electricity>('/electricity')
			.then((r) => (el = r))
			.catch(() => (el = null));
	});

	const power = $derived(el?.month_average == null ? null : KWH_MONTH * allIn(el.month_average));
	const running = $derived(
		power === null
			? RUNNING
			: [...RUNNING, { name: `Pi electricity, about ${WATTS} W all day`, paid: `${KWH_MONTH.toFixed(1)} kWh a month`, month: power }]
	);
	const oneOff = ONE_OFF.reduce((s, x) => s + x.sek, 0);
	const perMonth = $derived(running.reduce((s, x) => s + x.month, 0));

	const ore = (sek: number) => `${Math.round(sek * 100)} öre`;
	const hour = (iso: string) => iso.slice(11, 16);
	// The slot that is on now, and the cheapest of a day.
	const nowSlot = (slots: Slot[]) => slots.findLast((x) => new Date(x.start) <= new Date());
	const cheapest = (slots: Slot[]) => slots.reduce((a, b) => (b.sek < a.sek ? b : a));

	// The bar pointed at or tapped, to show its time and price. A tap keeps it until the next one.
	let picked = $state<{ day: string; i: number } | null>(null);
	function pick(ev: PointerEvent, day: string, n: number) {
		const box = (ev.currentTarget as SVGElement).getBoundingClientRect();
		picked = { day, i: slotAt((ev.clientX - box.left) / box.width, n) };
	}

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
				{#each running as x}
					<tr><td>{x.name}</td><td>{x.paid}</td><td class="num">{sek(x.month)}</td></tr>
				{/each}
				<tr><th>Total</th><td></td><th class="num">{sek(perMonth)}</th></tr>
			</tbody>
		</table>
		<p class="muted small">{sek(perMonth * 12)} a year.</p>
		{#if power !== null}
			<p class="muted small">
				Electricity at the last month's spot average plus about {ore(FEES)} tax and grid fee per kWh, and VAT.
			</p>
		{/if}
	</div>

	{#if el}
		<div class="card stack">
			<h2>Electricity, {el.zone}</h2>
			{#if el.error}<p class="error">{el.error}</p>{/if}
			{#each [['Today', el.today], ['Tomorrow', el.tomorrow]] as const as [day, slots]}
				{#if slots.length}
					{@const top = Math.max(...slots.map((x) => x.sek), 0.01)}
					{@const low = cheapest(slots)}
					<p>
						<strong>{day}</strong>
						{#if day === 'Today' && nowSlot(slots)}now {ore(nowSlot(slots)!.sek)},{/if}
						cheapest {ore(low.sek)} at {hour(low.start)}
					</p>
					{@const at = picked?.day === day ? picked.i : null}
					<svg
						viewBox="0 0 {slots.length} 40"
						preserveAspectRatio="none"
						role="img"
						aria-label="{day}'s prices"
						onpointermove={(ev) => pick(ev, day, slots.length)}
						onpointerdown={(ev) => pick(ev, day, slots.length)}
						onpointerleave={(ev) => ev.pointerType === 'mouse' && (picked = null)}
					>
						{#each slots as x, i}
							<rect class:now={day === 'Today' && x === nowSlot(slots)} class:at={i === at} x={i + 0.1} width="0.8" y={40 - (Math.max(0, x.sek) / top) * 40} height={(Math.max(0, x.sek) / top) * 40} />
						{/each}
					</svg>
					<div class="row muted small">
						<span>00:00</span>
						{#if at !== null}<strong>{slotSpan(slots, at)} · {ore(slots[at].sek)}</strong>{:else}<span>Point at a bar for its price</span>{/if}
						<span>23:59</span>
					</div>
				{:else if day === 'Tomorrow'}
					<p class="muted small">Tomorrow's prices come around 13:00.</p>
				{/if}
			{/each}
			<p class="muted small">Spot prices without tax, grid fee or VAT, from elprisetjustnu.se.</p>
		</div>
	{/if}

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
			{#if power !== null}
				<p class="muted small">
					The Pi's power costs about {sek(power)} a month, so the earn apps make a profit once they bring in more than
					${(power / USD).toFixed(2)} a month together.
				</p>
			{/if}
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
	svg {
		width: 100%;
		height: 60px;
		touch-action: pan-y;
	}
	rect {
		fill: var(--accent);
		opacity: 0.5;
	}
	rect.now {
		opacity: 1;
	}
	rect.at {
		fill: var(--text);
		opacity: 1;
	}
	.error {
		color: var(--danger);
	}
</style>
