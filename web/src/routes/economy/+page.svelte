<script lang="ts">
	import { api } from '#lib/api.ts';
	import '#lib/economy.css';
	import {
		chart,
		counted,
		current,
		autoTags,
		heldValue,
		historyOf,
		isoDate,
		byAccount,
		judge,
		KINDS,
		missing,
		REGIONS,
		SECTORS,
		TYPES,
		monthly,
		netWorth,
		sek,
		subscriptionsPerMonth,
		totalOf,
		trend,
		valueHistory,
		valueOf,
		addShares,
		priceKey,
		costOf,
		sortHoldings,
		SORTS,
		type Sort,
		CURRENCIES,
		currencyOf,
		record,
		syncAccounts,
		type Economy,
		type Holding,
		type Subscription,
		type Tags,
		type WishItem,
		ICONS,
		KIND_ICON
	} from '#lib/economy.ts';
	import EntryIcon from '#lib/EntryIcon.svelte';
	import ItemRow from '#lib/ItemRow.svelte';
	import Analysis from '#lib/Analysis.svelte';
	import { useEconomy, type PriceHistory } from '#lib/economyStore.svelte.ts';
	import { session } from '#lib/session.svelte.ts';

	const TABS = ['Overview', 'Holdings', 'Analysis', 'Subscriptions', 'Purchases'] as const;
	let tab = $state<(typeof TABS)[number]>('Overview');
	const eco = useEconomy();
	const e = $derived(eco.e);
	let open = $state<number | null>(null);
	// The holding being added or edited (its place in the list, null for a new one); saved into
	// the holdings only with Save holding, so a half-filled one never reaches the hub.
	let hold = $state<number | null>(null);
	let draft = $state<Holding | null>(null);
	let sortBy = $state<Sort>('value');
	let tried = $state(false);
	function editHolding(i: number | null) {
		hold = i;
		draft =
			i === null
				? { name: '', epic: '', quantity: 0, gav: 0, fx_epic: '', scale: 1, account: '', alert_pct: 0, alert_days: 7 }
				: { ...$state.snapshot(e!.holdings[i]) };
		tried = false;
		finding = null;
	}
	function saveHolding() {
		tried = true;
		if (missing(draft!).length) return;
		const d = $state.snapshot(draft!) as Holding;
		(d.name = d.name.trim()), (d.gav ||= 0), (d.alert_pct ||= 0), (d.value = d.epic ? 0 : d.value || 0);
		const was = hold === null ? null : e!.holdings[hold];
		if (hold === null) e!.holdings.push(d);
		else e!.holdings[hold] = d;
		keepBalances(was?.account, d.account);
		(draft = null), (finding = null);
		// A new holding, or a changed Yahoo symbol, is looked up now rather than next month; one not
		// on IG is then priced from Yahoo now rather than at the next check.
		eco.lookUp(e!).then(() => {
			if (!d.epic) checkPrices();
		});
	}

	// Shares bought since, like a monthly saving: added to the count without opening the holding.
	let more = $state<number | null>(null);
	function buyMore(i: number) {
		if (!(more! > 0)) return;
		const h = e!.holdings[i];
		e!.holdings[i] = addShares($state.snapshot(h) as Holding, more!, eco.ph.prices);
		keepBalances(h.account);
		more = null;
	}

	// A holding added, changed or removed breaks down its account's balance rather than changing it:
	// the rest is worked out again once every holding there has a price.
	function keepBalances(...names: (string | undefined)[]) {
		for (const a of e!.accounts) if (a.name && names.includes(a.name)) a.rest = null;
		syncAccounts(e!, eco.ph.prices), record(e!, undefined, eco.ph.prices);
	}
	function removeHolding(i: number) {
		const [h] = e!.holdings.splice(i, 1);
		keepBalances(h.account);
		draft = null;
	}

	// Every holding's dividend and sector from Yahoo Finance now, rather than once a month.
	let looking = $state(false);
	async function lookUpNow() {
		looking = true;
		await eco.lookUp(e!, true);
		looking = false;
	}

	// IG's market types that say what a holding is, for its type when the market is picked.
	const IG_TYPE: Record<string, string> = { SHARES: 'Stock', INDICES: 'Index' };
	// The market search for the draft's market or currency.
	type Market = { epic: string; name: string; type: string };
	let busy = $state(false);
	let finding = $state<'epic' | 'fx_epic' | null>(null);
	let term = $state('');
	let found = $state<Market[]>([]);

	async function run(f: () => Promise<unknown>) {
		busy = true;
		try {
			await f();
			eco.error = '';
		} catch (err) {
			eco.error = (err as Error).message;
		} finally {
			busy = false;
		}
	}

	// Saved first, so the check prices the holdings as they are on screen.
	const checkPrices = () =>
		run(async () => {
			await api('/economy', { method: 'PUT', json: e });
			await eco.loadPrices(api<PriceHistory>('/economy/prices/check', { method: 'POST' }));
		});

	const search = () =>
		run(async () => {
			found = await api<Market[]>(`/trading/markets?q=${encodeURIComponent(term)}`);
			if (!found.length) eco.error = 'IG found nothing by that name.';
		});

	// The OKX account's balance, fetched on demand with the hub's read-only key.
	let fetching = $state(false);
	let okxNote = $state('');
	async function fromOkx(a: Economy['accounts'][number]) {
		fetching = true;
		okxNote = '';
		try {
			const r = await api<{ usd: number; sek: number; usd_sek: number }>('/economy/okx', { method: 'POST' });
			a.balance = Math.round(r.sek);
			a.since = isoDate();
			okxNote = `$${r.usd.toFixed(2)} at ${r.usd_sek.toFixed(2)} SEK per USD.`;
		} catch (err) {
			okxNote = (err as Error).message;
		} finally {
			fetching = false;
		}
	}

	// The account or loan being added or edited (its place, null for a new one), saved only with Save.
	let acct = $state<{ i: number | null; d: Economy['accounts'][number]; tried: boolean } | null>(null);
	const editAccount = (i: number | null) =>
		(acct = {
			i,
			d: i === null ? { name: '', kind: 'cash', balance: 0, monthly: 0 } : { ...$state.snapshot(e!.accounts[i]), balance: current(e!.accounts[i]) },
			tried: false
		});
	const accountMissing = (a: Economy['accounts'][number]) =>
		[!a.name?.trim() && 'A name.', typeof a.balance !== 'number' && 'A balance (0 is fine).', !(Number(a.monthly) >= 0) && 'A monthly amount of 0 or more.'].filter(
			(x): x is string => !!x
		);
	// The balance typed is today's, so the monthly saving counts from today.
	function saveAccount() {
		acct!.tried = true;
		if (accountMissing(acct!.d).length) return;
		const d = $state.snapshot(acct!.d);
		(d.name = d.name.trim()), (d.monthly ||= 0), (d.since = isoDate()), (d.icon = d.icon?.trim() || null);
		// Typed with holdings counting toward it: the part they don't cover stays as its rest.
		const held = heldValue(e!, d.name, eco.ph.prices);
		d.rest = held === null ? null : Math.round(d.balance - held);
		if (acct!.i === null) e!.accounts.push(d);
		else e!.accounts[acct!.i] = d;
		acct = null;
	}

	// The subscription or purchase being added or edited, saved into its list only with Save.
	type Draft<T> = { i: number | null; d: T; tried: boolean } | null;
	let sub = $state<Draft<Subscription>>(null);
	let wish = $state<Draft<WishItem>>(null);
	const priced = (x: { name: string; price: number; uses?: number }) =>
		[
			!x.name?.trim() && 'A name.',
			!(x.price >= 0) && 'A price, 0 or more.',
			x.uses !== undefined && !(x.uses >= 0) && 'How many times you expect to use it, 0 or more.'
		].filter((m): m is string => !!m);
	// Puts the draft into the list if nothing is missing. Returns whether it did.
	function saveDraft<T extends { name: string; price: number }>(list: T[], r: NonNullable<Draft<T>>) {
		r.tried = true;
		if (priced(r.d).length) return false;
		const d = $state.snapshot(r.d) as T;
		d.name = d.name.trim();
		if (r.i === null) list.push(d);
		else list[r.i] = d;
		return true;
	}

	const today = () => new Date().toISOString().slice(0, 10);

	// One colour per kind of account, for the breakdown on the overview. Readable in both themes.
	const COLORS: Record<string, string> = {
		cash: '#3d8bd9',
		investment: 'var(--accent)',
		pension: '#2a9d8f',
		property: '#d98b2b',
		other: '#9aa1c4',
		loan: 'var(--danger)'
	};

	// Everything owned, loans left out, for the breakdown's percentages.
	const assets = (accounts: Economy['accounts']) => accounts.reduce((s, a) => s + (a.kind === 'loan' ? 0 : Math.max(0, current(a))), 0);
