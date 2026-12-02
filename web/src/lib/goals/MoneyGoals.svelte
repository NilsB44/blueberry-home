<script lang="ts">
	/** The money goals: a list easiest first, each opening to its projection and history. */
	import {
		easiest,
		GOAL_KINDS,
		historyOf,
		label,
		monthName,
		plan,
		progress,
		short,
		sek,
		span,
		chart,
		unit,
		type Economy,
		type Goal
	} from '#lib/economy.ts';

	let { e }: { e: Economy } = $props();

	// The goal shown in full.
	let goal = $state<number | null>(null);
	const g = $derived(goal === null ? null : e.goals[goal]);
	// The goal being set up or edited; saved into the goals only with Save goal.
	let draft = $state<Goal | null>(null);

	// Save the draft. A new goal, or one now counting something else, measures progress from today.
	function saveGoal() {
		const d = $state.snapshot(draft!) as Goal;
		const old = goal === null ? null : e.goals[goal];
		const same = old && old.kind === d.kind && String(old.accounts ?? []) === String(d.accounts ?? []);
		if (!same || d.start == null) d.start = plan(d, e).now;
		if (goal === null) goal = e.goals.push(d) - 1;
		else e.goals[goal] = d;
		draft = null;
	}
</script>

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
					onclick={() => (e.goals.splice(goal!, 1), (goal = null), (draft = null))}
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
			.filter(({ g }) => !g.completed)
			.sort((a, b) =>
				easiest(
					{ done: progress(a.g, a.p.now), reached: a.p.reached },
					{ done: progress(b.g, b.p.now), reached: b.p.reached }
				)
			) as { g, i, p } (i)}
			<div class="with-icons">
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
				<button
					type="button"
					class="ghost icon"
					onclick={() => ((goal = i), (draft = { ...$state.snapshot(g) }))}
					aria-label="Edit {label(g)}"
					title="Edit">✎</button
				>
			</div>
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
			<label>
				Dividend yield (%) <input type="number" min="0" max="100" step="any" bind:value={e.growth.dividend_pct} />
				{#if e.holdings.some((h) => h.found)}<span class="muted small">Set from your holdings' dividends (Yahoo Finance) when prices load.</span>{/if}
			</label>
		</div>
		<p class="muted small">
			The return grows Investments and Pension accounts, with dividends reinvested. Other accounts grow only by
			their monthly saving, and loans shrink by their monthly payoff. Dividends a year are your investments
			times the yield.
		</p>
	</div>
{/if}
