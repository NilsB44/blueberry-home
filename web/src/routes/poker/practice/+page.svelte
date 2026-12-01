<script lang="ts">
	import { page } from '$app/state';
	import { api } from '#lib/api.ts';
	import { money } from '#lib/poker/cards.ts';
	import PlayingCard from '#lib/poker/PlayingCard.svelte';
	import PokerNav from '#lib/poker/PokerNav.svelte';
	import { deal, heroHand, OPEN, resolve, START, type Deal, type Outcome } from '#lib/poker/practice.ts';
	import { GAMES, type GameType } from '#lib/poker/ranges.ts';
	import HighScores from '#lib/scores/HighScores.svelte';
	import type { Board, Entry } from '#lib/scores/scores.ts';
	import { session } from '#lib/session.svelte.ts';

	/** A round of 10, 20 or 50 hands scored on chart matches, or endless play on a saved bankroll. */
	type Mode = 10 | 20 | 50 | 'endless';
	const MODES: Mode[] = [10, 20, 50, 'endless'];
	const ENDLESS = 'poker-endless';
	const boardOf = (m: Mode) => (m === 'endless' ? ENDLESS : `poker-${m}`);
	const modeLabel = (m: Mode) => (m === 'endless' ? 'Endless' : `${m} hands`);

	let gameType = $state<GameType>('6max');
	let mode = $state<Mode>(10);
	let phase = $state<'menu' | 'play' | 'done'>('menu');
	let hand = $state<Deal | null>(null);
	let outcome = $state<Outcome | null>(null);
	let hands = $state(0);
	let right = $state(0);
	let net = $state(0);
	let bankroll = $state<number | null>(null);

	$effect(() => {
		const g = page.url.searchParams.get('game');
		if (g && g in GAMES) gameType = g as GameType;
	});

	$effect(() => {
		api<Board>(`/scores/${ENDLESS}`).then((b) => (bankroll = b.best ?? START));
	});

	const usd = (cents: number) => money(cents, 'USD');
	const signed = (cents: number) => (cents > 0 ? '+' : cents < 0 ? '−' : '') + usd(Math.abs(cents));
	const endless = $derived(mode === 'endless');

	function saveBankroll(cents: number) {
		bankroll = cents;
		const name = (session.user?.display_name ?? 'Player').slice(0, 30);
		api(`/scores/${ENDLESS}`, { method: 'POST', json: { name, score: cents } }).catch(() => {});
	}

	function start(m: Mode) {
		mode = m;
		hands = right = net = 0;
		if (m === 'endless' && (bankroll ?? START) < OPEN) saveBankroll(START);
		phase = 'play';
		next();
	}

	function next() {
		if (!endless && hands >= (mode as number)) {
			phase = 'done';
			return;
		}
		if (endless && (bankroll ?? START) < OPEN) {
			phase = 'done';
			return;
		}
		outcome = null;
		hand = deal(gameType);
	}

	function act(action: 'fold' | 'raise') {
		if (!hand || outcome) return;
		const o = resolve(hand, action);
		outcome = o;
		hands += 1;
		if ((action === 'raise') === o.shouldRaise) right += 1;
		net += o.net;
		if (endless) saveBankroll((bankroll ?? START) + o.net);
	}

	const seats = $derived(hand ? GAMES[hand.game].seats : []);
	const heroAt = $derived(hand ? seats.indexOf(hand.spot.id) : -1);
	const name = $derived(hand ? heroHand(hand) : '');
	const roundDetail = (e: Entry) => signed(e.tiebreak);
	const endlessFormat = (e: Entry) => usd(e.score);
</script>