</script>

{#snippet needed(list: string[])}
	<div class="error small">
		Still needed before it can be saved:
		<ul>{#each list as n}<li>{n}</li>{/each}</ul>
	</div>
{/snippet}

{#snippet iconField(d: { icon?: string | null }, fallback: string)}
	<label>
		Icon
		<span class="row icon-row">
			<EntryIcon icon={d.icon} {fallback} />
			<input bind:value={d.icon} maxlength="100" list="icons" placeholder="Emoji or website, like avanza.se" />
		</span>
	</label>
{/snippet}

{#snippet subForm()}
	{@const d = sub!.d}
	<div class="stack edit">
		<div class="grid">
			<label>Name <input bind:value={d.name} maxlength="60" placeholder="Like Spotify" /></label>
			{@render iconField(d, '🔁')}
			<label>Price (SEK) <input type="number" min="0" step="any" bind:value={d.price} /></label>
			<label>
				Paid
				<select bind:value={d.period}>
					<option value="month">every month</option>
					<option value="year">every year</option>
				</select>
			</label>
		</div>
		{#if sub!.tried && priced(d).length}{@render needed(priced(d))}{/if}
		<div class="row">
			<button type="button" onclick={() => saveDraft(e!.subscriptions, sub!) && (sub = null)}>Save</button>
			<button type="button" class="ghost" onclick={() => (sub = null)}>Cancel</button>
		</div>
	</div>
{/snippet}

{#snippet wishForm()}
	{@const d = wish!.d}
	<div class="stack edit">
		<div class="grid">
			<label>What <input bind:value={d.name} maxlength="60" placeholder="Like new headphones" /></label>
			<label>Price (SEK) <input type="number" min="0" step="any" bind:value={d.price} /></label>
			<label>
				Expected uses
				<input type="number" min="0" bind:value={d.uses} />
				<span class="muted small">For the cost per use. 0 skips that rule.</span>
			</label>
		</div>
		{#if wish!.tried && priced(d).length}{@render needed(priced(d))}{/if}
		<div class="row">
			<button type="button" onclick={() => saveDraft(e!.wishlist, wish!) && (wish = null)}>Save</button>
			<button type="button" class="ghost" onclick={() => (wish = null)}>Cancel</button>
		</div>
	</div>
{/snippet}

{#snippet accountForm()}
	{@const d = acct!.d}
	<div class="stack edit">
		<div class="grid">
			<label>Name <input bind:value={d.name} maxlength="60" placeholder="Like Avanza, Mortgage or Apartment" /></label>
			<label>
				Kind
				<select bind:value={d.kind}>
					{#each KINDS as k}<option value={k.id}>{k.label}</option>{/each}
				</select>
			</label>
			{@render iconField(d, KIND_ICON[d.kind])}
			<label>
				{d.kind === 'loan' ? 'Owed today (SEK)' : d.kind === 'property' ? 'Estimated value (SEK)' : 'Balance today (SEK)'}
				<input type="number" step="any" bind:value={d.balance} />
				{#if d.kind === 'property'}<span class="muted small">Type a new estimate whenever you have one.</span>{/if}
			</label>
			{#if d.kind !== 'property' || d.monthly}
				<label>
					{d.kind === 'loan' ? 'Paid off' : 'Saved'} on the 25th (SEK)
					<input type="number" min="0" step="any" bind:value={d.monthly} />
					<span class="muted small">Added to the balance each month until you type a new balance.</span>
				</label>
			{/if}
		</div>
		{#if d.kind !== 'loan'}
			{@render tagFields(d, heldValue(e!, d.name, eco.ph.prices) !== null ? 'For the analysis tab, of the part its holdings don’t cover.' : 'For the analysis tab.')}
		{/if}
		{#if /okx/i.test(d.name)}
			<p class="small muted">
				<button type="button" class="ghost" disabled={fetching} onclick={() => fromOkx(d)}>
					{fetching ? 'Fetching…' : 'Update from OKX'}
				</button>
				{okxNote}
			</p>
		{/if}
		{#if acct!.tried && accountMissing(d).length}{@render needed(accountMissing(d))}{/if}
		<div class="row">
			<button type="button" onclick={saveAccount}>Save</button>
			<button type="button" class="ghost" onclick={() => (acct = null)}>Cancel</button>
		</div>
	</div>
{/snippet}

{#snippet tagFields(t: Tags, hint: string, auto: Tags = {})}
	<div class="grid">
		{#each [['Type', 'type', TYPES], ['Sector', 'sector', SECTORS], ['Region', 'region', REGIONS]] as const as [label, key, list]}
			<label>
				{label}
				<select bind:value={t[key]}>
					<option value="">{auto[key] && auto[key] !== 'Not set' ? `auto: ${auto[key]}` : 'not set'}</option>
					{#each list as v}<option value={v}>{v}</option>{/each}
				</select>
			</label>
		{/each}
	</div>
	<span class="muted small">{hint}</span>
{/snippet}

<section class="econ">
	<!-- The icon picker's choices: the built-in ones, then any other icon already used here. -->
	<datalist id="icons">
		{#each ICONS as o}<option value={o.value}>{o.label}</option>{/each}
		{#if e}
			{#each [...new Set([...e.accounts, ...e.subscriptions].map((x) => x.icon?.trim()))].filter((v) => v && !ICONS.some((o) => o.value === v)) as v}<option value={v}></option>{/each}
		{/if}
	</datalist>
	<div class="row">
		<h1>Economy</h1>
		<span class="muted small saved">{eco.saved}</span>
	</div>
	{#if !session.user?.is_owner}
		<p class="muted">Only the hub's owner can see this page.</p>
	{:else if e}
		<nav>
			{#each TABS as t}
				<button type="button" class="tab" class:on={tab === t} onclick={() => (tab = t)}>{t}</button>
			{/each}
		</nav>
		{#if eco.error}<p class="error">{eco.error}</p>{/if}

		{#if tab === 'Overview'}
			{@const shown = counted(e)}
			{@const nh = historyOf({ name: '', kind: 'net_worth', target: 0, accounts: [] }, { ...e, accounts: shown })}
			<div class="card stack">
				<p class="muted small">Net worth</p>
				<p class="big">{sek(netWorth(shown))}</p>
				{#if nh.length > 1}
					<svg viewBox="0 0 300 100" preserveAspectRatio="none" role="img" aria-label="Net worth by month">
						<polyline points={trend(nh.map((x) => x.value))} />
					</svg>
					<div class="row muted small"><span>{nh[0].month}</span><span class="saved">{nh.at(-1)!.month}</span></div>
				{/if}
				{#if assets(shown) > 0}
					<div class="split" role="img" aria-label="What you own, by kind">
						{#each KINDS as k}
							{@const sum = totalOf(shown, k.id)}
							{#if k.id !== 'loan' && sum > 0}<span style:flex-grow={sum} style:background={COLORS[k.id]}></span>{/if}
						{/each}
					</div>
				{/if}
				{#if e.accounts.some((a) => a.kind === 'property')}
					<label class="inline muted small">
						<input type="checkbox" checked={e.include_property !== false} onchange={(ev) => (e.include_property = ev.currentTarget.checked)} />
						Count property, like the home's estimated value
					</label>
				{/if}
				<div class="totals">
					{#each KINDS as k}
						{@const sum = totalOf(shown, k.id)}
						{#if sum}
							<span><i class="dot" style:background={COLORS[k.id]}></i>{k.label}</span>
							<span class="num">
								{k.id === 'loan' ? '−' : ''}{sek(sum)}
								{#if k.id !== 'loan' && assets(shown) > 0}<span class="muted small pct">{Math.round((sum / assets(shown)) * 100)}%</span>{/if}
							</span>
						{/if}
					{/each}
				</div>
			</div>
			<a class="card goal-link" href="/goals?tab=money">
				<span>🎯 Money goals <span class="muted small">· targets, projections and What if</span></span>
				<span class="muted">→</span>
			</a>
			<div class="card stack">
				<h2>Accounts and loans</h2>
				<p class="muted small">
					Today's balance for each. Enter a loan, like the mortgage, as what you owe. A monthly saving is added
					to the balance every 25th, and a monthly payoff taken off a loan, until you type a new one.
				</p>
				{#each e.accounts as a, i (i)}
					{#if acct?.i === i}{@render accountForm()}{:else}
						<ItemRow name={a.name} onedit={() => editAccount(i)} onremove={() => (e!.accounts.splice(i, 1), (acct = null))}>
							<EntryIcon icon={a.icon} fallback={KIND_ICON[a.kind]} />
							<span class="grow">
								{a.name} <span class="muted small">· {KINDS.find((k) => k.id === a.kind)?.label}</span>
								{#if a.monthly}<br /><span class="muted small">
										{a.kind === 'loan' ? '−' : '+'}{sek(a.monthly)} on the 25th</span
									>{/if}
							</span>
							<span class="num">{a.kind === 'loan' ? '−' : ''}{sek(current(a))}</span>
						</ItemRow>
					{/if}
				{/each}
				{#if acct?.i === null}{@render accountForm()}{:else}
					<button type="button" class="ghost" onclick={() => editAccount(null)}>Add an account or loan</button>
				{/if}
			</div>
		{:else if tab === 'Holdings'}
			{@const values = e.holdings.map((h) => valueOf(h, eco.ph.prices))}
			{@const value = values.reduce((s: number, v) => s + (v ?? 0), 0)}
			{@const unpriced = values.filter((v) => v === null).length}
			{@const costs = e.holdings.map((h) => costOf(h, eco.ph.prices))}
			<!-- The gain counts only holdings with both a price and a GAV, so a missing one never reads as a gain or loss. -->
			{@const both = values.map((v, i) => v !== null && costs[i] !== null)}
			{@const cost = costs.reduce((s: number, c, i) => s + (both[i] ? c! : 0), 0)}
			{@const paidValue = values.reduce((s: number, v, i) => s + (both[i] ? v! : 0), 0)}
			{@const hist = valueHistory(e.holdings, eco.ph.prices)}
			{@const hc = chart(hist.map((x) => x.value), cost, Math.max(1, hist.length - 1))}
			<div class="card stack">
				<p class="muted small">Holdings</p>
				{#if unpriced && unpriced === e.holdings.length}
					<p class="big muted">No prices yet</p>
				{:else}
					<p class="big">{sek(value)}</p>
				{/if}
				{#if unpriced && unpriced < e.holdings.length}
					<p class="muted small">{unpriced} without a price yet {unpriced === 1 ? 'is' : 'are'} left out.</p>
				{/if}
				{#if cost > 0}
					<p class={paidValue >= cost ? 'ok' : 'no'}>
						{paidValue >= cost ? '+' : '−'}{sek(Math.abs(paidValue - cost))}
						<span class="muted small">({Math.round(((paidValue - cost) / cost) * 1000) / 10}%) on {sek(cost)} paid, for those with a GAV</span>
					</p>
				{/if}
				{#if hist.length > 1}
					<svg viewBox="0 0 300 100" preserveAspectRatio="none" role="img" aria-label="Value over time">
						{#if cost > 0}<line class="target" x1="0" x2="300" y1={hc.target} y2={hc.target} />{/if}
						<polyline points={hc.line} />
					</svg>
					<div class="row muted small"><span>{hist[0].day}</span><span class="saved">{hist.at(-1)!.day}</span></div>
				{/if}
				<p class="muted small">
					Priced from IG, or Yahoo Finance for those not on IG, at 09:30, 16:00, 17:45 and 22:15, around Stockholm and New York opening and closing; a closed market keeps its last price. The dashed line is what you paid.
					{#if !eco.ph.ig_configured}Set up IG first (see the trading page's guide).{/if}
				</p>
				{#if eco.ph.error}<p class="error">{eco.ph.error}</p>{/if}
				<div class="row">
					<button type="button" class="ghost" disabled={busy || !e.holdings.length} onclick={checkPrices}>Check prices now</button>
					<button type="button" class="ghost" disabled={looking || !e.holdings.length} onclick={lookUpNow}>
						{looking ? 'Looking up…' : 'Look up from Yahoo now'}
					</button>
				</div>
				<p class="muted small">
					Dividends, type, sector and region come from Yahoo Finance once a month by themselves. {eco.looked}
				</p>
			</div>
			{#if draft}
				{@const d = draft}
				{@const needed = missing(d)}
				<div class="card stack">
					<h2>{hold === null ? 'New holding' : 'Edit holding'}</h2>
					<div class="grid">
						<label>Name <input bind:value={d.name} maxlength="60" placeholder="Like Cencora" /></label>
						<label>
							How many you own
							<input type="number" min="0" step="any" bind:value={d.quantity} />
							<span class="muted small">Shares, units or coins.</span>
						</label>
						<label>
							Priced in
							<select
								value={currencyOf(d)}
								onchange={(ev) => {
									const c = ev.currentTarget.value;
									if (c === 'other') ((finding = 'fx_epic'), (term = ''), (found = []));
									else ((d.fx_epic = CURRENCIES[c]), (d.fx_name = c === 'SEK' ? '' : `${c}/SEK`), (finding = null));
								}}
							>
								{#each Object.keys(CURRENCIES) as c}<option value={c}>{c}</option>{/each}
								<option value="other">{currencyOf(d) === 'other' && d.fx_epic ? d.fx_name || d.fx_epic : 'Other (search IG)'}</option>
							</select>
							<span class="muted small">The currency its market is quoted in. Set by itself from Yahoo when it isn't on IG.</span>
						</label>
						<label>
							GAV per share ({currencyOf(d) === 'other' ? d.fx_name?.slice(0, 3) || 'its currency' : currencyOf(d)})
							<input type="number" min="0" step="any" bind:value={d.gav} />
							<span class="muted small">The average price you paid for one, as Avanza shows it. 0 if you don't know: then no gain is shown.</span>
						</label>
						<label>
							Counts toward
							<select bind:value={d.account}>
								<option value="">no account</option>
								{#each e.accounts.filter((a) => a.kind !== 'loan') as a}<option value={a.name}>{a.name}</option>{/each}
							</select>
							<span class="muted small">Its balance stays as you typed it, then follows these holdings' prices; the analysis shows what it holds.</span>
						</label>
					</div>
					<div class="stack small">
						<div class="row">
							<span>
								IG market: <strong>{d.market_name || d.epic || 'not picked yet'}</strong>
								{#if d.market_name}<span class="muted">· {d.epic}</span>{/if}
							</span>
							<button type="button" class="ghost saved" onclick={() => ((finding = 'epic'), (term = d.name), (found = []))}>
								Find market
							</button>
						</div>
						<span class="muted">Where its daily price comes from. Search for it by name.</span>
						{#if d.epic}
							<button type="button" class="ghost" onclick={() => ((d.epic = ''), (d.market_name = ''))}>Not on IG? Price it from Yahoo instead</button>
						{:else}
							<span class="muted">Not on IG? Then its daily price comes from Yahoo Finance, by the symbol below.</span>
							<label>
								Only if Yahoo has no price either (most funds): its value today (SEK)
								<input type="number" min="0" step="any" bind:value={d.value} />
								<span class="muted small">Leave it at 0 for a share. Update it now and then, when you check the fund.</span>
							</label>
						{/if}
					</div>
					{#if finding}
						<form class="line" onsubmit={(ev) => (ev.preventDefault(), search())}>
							<input bind:value={term} maxlength="40" aria-label="Search IG" />
							<button disabled={busy}>Search</button>
							<button type="button" class="ghost" onclick={() => (finding = null)}>Cancel</button>
						</form>
						{#each found as m (m.epic)}
							<button type="button" class="ghost" onclick={() => {
									d[finding!] = m.epic;
									d[finding === 'epic' ? 'market_name' : 'fx_name'] = m.name;
									if (finding === 'epic') d.type ||= IG_TYPE[m.type];
									(finding = null), (found = []);
								}}>
								{m.name} <span class="muted small">{m.type} · {m.epic}</span>
							</button>
						{/each}
					{/if}
					{@render tagFields(d, 'For the analysis tab. Auto is worked out from Yahoo Finance and its currency.', autoTags(d))}
					<label>
						Yahoo Finance symbol
						<input bind:value={d.yahoo} maxlength="24" placeholder="found by name when saved" />
						<span class="muted small">
							{#if d.found?.name}
								{d.found.name}{d.found.sector ? ` · ${d.found.sector}` : ''} · {d.found.dividend_pct}% dividend a year · checked {d.found.month}.
							{/if}
							Wrong company? Type its symbol from finance.yahoo.com, like COR or VOLV-B.ST.
						</span>
					</label>
					<details>
						<summary class="muted small">More: scale and price alert</summary>
						<div class="grid">
							<label>
								Scale
								<input type="number" min="0" step="any" bind:value={d.scale} />
								<span class="muted small">Normally 1. Set 0.01 if the value is 100 times too big (IG quotes some prices in cents or öre).</span>
							</label>
							<label>
								Alert when it moves (%)
								<input type="number" min="0" step="any" bind:value={d.alert_pct} />
								<span class="muted small">A push to the trading page's ntfy topic. 0: no alert.</span>
							</label>
							<label>Within (days) <input type="number" min="1" max="365" bind:value={d.alert_days} /></label>
						</div>
					</details>
					{#if tried && needed.length}
						<div class="error small">
							Still needed before it can be saved:
							<ul>{#each needed as n}<li>{n}</li>{/each}</ul>
						</div>
					{/if}
					<div class="row">
						<button type="button" onclick={saveHolding}>Save holding</button>
						<button type="button" class="ghost" onclick={() => ((draft = null), (finding = null))}>Cancel</button>
						{#if hold !== null}
							<button type="button" class="ghost saved" onclick={() => removeHolding(hold!)}>Remove</button>
						{/if}
					</div>
				</div>
			{:else}
				<div class="card stack">
					<div class="row">
						<h2>Shares, indices and coins</h2>
						<label class="small">
							Sort by
							<select bind:value={sortBy}>{#each Object.entries(SORTS) as [k, label]}<option value={k}>{label}</option>{/each}</select>
						</label>
					</div>
					{#each byAccount(e.holdings) as [account, list] (account)}
						<p class="muted small">{account || 'No account'}</p>
						{#each sortHoldings(list, sortBy, values, costs) as { h, i } (i)}
							<ItemRow name={h.name} onedit={() => editHolding(i)} onremove={() => removeHolding(i)}>
								{#snippet details()}
									<form class="line" onsubmit={(ev) => (ev.preventDefault(), buyMore(i))}>
										<input type="number" min="0" step="any" bind:value={more} placeholder="Bought, like 1" aria-label="Shares bought" />
										<button disabled={!(more! > 0)}>Add</button>
									</form>
									<span class="muted small">Adds to the {h.quantity} you have{h.gav > 0 ? "; the GAV takes today's price into account" : ''}.</span>
								{/snippet}
								<span class="grow">
									{h.name || 'Unnamed'} <span class="muted small">· {h.quantity} st</span>
									{#if h.found?.dividend_pct}
										<br /><span class="muted small">
											{h.found.dividend_pct}% dividend{values[i] !== null ? ` · about ${sek((values[i]! * h.found.dividend_pct) / 100)} a year` : ''}
										</span>
									{:else if h.found?.name}
										<br /><span class="muted small">No dividend in the last year</span>
									{/if}
								</span>
								<span class="small num">
									{#if values[i] !== null}
										{sek(values[i]!)}
										{#if costs[i] !== null}<br /><span class={values[i]! >= costs[i]! ? 'ok' : 'no'}>
												{values[i]! >= costs[i]! ? '+' : '−'}{sek(Math.abs(values[i]! - costs[i]!))}</span
											>{/if}
									{:else}<span class="muted">{priceKey(h) ? 'no price yet' : 'no market'}</span>{/if}
								</span>
							</ItemRow>
						{/each}
					{:else}
						<p class="muted">No holdings yet. Add each share, fund or coin you own to follow its value.</p>
					{/each}
					<p class="muted small">Tap a holding to add shares you bought, like a monthly saving.</p>
					<button type="button" class="ghost" onclick={() => editHolding(null)}>Add a holding</button>
				</div>
			{/if}
		{:else if tab === 'Analysis'}
			<Analysis {e} prices={eco.ph.prices} />
		{:else if tab === 'Subscriptions'}
			<div class="card stack">
				<p class="muted small">Subscriptions cost</p>
				<p class="big">{sek(subscriptionsPerMonth(e.subscriptions))} <span class="muted small">a month</span></p>
				<p class="muted">{sek(subscriptionsPerMonth(e.subscriptions) * 12)} a year</p>
			</div>
			<div class="card stack">
				{#each e.subscriptions as s, i (i)}
					{#if sub?.i === i}{@render subForm()}{:else}
						<ItemRow name={s.name} onedit={() => (sub = { i, d: { ...$state.snapshot(s) }, tried: false })} onremove={() => (e!.subscriptions.splice(i, 1), (sub = null))}>
							<EntryIcon icon={s.icon} fallback="🔁" />
							<span class="grow">{s.name || 'Unnamed'}</span>
							<span class="num">
								{sek(s.price)} <span class="muted small">a {s.period}</span>
								{#if s.period === 'year'}<br /><span class="muted small">{sek(monthly(s))} a month</span>{/if}
							</span>
						</ItemRow>
					{/if}
				{/each}
				{#if sub?.i === null}{@render subForm()}{:else}
					<button type="button" class="ghost" onclick={() => (sub = { i: null, d: { name: '', price: 0, period: 'month' }, tried: false })}>
						Add a subscription
					</button>
				{/if}
			</div>
		{:else}
			<div class="card stack">
				<h2>Thinking of buying</h2>
				<p class="muted small">Add it the day you want it. It gets a green light when every rule passes.</p>
				{#each e.wishlist as w, i (i)}
					{@const verdicts = judge(w, e)}
					{@const failed = verdicts.filter((v) => v.pass === false).length}
					{#if wish?.i === i}{@render wishForm()}{:else}
					<div class="wish">
						<div class="with-icons">
							<button type="button" class="option head" onclick={() => (open = open === i ? null : i)}>
								<span>{w.name || 'Unnamed'} · {sek(w.price)}</span>
								<span class:ok={!failed} class:no={failed}>{failed ? `${failed} not passed` : 'Go'}</span>
							</button>
							<button type="button" class="ghost icon" onclick={() => (wish = { i, d: { ...$state.snapshot(w) }, tried: false })} aria-label="Edit {w.name}" title="Edit">✎</button>
							<button type="button" class="ghost icon" onclick={() => ((open = null), (wish = null), e!.wishlist.splice(i, 1))} aria-label="Remove {w.name}" title="Remove">✕</button>
						</div>
						{#if open === i}
							<ul class="rules">
								{#each verdicts as v}
									<li>
										{#if v.question}
											<label class="inline">
												<input type="checkbox" bind:checked={w.checks[v.question]} />
												{v.label}
											</label>
										{:else}
											<span class="mark" class:ok={v.pass} class:no={v.pass === false}>
												{v.pass === null ? '–' : v.pass ? '✓' : '✕'}
											</span>
											<span>{v.label} <span class="muted small">{v.detail}</span></span>
										{/if}
									</li>
								{/each}
							</ul>
						{/if}
					</div>
					{/if}
				{/each}
				{#if wish?.i === null}{@render wishForm()}{:else}
					<button
						type="button"
						class="ghost"
						onclick={() => (wish = { i: null, d: { name: '', price: 0, added: today(), uses: 0, checks: {} }, tried: false })}
					>
						Add something
					</button>
				{/if}
			</div>
			<div class="card stack">
				<h2>Rules</h2>
				<div class="grid">
					<label>Wait (days) <input type="number" min="0" max="365" bind:value={e.rules.wait_days} /></label>
					<label>Big purchase from (SEK) <input type="number" min="0" bind:value={e.rules.big_price} /></label>
					<label>Wait for big ones (days) <input type="number" min="0" max="365" bind:value={e.rules.big_wait_days} /></label>
					<label>Max % of net worth <input type="number" min="0" max="100" step="any" bind:value={e.rules.max_net_worth_pct} /></label>
					<label>Monthly expenses (SEK) <input type="number" min="0" bind:value={e.rules.monthly_expenses} /></label>
					<label>Buffer (months) <input type="number" min="0" max="60" step="any" bind:value={e.rules.emergency_months} /></label>
					<label>Hourly pay after tax <input type="number" min="0" bind:value={e.rules.hourly_pay} /></label>
					<label>Max hours of work <input type="number" min="0" step="any" bind:value={e.rules.max_work_hours} /></label>
					<label>Max cost per use (SEK) <input type="number" min="0" bind:value={e.rules.max_cost_per_use} /></label>
				</div>
				<p class="muted small">The buffer counts only Cash &amp; savings accounts. A rule set to 0 is skipped.</p>
			</div>
		{/if}
	{:else if eco.error}
		<p class="error">{eco.error}</p>
	{/if}
</section>
