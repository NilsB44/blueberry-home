<script lang="ts">
	import { api } from '#lib/api.ts';
	import { session } from '#lib/session.svelte.ts';
	import { qualifies, TOP, type Board, type Entry } from './scores.ts';

	/**
	 * A top-ten board. Pass `result` after a game: if it makes the top ten, the player can type
	 * the name it goes under (their hub name to start with).
	 */
	let {
		board,
		result = null,
		format = (e: Entry) => e.score.toLocaleString(),
		detail
	}: {
		board: string;
		result?: { score: number; tiebreak?: number } | null;
		format?: (e: Entry) => string;
		detail?: (e: Entry) => string;
	} = $props();

	let data = $state<Board | null>(null);
	let name = $state((session.user?.display_name ?? '').slice(0, 30));
	let saved = $state(false);
	let error = $state('');

	$effect(() => {
		saved = false;
		api<Board>(`/scores/${board}`).then((b) => (data = b));
	});

	const offer = $derived(!!result && !!data && !saved && qualifies(data.top, result.score, result.tiebreak));

	async function save(e: SubmitEvent) {
		e.preventDefault();
		if (!result || !name.trim()) return;
		try {
			data = await api<Board>(`/scores/${board}`, {
				method: 'POST',
				json: { name: name.trim(), score: result.score, tiebreak: result.tiebreak ?? 0 }
			});
			saved = true;
		} catch (err) {
			error = (err as Error).message;
		}
	}
</script>

{#if offer}
	<form class="enter" onsubmit={save}>
		<label for="hs-name">🏆 You made the top {TOP}! Your name:</label>
		<div>
			<input id="hs-name" bind:value={name} maxlength="30" autocomplete="nickname" />
			<button disabled={!name.trim()}>Save</button>
		</div>
		{#if error}<p class="error">{error}</p>{/if}
	</form>
{/if}

{#if data?.top.length}
	<ol class="scores">
		{#each data.top as s, i (i)}
			<li class:mine={s.mine}>
				<span>{s.name}</span>
				<strong>{format(s)}</strong>
				{#if detail}<span class="muted">{detail(s)}</span>{/if}
			</li>
		{/each}
	</ol>
{:else if data}
	<p class="muted">No scores yet. Be the first.</p>
{/if}

<style>
	.enter {
		display: grid;
		gap: 0.4rem;
		margin-bottom: 0.75rem;
	}
	.enter label {
		font-weight: 600;
	}
	.enter div {
		display: flex;
		gap: 0.5rem;
	}
	.enter input {
		flex: 1;
		min-width: 0;
	}
	.scores {
		list-style: none;
		padding: 0;
		margin: 0;
		display: grid;
		gap: 0.15rem;
		counter-reset: rank;
	}
	.scores li {
		display: grid;
		grid-template-columns: 1.5rem 1fr auto auto;
		gap: 0.75rem;
		padding: 0.3rem 0.6rem;
		border-radius: 8px;
		counter-increment: rank;
		font-variant-numeric: tabular-nums;
		text-align: left;
	}
	.scores li::before {
		content: counter(rank);
		color: var(--muted);
	}
	.scores li.mine {
		background: var(--surface);
		border: 1px solid var(--border);
	}
	.scores span:first-of-type {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
</style>
