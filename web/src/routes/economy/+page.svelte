<script lang="ts">
	import { api } from '#lib/api.ts';
	import {
		AVANZA_BY_AGE,
		current,
		GOAL_KINDS,
		historyOf,
		label,
		pick,
		short,
		easiest,
		isoDate,
		judge,
		KINDS,
		monthly,
		monthName,
		netWorth,
		progress,
		project,
		projected,
		rebase,
		record,
		sek,
		span,
		subscriptionsPerMonth,
		syncAccounts,
		totalOf,
		valueHistory,
		valueOf,
		type Economy,
		type Goal,
		type Prices
	} from '#lib/economy.ts';
	import { session } from '#lib/session.svelte.ts';

	const TABS = ['Overview', 'Holdings', 'Goals', 'What if', 'Subscriptions', 'Purchases'] as const;
	let tab = $state<(typeof TABS)[number]>('Overview');
	let e = $state<Economy | null>(null);
	let error = $state('');
	let saved = $state('');
	let open = $state<number | null>(null);
	// The goal shown in full, and the What if tab's numbers, which are never saved.
	let goal = $state<number | null>(null);
	// The goal being set up or edited; saved into the goals only with Save goal.
	let draft = $state<Goal | null>(null);

	// Save the draft. A new goal, or one now counting something else, measures progress from today.
	function saveGoal() {
		const d = $state.snapshot(draft!) as Goal;
		const old = goal === null ? null : e!.goals[goal];
		const same = old && old.kind === d.kind && String(old.accounts ?? []) === String(d.accounts ?? []);
		if (!same || d.start == null) d.start = plan(d, e!).now;
		if (goal === null) goal = e!.goals.push(d) - 1;
		else e!.goals[goal] = d;
		draft = null;
	}
	let w = $state({ extra: 0, return_pct: 7, dividend_pct: 3 });
	// The holdings' daily prices from IG, and the market search for a holding's field.
	type PriceHistory = { prices: Prices; ig_configured: boolean; error: string };
	type Market = { epic: string; name: string; type: string };
	let ph = $state<PriceHistory>({ prices: {}, ig_configured: true, error: '' });
	let busy = $state(false);
	let finding = $state<{ i: number; field: 'epic' | 'fx_epic' } | null>(null);
	let term = $state('');
	let found = $state<Market[]>([]);

	$effect(() => {
		if (session.user?.is_owner)
			api<Economy>('/economy')
				.then((r) => {
					// Saved as loaded, so this month's history note below is saved too.
					last = JSON.stringify(r);
					record(r);
					// Goals from before accounts could be chosen: "investments only" becomes those accounts.
					for (const g of r.goals) {
						if (g.kind === 'investments')
							(g.accounts = pick(g, r.accounts).map((a) => a.name)), (g.kind = 'net_worth');
						// Goals saved before progress was measured from where they started: from today.
						g.start ??= project(g, r.accounts, r.growth).points[0];
					}
					w = { extra: 0, ...r.growth };
					e = r;
					return loadPrices(api<PriceHistory>('/economy/prices'));
				})
				.catch((err) => (error = err.message));
	});

	// Accounts that holdings name take their value, which the save below then keeps.
	async function loadPrices(request: Promise<PriceHistory>) {
		ph = await request;
		if (e && syncAccounts(e, ph.prices)) record(e);
	}

	async function run(f: () => Promise<unknown>) {
		busy = true;
		try {
			await f();
			error = '';
		} catch (err) {
			error = (err as Error).message;
		} finally {
			busy = false;
		}
	}

	// Saved first, so the check prices the holdings as they are on screen.
	const checkPrices = () =>
		run(async () => {
			await api('/economy', { method: 'PUT', json: e });
			await loadPrices(api<PriceHistory>('/economy/prices/check', { method: 'POST' }));
		});

	const search = () =>
		run(async () => {
			found = await api<Market[]>(`/trading/markets?q=${encodeURIComponent(term)}`);
			if (!found.length) error = 'IG found nothing by that name.';
		});

	// Save a moment after the last change, so typing doesn't send a request per key.
	let last = '';
	$effect(() => {
		if (!e) return;
		const json = JSON.stringify(e);
		if (!last) {
			last = json;
			return;
		}
		if (json === last) return;
		const t = setTimeout(async () => {
			try {
				await api('/economy', { method: 'PUT', body: json, headers: { 'content-type': 'application/json' } });
				last = json;
				error = '';
				saved = 'Saved';
			} catch (err) {
				error = (err as Error).message;
				saved = '';
			}
		}, 600);
		return () => clearTimeout(t);
	});

	const today = () => new Date().toISOString().slice(0, 10);

	// A line through points spread over 300 wide, 100 high, with the target's height.
	function chart(points: number[], target: number, months: number) {
		const top = Math.max(target, ...points) * 1.05 || 1;
		const bottom = Math.min(0, ...points);
		const y = (v: number) => 100 - ((v - bottom) / (top - bottom)) * 100;
		return { line: points.map((v, i) => `${(i / months) * 300},${y(v)}`).join(' '), target: y(target), top, bottom };
	}

	// The accounts, plus an extra monthly amount invested, in an account of its own.
	const EXTRA = '(extra)';
	const withExtra = (e: Economy, extra: number) =>
		extra ? [...e.accounts, { name: EXTRA, kind: 'investment' as const, balance: 0, monthly: extra }] : e.accounts;

	// A goal's projection, run a bit past the month it is reached, or 30 years when it isn't.
	// The extra counts towards a goal that names its accounts too.
	function plan(goal: Goal, e: Economy, growth = e.growth, extra = 0) {
		const counted = extra && goal.accounts?.length ? { ...goal, accounts: [...goal.accounts, EXTRA] } : goal;
		const { points, reached } = project(counted, withExtra(e, extra), growth);
		const months = reached === null ? 360 : Math.min(600, Math.max(12, Math.ceil(reached * 1.25)));
		const c = chart(points.slice(0, months + 1), goal.target, months);
		return { ...c, now: points[0], reached, months, dot: reached && (reached / months) * 300 };
	}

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
	const assets = (e: Economy) => e.accounts.reduce((s, a) => s + (a.kind === 'loan' ? 0 : Math.max(0, current(a))), 0);

	const unit = (g: Goal) => (g.kind === 'dividends' ? ' a year' : '');

	// A number typed into a field, or null while it is empty or half-typed.
	const typed = (ev: Event) => {
		const n = (ev.currentTarget as HTMLInputElement).valueAsNumber;
		return Number.isNaN(n) ? null : n;
	};