<section>
	<PokerNav />
	{#if phase === 'menu'}
		<h1>Pre-flop practice</h1>
		<p class="muted">
			Everyone before you folded: raise to {usd(OPEN)} or fold. Blinds are $0.50/$1. Anyone who calls checks it down to the
			river, so only your pre-flop choice counts. A round scores how often you matched the chart, with ties going to the
			most money won. Endless keeps your bankroll between visits.
		</p>

		<div class="chips">
			{#each Object.entries(GAMES) as [id, g]}
				<button class:on={gameType === id} class="ghost" onclick={() => (gameType = id as GameType)}>{g.label}</button>
			{/each}
		</div>

		<div class="modes">
			{#each MODES as m}
				<button onclick={() => start(m)}>
					{modeLabel(m)}
					{#if m === 'endless' && bankroll !== null}<span class="small">{usd(bankroll)}</span>{/if}
				</button>
			{/each}
		</div>

		<h2>High scores</h2>
		<div class="chips">
			{#each MODES as m}
				<button class:on={mode === m} class="ghost" onclick={() => (mode = m)}>{modeLabel(m)}</button>
			{/each}
		</div>
		{#key mode}
			{#if endless}
				<HighScores board={ENDLESS} format={endlessFormat} />
			{:else}
				<HighScores board={boardOf(mode)} detail={roundDetail} />
			{/if}
		{/key}
	{:else if phase === 'done'}
		<div class="card summary">
			{#if endless}
				<h2>Out of chips</h2>
				<p>{hands} hands this session, {right} matched the chart. Your bankroll starts again at {usd(START)}.</p>
			{:else}
				<h2>Round over</h2>
				<p class="big">{right}/{mode}</p>
				<p>
					matched the chart ·
					<strong class:up={net > 0} class:down={net < 0}>{signed(net)}</strong>
				</p>
				<HighScores board={boardOf(mode)} result={{ score: right, tiebreak: net }} detail={roundDetail} />
			{/if}
			<div class="actions">
				<button class="ghost" onclick={() => (phase = 'menu')}>Menu</button>
				<button onclick={() => start(mode)}>Play again</button>
			</div>
		</div>
	{:else if hand}
		<div class="status">
			<span>{endless ? `Hand ${hands + (outcome ? 0 : 1)}` : `Hand ${hands + (outcome ? 0 : 1)}/${mode}`}</span>
			<span>✓ {right}</span>
			<strong class:up={net > 0} class:down={net < 0}>{endless ? usd(bankroll ?? START) : signed(net)}</strong>
			<button class="link" onclick={() => (phase = 'menu')}>Quit</button>
		</div>

		<div class="table">
			{#each seats as pos, i}
				{@const opp = outcome?.opponents.find((o) => o.pos === pos)}
				<div class="seat" class:hero={i === heroAt} class:gone={i < heroAt || (opp && !opp.called)}>
					<span class="pos">{pos}</span>
					{#if i === heroAt}
						<span class="muted small">you</span>
					{:else if i < heroAt}
						<span class="muted small">fold</span>
					{:else if opp}
						<span class="small">{opp.called ? 'call' : 'fold'}</span>
					{:else}
						<span class="muted small">{pos === 'BB' ? '$1' : pos === 'SB' || (hand.game === 'hu' && pos === 'BTN') ? '$0.50' : '…'}</span>
					{/if}
				</div>
			{/each}
		</div>

		<div class="card spot">
			<div class="hole">
				{#each hand.hands[hand.spot.id] as c}<PlayingCard card={c} />{/each}
				<p>You're on the <strong>{hand.spot.id}</strong> with <strong>{name}</strong>.</p>
			</div>

			{#if !outcome}
				<div class="actions">
					<button class="ghost" onclick={() => act('fold')}>Fold</button>
					<button onclick={() => act('raise')}>Raise to {usd(OPEN)}</button>
				</div>
			{:else}
				{@const ok = (outcome.action === 'raise') === outcome.shouldRaise}
				<p class="verdict" class:right={ok} class:wrong={!ok}>
					<strong>{ok ? '✓' : '✗'}</strong>
					The chart <strong>{outcome.shouldRaise ? 'raises' : 'folds'}</strong> {name} here.
					<a href={`/poker?game=${hand.game}&pos=${hand.spot.id}`}>Chart</a>
				</p>

				{#if outcome.action === 'fold'}
					<p>You folded{outcome.net ? `, losing your ${usd(-outcome.net)} blind` : ''}.</p>
				{:else if !outcome.board.length}
					<p>Everyone folded. You win the blinds: <strong class="up">{signed(outcome.net)}</strong>.</p>
				{:else}
					<div class="board">
						{#each outcome.board as c}<PlayingCard card={c} small />{/each}
					</div>
					<ul class="showdown">
						{#each outcome.opponents.filter((o) => o.called) as o}
							<li class:won={o.won}>
								<span class="who">{o.pos}</span>
								<span class="cards">{#each o.cards as c}<PlayingCard card={c} small />{/each}</span>
								<span class="small">{o.category}</span>
							</li>
						{/each}
					</ul>
					<p>
						{outcome.split ? 'You split' : outcome.heroWon ? 'You win' : 'You lose'} with {outcome.heroCategory?.toLowerCase()}:
						<strong class:up={outcome.net > 0} class:down={outcome.net < 0}>{signed(outcome.net)}</strong>
					</p>
				{/if}
				<button class="next" onclick={next}>
					{!endless && hands >= (mode as number) ? 'See your score' : 'Next hand'}
				</button>
			{/if}
		</div>
	{/if}
</section>

<style>
	section {
		padding: 1rem 16px 2rem;
		max-width: 640px;
		margin: 0 auto;
	}
	h2 {
		font-size: 1.1rem;
		margin: 1.5rem 0 0.5rem;
	}
	.chips {
		display: flex;
		gap: 0.3rem;
		flex-wrap: wrap;
		margin-bottom: 0.75rem;
	}
	.chips button {
		padding: 0.3rem 0.65rem;
	}
	.chips .on {
		background: var(--accent);
		color: var(--accent-text);
		border-color: var(--accent);
	}
	.modes {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 0.5rem;
	}
	.modes button {
		display: grid;
		padding: 0.8rem;
		font-size: 1.05rem;
	}
	.status {
		display: flex;
		gap: 1rem;
		align-items: baseline;
		margin-bottom: 0.5rem;
		font-variant-numeric: tabular-nums;
	}
	.status .link {
		margin-left: auto;
	}
	.table {
		display: flex;
		gap: 0.25rem;
		flex-wrap: wrap;
		margin-bottom: 0.5rem;
	}
	.seat {
		display: grid;
		justify-items: center;
		flex: 1;
		min-width: 2.8rem;
		padding: 0.2rem 0.25rem;
		border: 1px solid var(--border);
		border-radius: 8px;
		background: var(--surface);
	}
	.seat.hero {
		border: 2px solid var(--accent);
	}
	.seat.gone {
		opacity: 0.5;
	}
	.pos {
		font-weight: 700;
		font-size: 0.85rem;
	}
	.spot {
		display: grid;
		gap: 0.5rem;
	}
	.spot p {
		margin: 0;
	}
	.hole,
	.board,
	.cards {
		display: flex;
		gap: 0.3rem;
		align-items: center;
	}
	.hole p {
		margin-left: 0.4rem;
	}
	.actions {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 0.5rem;
	}
	.actions button,
	.next {
		padding: 0.9rem;
	}
	.verdict {
		padding: 0.4rem 0.6rem;
		border-radius: 8px;
		border: 1px solid;
	}
	.verdict.right {
		background: var(--good-bg);
		border-color: var(--good);
	}
	.verdict.wrong {
		background: var(--bad-bg);
		border-color: var(--danger);
	}
	.showdown {
		list-style: none;
		padding: 0;
		margin: 0;
		display: grid;
		gap: 0.15rem;
	}
	.showdown li {
		display: flex;
		align-items: center;
		gap: 0.6rem;
		padding: 0.15rem 0.4rem;
		border-radius: 6px;
	}
	.showdown li.won {
		background: var(--good-bg);
	}
	.who {
		font-weight: 700;
		width: 2.8rem;
	}
	.summary {
		display: grid;
		gap: 0.5rem;
		text-align: center;
	}
	.summary h2,
	.summary p {
		margin: 0;
	}
	.big {
		font-size: 2.5rem;
		font-weight: 800;
	}
	.summary .actions {
		margin-top: 0.5rem;
	}
	.small {
		font-size: 0.85rem;
	}
	.up {
		color: var(--good);
	}
	.down {
		color: var(--danger);
	}
	.link {
		background: none;
		border: 0;
		padding: 0;
		color: inherit;
		text-decoration: underline;
		font-weight: 400;
	}
</style>
