<script lang="ts">
	import { api } from '#lib/api.ts';
	import {
		current,
		GOAL_KINDS,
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
		sek,
		span,
		subscriptionsPerMonth,
		totalOf,
		type Economy,
		type Goal
	} from '#lib/economy.ts';
	import { session } from '#lib/session.svelte.ts';

	const TABS = ['Overview', 'Goals', 'Subscriptions', 'Purchases'] as const;
	let tab = $state<(typeof TABS)[number]>('Overview');
	let e = $state<Economy | null>(null);
	let error = $state('');
	let saved = $state('');
	let open = $state<number | null>(null);

	$effect(() => {
		if (session.user?.is_owner)
			api<Economy>('/economy')
				.then((r) => (e = r))
				.catch((err) => (error = err.message));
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

	// The chart runs a bit past the month a goal is reached, or 30 years when it isn't.
	function chart(goal: Goal, e: Economy) {
		const { points, reached } = project(goal, e.accounts, e.growth);
		const months = reached === null ? 360 : Math.min(600, Math.max(12, Math.ceil(reached * 1.25)));
		const shown = points.slice(0, months + 1);
		const top = Math.max(goal.target, ...shown) * 1.05 || 1;
		const bottom = Math.min(0, ...shown);
		const y = (v: number) => 100 - ((v - bottom) / (top - bottom)) * 100;
		const line = shown.map((v, i) => `${(i / months) * 300},${y(v)}`).join(' ');
		return { now: points[0], reached, months, line, target: y(goal.target), dot: reached && (reached / months) * 300 };
	}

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
				<div class="totals">
					{#each KINDS as k}
						{@const sum = totalOf(e.accounts, k.id)}
						{#if sum}
							<span>{k.label}</span><span class="num">{k.id === 'loan' ? '−' : ''}{sek(sum)}</span>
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
		{:else if tab === 'Goals'}
			<div class="card stack">
				<h2>Assumptions</h2>
				<div class="grid">
					<label>Yearly return (%) <input type="number" min="-50" max="100" step="any" bind:value={e.growth.return_pct} /></label>
					<label>Dividend yield (%) <input type="number" min="0" max="100" step="any" bind:value={e.growth.dividend_pct} /></label>
				</div>
				<p class="muted small">
					The return grows Investments and Pension accounts, with dividends reinvested. Other accounts grow only by
					their monthly saving. Dividends a year are your investments times the yield.
				</p>
			</div>
			{#each e.goals as g, i (i)}
				{@const c = chart(g, e)}
				<div class="card stack">
					<div class="line">
						<input bind:value={g.name} maxlength="60" placeholder="Name, like Avanza 100k" aria-label="Name" />
						<select
							bind:value={g.kind}
							onchange={() => {
								if (g.kind === 'debt') (g.target = 0), (g.start = totalOf(e!.accounts, 'loan'));
							}}
							aria-label="Goal for"
						>
							{#each GOAL_KINDS as k}<option value={k.id}>{k.label}</option>{/each}
						</select>
						<input type="number" min="0" step="any" bind:value={g.target} aria-label="Target" />
						<button type="button" class="ghost" onclick={() => e!.goals.splice(i, 1)} aria-label="Remove">✕</button>
					</div>
					<div class="row small">
						<span>
							{#if g.kind === 'debt'}{sek(c.now)} owed, goal {sek(g.target)}{:else}{sek(c.now)} of {sek(g.target)}{g.kind === 'dividends' ? ' a year' : ''}{/if}
						</span>
						<span class="muted saved">{Math.floor(progress(g, c.now) * 100)}%</span>
					</div>
					<div class="bar"><div style:width="{progress(g, c.now) * 100}%"></div></div>
					<p>
						{#if c.reached === 0}
							<span class="ok">Reached</span>
						{:else if c.reached}
							Expected <strong>{monthName(c.reached)}</strong> <span class="muted">· in {span(c.reached)}</span>
						{:else}
							<span class="no">Not within 50 years</span> <span class="muted small">at this saving and return</span>
						{/if}
					</p>
					<svg viewBox="0 0 300 100" preserveAspectRatio="none" role="img" aria-label="Projection">
						<line class="target" x1="0" x2="300" y1={c.target} y2={c.target} />
						<polyline points={c.line} />
						{#if c.dot}<line class="when" x1={c.dot} x2={c.dot} y1="0" y2="100" />{/if}
					</svg>
					<div class="row muted small"><span>Today</span><span class="saved">{monthName(c.months)}</span></div>
				</div>
			{/each}
			<button type="button" class="ghost" onclick={() => e!.goals.push({ name: '', kind: 'investments', target: 100_000 })}>
				Add a goal
			</button>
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
	.line select {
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
	.ok {
		color: var(--good);
	}
	.no {
		color: var(--danger);
	}
</style>