</script>

<section>
	<div class="row">
		<h1>Economy</h1>
		<span class="muted small saved">{saved}</span>
	</div>
	{#if !session.user?.is_owner}
		<p class="muted">Only the hub's owner can see this page.</p>
	{:else if e}
		<nav>
			{#each TABS as t}
				<button type="button" class="tab" class:on={tab === t} onclick={() => (tab = t)}>{t}</button>
			{/each}
		</nav>
		{#if error}<p class="error">{error}</p>{/if}

		{#if tab === 'Overview'}
			<div class="card stack">
				<p class="muted small">Net worth</p>
				<p class="big">{sek(netWorth(e.accounts))}</p>
				{#if assets(e) > 0}
					<div class="split" role="img" aria-label="What you own, by kind">
						{#each KINDS as k}
							{@const sum = totalOf(e.accounts, k.id)}
							{#if k.id !== 'loan' && sum > 0}<span style:flex-grow={sum} style:background={COLORS[k.id]}></span>{/if}
						{/each}
					</div>
				{/if}
				<div class="totals">
					{#each KINDS as k}
						{@const sum = totalOf(e.accounts, k.id)}
						{#if sum}
							<span><i class="dot" style:background={COLORS[k.id]}></i>{k.label}</span>
							<span class="num">
								{k.id === 'loan' ? '−' : ''}{sek(sum)}
								{#if k.id !== 'loan' && assets(e) > 0}<span class="muted small pct">{Math.round((sum / assets(e)) * 100)}%</span>{/if}
							</span>
						{/if}
					{/each}
				</div>
			</div>
			<div class="card stack">
				<h2>Accounts and loans</h2>
				<p class="muted small">
					Today's balance for each. Enter a loan, like the mortgage, as what you owe. A monthly saving is added
					to the balance every 25th, and a monthly payoff taken off a loan, until you type a new one.
				</p>
				{#each e.accounts as a, i (i)}
					<div class="line">
						<input bind:value={a.name} maxlength="60" placeholder="Name" aria-label="Name" />
						<select bind:value={a.kind} aria-label="Kind">
							{#each KINDS as k}<option value={k.id}>{k.label}</option>{/each}
						</select>
						<input
							type="number"
							step="any"
							value={current(a)}
							oninput={(ev) => {
								const n = typed(ev);
								if (n !== null) (a.balance = n), (a.since = isoDate());
							}}
							aria-label="Balance"
						/>
						<button type="button" class="ghost" onclick={() => e!.accounts.splice(i, 1)} aria-label="Remove">✕</button>
					</div>
					<label class="inline small muted">
						{a.kind === 'loan' ? 'Paid off' : 'Saved'} on the 25th each month
						<input
							class="short"
							type="number"
							min="0"
							step="any"
							value={a.monthly ?? 0}
							oninput={(ev) => {
								const n = typed(ev);
								if (n !== null && n >= 0) rebase(a), (a.monthly = n);
							}}
							aria-label="Monthly savings"
						/>
					</label>
					{#if projected(a)}
						<p class="muted small">
							Includes {sek(Math.abs(projected(a)))} {a.kind === 'loan' ? 'paid off' : 'of monthly savings added'} since you entered
							{sek(a.balance)} on {a.since}.
							Type the real balance to correct it.
						</p>
						{/if}
				{/each}
				<button type="button" class="ghost" onclick={() => e!.accounts.push({ name: 'Account', kind: 'cash', balance: 0 })}>
					Add an account or loan
				</button>
			</div>
		{:else if tab === 'Holdings'}
			{@const values = e.holdings.map((h) => valueOf(h, ph.prices))}
			{@const value = values.reduce((s: number, v) => s + (v ?? 0), 0)}
			{@const cost = e.holdings.reduce((s, h) => s + h.cost, 0)}
			{@const hist = valueHistory(e.holdings, ph.prices)}
			{@const hc = chart(hist.map((x) => x.value), cost, Math.max(1, hist.length - 1))}
			<div class="card stack">
				<p class="muted small">Holdings</p>
				<p class="big">{sek(value)}</p>
				{#if cost > 0}
					<p class={value >= cost ? 'ok' : 'no'}>
						{value >= cost ? '+' : '−'}{sek(Math.abs(value - cost))}
						<span class="muted small">({Math.round(((value - cost) / cost) * 1000) / 10}%) on {sek(cost)} paid</span>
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
					Priced from IG every evening at 22, after Stockholm and New York close; the dashed line is what you paid.
					{#if !ph.ig_configured}Set up IG first (see the trading page's guide).{/if}
				</p>
				{#if ph.error}<p class="error">{ph.error}</p>{/if}
				<button type="button" class="ghost" disabled={busy || !e.holdings.length} onclick={checkPrices}>Check prices now</button>
			</div>
			<div class="card stack">
				<h2>Shares, indices and coins</h2>
				<p class="muted small">
					Find picks IG's market. For one quoted in dollars or euros, also pick IG's USD/SEK or EUR/SEK as its currency.
					If the value is off by 100, set the scale to 0.01 (IG quotes some prices in cents or öre).
				</p>
				{#each e.holdings as h, i (i)}
					<div class="line">
						<input bind:value={h.name} maxlength="60" placeholder="Name" aria-label="Name" />
						<input type="number" step="any" bind:value={h.quantity} aria-label="Quantity" placeholder="Quantity" />
						<input type="number" min="0" step="any" bind:value={h.cost} aria-label="Paid in SEK" placeholder="Paid, SEK" />
						<button type="button" class="ghost" onclick={() => e!.holdings.splice(i, 1)} aria-label="Remove">✕</button>
					</div>
					<div class="line small">
						{#each [['epic', 'Market'], ['fx_epic', 'Currency']] as const as [field, name]}
							<span class="muted">{name}: {h[field] || (field === 'epic' ? 'none' : 'SEK')}</span>
							<button
								type="button"
								class="ghost"
								onclick={() => ((finding = { i, field }), (term = field === 'epic' ? h.name : 'USD/SEK'), (found = []))}
							>
								Find
							</button>
						{/each}
					</div>
					<div class="line small">
						<label class="inline muted">Scale <input class="short" type="number" min="0" step="any" bind:value={h.scale} /></label>
						<label class="inline muted">
							Balance of
							<select bind:value={h.account}>
								<option value="">no account</option>
								{#each e.accounts.filter((a) => a.kind !== 'loan') as a}<option value={a.name}>{a.name}</option>{/each}
							</select>
						</label>
					</div>
					<div class="line small">
						<label class="inline muted">
							Alert at ±<input class="short" type="number" min="0" step="any" bind:value={h.alert_pct} aria-label="Alert at %" />%
							in <input class="short" type="number" min="1" max="365" bind:value={h.alert_days} aria-label="Days" /> days
						</label>
					</div>
					{#if finding?.i === i}
						<form class="line" onsubmit={(ev) => (ev.preventDefault(), search())}>
							<input bind:value={term} maxlength="40" aria-label="Search IG" />
							<button disabled={busy}>Search</button>
							<button type="button" class="ghost" onclick={() => (finding = null)}>Cancel</button>
						</form>
						{#each found as m (m.epic)}
							<button
								type="button"
								class="ghost"
								onclick={() => ((h[finding!.field] = m.epic), (finding = null), (found = []))}
							>
								{m.name} <span class="muted small">{m.type} · {m.epic}</span>
							</button>
						{/each}
					{/if}
					{#if values[i] !== null}
						<p class="muted small">
							Worth {sek(values[i]!)}{#if h.cost > 0}, {values[i]! >= h.cost ? 'up' : 'down'} {sek(Math.abs(values[i]! - h.cost))}{/if}.
						</p>
					{/if}
				{/each}
				<button
					type="button"
					class="ghost"
					onclick={() =>
						e!.holdings.push({ name: '', epic: '', quantity: 0, cost: 0, fx_epic: '', scale: 1, account: '', alert_pct: 0, alert_days: 7 })}
				>
					Add a holding
				</button>
				<p class="muted small">
					With an account picked, its balance becomes the value of its holdings each time prices come in, so net worth and
					goals follow the market. An alert goes to the trading page's ntfy topic when the price moves that much within
					those days (0: no alert).
				</p>
			</div>
		{:else if tab === 'Goals'}
			{@const g = goal === null ? null : e.goals[goal]}
			{#if draft}
				{@const d = draft}
				<div class="card stack">
					<h2>{goal === null ? 'New goal' : 'Edit goal'}</h2>
					<label>Name <input bind:value={d.name} maxlength="60" placeholder="Like Avanza 100k" /></label>
					<div class="grid">
						<label>
							Goal for
							<select
								bind:value={d.kind}
								onchange={() => {
									if (d.kind === 'debt') (d.accounts = []), (d.target = 0);
								}}
							>
								{#each GOAL_KINDS as k}<option value={k.id}>{k.label}</option>{/each}
							</select>
						</label>
						<label>
							{d.kind === 'debt' ? 'Owed at most (SEK)' : d.kind === 'dividends' ? 'SEK a year' : 'Target (SEK)'}
							<input type="number" min="0" step="any" bind:value={d.target} />
						</label>
					</div>
					<p class="muted small">
						Counts {d.accounts?.length ? 'the accounts ticked' : d.kind === 'debt' ? 'all loans' : 'all accounts'}.
						Tick some to count only those.{d.kind === 'debt' ? ' 0 means paid off.' : ''}
					</p>
					<div class="picks">
						{#each [...new Set(e.accounts.filter((a) => d.kind !== 'debt' || a.kind === 'loan').map((a) => a.name))] as n}
							<label class="inline">
								<input
									type="checkbox"
									checked={d.accounts?.includes(n) ?? false}
									onchange={(ev) => {
										const on = (ev.currentTarget as HTMLInputElement).checked;
										d.accounts = on ? [...(d.accounts ?? []), n] : (d.accounts ?? []).filter((x) => x !== n);
									}}
								/>
								{n}
							</label>
						{/each}
					</div>
					<div class="row">
						<button type="button" onclick={saveGoal} disabled={!(d.target >= 0)}>Save goal</button>
						<button type="button" class="ghost" onclick={() => (draft = null)}>Cancel</button>
						{#if goal !== null}
							<button
								type="button"
								class="ghost saved"
								onclick={() => (e!.goals.splice(goal!, 1), (goal = null), (draft = null))}
							>Remove</button>
						{/if}
					</div>
				</div>
			{:else if g}

				{@const p = plan(g, e)}
				{@const h = historyOf(g, e)}
				{@const hc = chart(h.map((x) => x.value), g.target, Math.max(1, h.length - 1))}
				<div class="row">
					<button type="button" class="ghost" onclick={() => (goal = null)}>← All goals</button>
					<button type="button" class="ghost saved" onclick={() => (draft = { ...$state.snapshot(g) })}>Edit goal</button>
				</div>
				<div class="card stack">
					<h2>{label(g)}</h2>
					<p class="big">
						{sek(p.now)}
						<span class="muted small">{g.kind === 'debt' ? `owed, goal ${sek(g.target)}` : `of ${sek(g.target)}${unit(g)}`}</span>
					</p>
					<div class="bar"><div style:width="{progress(g, p.now) * 100}%"></div></div>
					<p>
						{#if p.reached === 0}
							<span class="ok">Reached</span>
						{:else if p.reached}
							Expected <strong>{monthName(p.reached)}</strong> <span class="muted">· in {span(p.reached)}</span>
						{:else}
							<span class="no">Not within 50 years</span> <span class="muted small">at this saving and return</span>
						{/if}
					</p>
					<div class="plot">
						<svg viewBox="0 0 300 100" preserveAspectRatio="none" role="img" aria-label="Projection">
							<line class="gridline" x1="0" x2="300" y1="0" y2="0" />
							<line class="gridline" x1="0" x2="300" y1="50" y2="50" />
							<line class="gridline" x1="0" x2="300" y1="100" y2="100" />
							<line class="target" x1="0" x2="300" y1={p.target} y2={p.target} />
							<polyline points={p.line} />
							{#if p.dot}<line class="when" x1={p.dot} x2={p.dot} y1="0" y2="100" />{/if}
						</svg>
						{#each [0, 50, 100] as at}
							<span class="axis" style:top="{at}%">{short(p.top - ((p.top - p.bottom) * at) / 100)}</span>
						{/each}
						<span class="tag goal-tag" style:top="{p.target}%">Goal {short(g.target)}</span>
						{#if p.dot}
							<span class="tag when-tag" style:left="{Math.min(80, Math.max(20, p.dot / 3))}%">
								{monthName(p.reached!, undefined, 'short')}
							</span>
						{/if}
					</div>
					<div class="ticks muted small">
						{#each [0, 1, 2, 3] as k}
							<span>{k ? monthName(Math.round((p.months * k) / 3), undefined, 'short') : 'Today'}</span>
						{/each}
					</div>
					<p class="muted small">
						Projected with {e.growth.return_pct}% a year{g.kind === 'dividends' ? ` and a ${e.growth.dividend_pct}% yield` : ''}
						and today's monthly {g.kind === 'debt' ? 'payoffs' : 'savings'}. Try other numbers under What if.
					</p>
				</div>
				<div class="card stack">
					<h2>History</h2>
					{#if h.length > 1}
						<svg viewBox="0 0 300 100" preserveAspectRatio="none" role="img" aria-label="History">
							<line class="target" x1="0" x2="300" y1={hc.target} y2={hc.target} />
							<polyline points={hc.line} />
						</svg>
						<div class="row muted small"><span>{h[0].month}</span><span class="saved">{h.at(-1)!.month}</span></div>
					{/if}
					<div class="totals">
						{#each h.slice(-12).reverse() as x}
							<span class="muted">{x.month}</span><span class="num">{sek(x.value)}</span>
						{/each}
					</div>
					<p class="muted small">A point is saved each month you open this page, so the line grows over time.</p>
				</div>
			{:else}
				<div class="card stack">
					{#each e.goals
						.map((g, i) => ({ g, i, p: plan(g, e!) }))
						.sort((a, b) =>
							easiest(
								{ done: progress(a.g, a.p.now), reached: a.p.reached },
								{ done: progress(b.g, b.p.now), reached: b.p.reached }
							)
						) as { g, i, p } (i)}
						<button type="button" class="option goal" onclick={() => ((goal = i), (draft = null))}>
							<span class="row">
								<span>{label(g)}</span>
								<span class="muted small saved">
									{Math.floor(progress(g, p.now) * 100)}% ·
									{p.reached === 0 ? 'reached' : p.reached === null ? 'not in 50 years' : monthName(p.reached)}
								</span>
							</span>
							<span class="bar thin"><span style:width="{progress(g, p.now) * 100}%"></span></span>
						</button>
					{:else}
						<p class="muted">No goals yet. Add one, like Avanza at 100 000 kr or debt free.</p>
					{/each}
					<button
						type="button"
						class="ghost"
						onclick={() => {
							draft = { name: '', kind: 'net_worth', target: 100_000, accounts: [] };
							goal = null;
						}}
					>
						Add a goal
					</button>
				</div>
				<div class="card stack">
					<h2>Assumptions</h2>
					<div class="grid">
						<label>Yearly return (%) <input type="number" min="-50" max="100" step="any" bind:value={e.growth.return_pct} /></label>
						<label>Dividend yield (%) <input type="number" min="0" max="100" step="any" bind:value={e.growth.dividend_pct} /></label>
					</div>
					<p class="muted small">
						The return grows Investments and Pension accounts, with dividends reinvested. Other accounts grow only by
						their monthly saving, and loans shrink by their monthly payoff. Dividends a year are your investments
						times the yield.
					</p>
				</div>
			{/if}
		{:else if tab === 'What if'}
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
				<button type="button" class="ghost" onclick={() => (w = { extra: 0, ...e!.growth })}>Reset</button>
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
					<p class="muted">Add goals on the Goals tab to see how these change them.</p>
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
		{:else if tab === 'Subscriptions'}
			<div class="card stack">
				<p class="muted small">Subscriptions cost</p>
				<p class="big">{sek(subscriptionsPerMonth(e.subscriptions))} <span class="muted small">a month</span></p>
				<p class="muted">{sek(subscriptionsPerMonth(e.subscriptions) * 12)} a year</p>
			</div>
			<div class="card stack">
				{#each e.subscriptions as s, i (i)}
					<div class="line">
						<input bind:value={s.name} maxlength="60" placeholder="Name" aria-label="Name" />
						<input type="number" min="0" step="any" bind:value={s.price} aria-label="Price" />
						<select bind:value={s.period} aria-label="Per">
							<option value="month">a month</option>
							<option value="year">a year</option>
						</select>
						<button type="button" class="ghost" onclick={() => e!.subscriptions.splice(i, 1)} aria-label="Remove">✕</button>
					</div>
					{#if s.period === 'year'}<p class="muted small">{sek(monthly(s))} a month</p>{/if}
				{/each}
				<button type="button" class="ghost" onclick={() => e!.subscriptions.push({ name: '', price: 0, period: 'month' })}>
					Add a subscription
				</button>
			</div>
		{:else}
			<div class="card stack">
				<h2>Thinking of buying</h2>
				<p class="muted small">Add it the day you want it. It gets a green light when every rule passes.</p>
				{#each e.wishlist as w, i (i)}
					{@const verdicts = judge(w, e)}
					{@const failed = verdicts.filter((v) => v.pass === false).length}
					<div class="wish">
						<button type="button" class="option head" onclick={() => (open = open === i ? null : i)}>
							<span>{w.name || 'Unnamed'} · {sek(w.price)}</span>
							<span class:ok={!failed} class:no={failed}>{failed ? `${failed} not passed` : 'Go'}</span>
						</button>
						{#if open === i}
							<div class="line">
								<input bind:value={w.name} maxlength="60" placeholder="What" aria-label="What" />
								<input type="number" min="0" step="any" bind:value={w.price} aria-label="Price" />
								<label class="inline small">
									Uses <input class="short" type="number" min="0" bind:value={w.uses} aria-label="Expected uses" />
								</label>
								<button type="button" class="ghost" onclick={() => ((open = null), e!.wishlist.splice(i, 1))}>Remove</button>
							</div>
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
				{/each}
				<button
					type="button"
					class="ghost"
					onclick={() => {
						e!.wishlist.push({ name: '', price: 0, added: today(), uses: 0, checks: {} });
						open = e!.wishlist.length - 1;
					}}
				>
					Add something
				</button>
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
	{:else if error}
		<p class="error">{error}</p>
	{/if}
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
		align-items: center;
		gap: 0.5rem;
	}
	.saved {
		margin-left: auto;
	}
	nav {
		display: flex;
		gap: 0.25rem;
		border-bottom: 1px solid var(--border);
		overflow-x: auto;
	}
	.tab {
		background: none;
		color: var(--muted);
		border: 0;
		border-bottom: 2px solid transparent;
		border-radius: 0;
		padding: 0.6rem 0.8rem;
		white-space: nowrap;
	}
	.tab.on {
		color: var(--text);
		border-color: var(--accent);
		font-weight: 600;
	}
	.stack {
		display: grid;
		gap: 0.6rem;
	}
	.big {
		font-size: 2rem;
		font-weight: 700;
	}
	.totals {
		display: grid;
		grid-template-columns: 1fr auto;
		gap: 0.25rem 1rem;
	}
	.num {
		text-align: right;
		font-variant-numeric: tabular-nums;
	}
	.line {
		display: grid;
		grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) auto;
		gap: 0.4rem;
		align-items: center;
	}
	/* The name gets its own row so the fields stay usable on a phone. */
	.line > :first-child {
		grid-column: 1 / -1;
	}
	.line select,
	.grid select {
		font: inherit;
		color: inherit;
		padding: 0.6rem 0.5rem;
		border: 1px solid var(--border);
		border-radius: 8px;
		background: var(--surface);
		min-width: 0;
		width: 100%;
	}
	input[type='checkbox'] {
		width: auto;
		flex: none;
	}
	.grid {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
		gap: 0.6rem;
	}
	label {
		display: grid;
		gap: 0.25rem;
		font-size: 0.9rem;
	}
	.inline {
		display: flex;
		align-items: center;
		gap: 0.4rem;
	}
	.short {
		width: 5rem;
	}
	.small {
		font-size: 0.85rem;
	}
	.wish {
		display: grid;
		gap: 0.5rem;
	}
	.head {
		display: flex;
		justify-content: space-between;
		gap: 0.5rem;
		width: 100%;
	}
	.rules {
		list-style: none;
		padding: 0;
		margin: 0;
		display: grid;
		gap: 0.4rem;
	}
	.rules li {
		display: flex;
		gap: 0.5rem;
		align-items: baseline;
	}
	.mark {
		width: 1.2rem;
		text-align: center;
		flex: none;
	}
	.bar {
		height: 0.5rem;
		border-radius: 999px;
		background: var(--border);
		overflow: hidden;
	}
	.bar > div {
		height: 100%;
		background: var(--accent);
	}
	svg {
		width: 100%;
		height: 120px;
		display: block;
	}
	svg * {
		fill: none;
		vector-effect: non-scaling-stroke;
	}
	polyline {
		stroke: var(--accent);
		stroke-width: 2;
	}
	.target {
		stroke: var(--muted);
		stroke-dasharray: 4 4;
	}
	.when {
		stroke: var(--good);
	}
	.split {
		display: flex;
		height: 0.9rem;
		border-radius: 999px;
		overflow: hidden;
		gap: 2px;
	}
	.dot {
		display: inline-block;
		width: 0.6rem;
		height: 0.6rem;
		border-radius: 50%;
		margin-right: 0.45rem;
	}
	.pct {
		display: inline-block;
		min-width: 2.6rem;
	}
	.bar.thin {
		display: block;
		height: 0.3rem;
	}
	.bar.thin > span {
		display: block;
		height: 100%;
		background: var(--accent);
	}
	.goal {
		display: grid;
		gap: 0.4rem;
	}
	/* The goal chart: amounts on the left, labels over the plot. */
	.plot {
		position: relative;
		margin: 0.6rem 0 0 3.6rem;
	}
	.axis {
		position: absolute;
		left: -3.6rem;
		width: 3.2rem;
		text-align: right;
		transform: translateY(-50%);
		font-size: 0.72rem;
		color: var(--muted);
	}
	.tag {
		position: absolute;
		font-size: 0.75rem;
		white-space: nowrap;
	}
	.goal-tag {
		right: 0;
		transform: translateY(-120%);
		color: var(--muted);
	}
	.when-tag {
		top: 0;
		transform: translate(-50%, -100%);
		color: var(--good);
	}
	.ticks {
		display: flex;
		justify-content: space-between;
		margin-left: 3.6rem;
		font-size: 0.75rem;
	}
	.gridline {
		stroke: var(--border);
	}
	.picks {
		display: flex;
		flex-wrap: wrap;
		gap: 0.4rem 1rem;
	}
	.ages {
		display: grid;
		grid-template-columns: auto repeat(3, minmax(0, 1fr));
		gap: 0.25rem 0.5rem;
		font-size: 0.85rem;
	}
	input[type='range'] {
		width: 100%;
		accent-color: var(--accent);
	}
	.ok {
		color: var(--good);
	}
	.no {
		color: var(--danger);
	}
</style>
