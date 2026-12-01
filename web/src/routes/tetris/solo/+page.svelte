<script lang="ts">
	import HighScores from '#lib/scores/HighScores.svelte';
	import { api } from '#lib/api.ts';
	import type { Board } from '#lib/scores/scores.ts';
	import Tetris from '#lib/tetris/Tetris.svelte';

	let seed = $state(newSeed());
	let result = $state<{ score: number; lines: number; level: number } | null>(null);
	let previousBest = $state<number | null>(null);

	function newSeed() {
		return Math.floor(Math.random() * 2 ** 31);
	}

	$effect(() => {
		api<Board>('/scores/tetris').then((s) => (previousBest = s.best));
	});

	function over(r: { score: number; lines: number; level: number }) {
		result = r;
	}

	function again() {
		if (result && (previousBest === null || result.score > previousBest)) previousBest = result.score;
		result = null;
		seed = newSeed();
	}
</script>

<div class="page">
	<nav><a href="/tetris" class="muted">← Tetris</a></nav>
	<div class="game">
		{#key seed}
			<Tetris {seed} onover={over} />
		{/key}
		{#if result}
			<div class="overlay">
				<div class="card summary">
					<h2>Game over</h2>
					<p class="big">{result.score.toLocaleString()}</p>
					<p class="muted">{result.lines} lines · level {result.level}</p>
					{#if result.score > 0 && (previousBest === null || result.score > previousBest)}
						<p class="record">🎉 Your new best!</p>
					{/if}
					<HighScores board="tetris" {result} />
					<div class="actions">
						<button onclick={again}>Play again</button>
						<a href="/tetris" class="muted">Back</a>
					</div>
				</div>
			</div>
		{/if}
	</div>
</div>

<style>
	.page {
		height: calc(100dvh - 52px);
		display: flex;
		flex-direction: column;
		padding: 0.5rem 16px 0;
	}
	nav {
		padding-bottom: 0.5rem;
	}
	nav a {
		text-decoration: none;
	}
	.game {
		position: relative;
		flex: 1;
		min-height: 0;
	}
	.overlay {
		position: absolute;
		inset: 0;
		display: grid;
		place-items: center;
		background: color-mix(in srgb, var(--bg) 60%, transparent);
	}
	.summary {
		text-align: center;
		min-width: 240px;
		max-width: min(360px, 100%);
		max-height: 100%;
		overflow-y: auto;
	}
	h2 {
		margin: 0;
	}
	.big {
		font-size: 2.25rem;
		font-weight: 800;
		margin: 0.25rem 0 0;
	}
	.record {
		font-weight: 600;
	}
	.actions {
		display: flex;
		gap: 1rem;
		justify-content: center;
		align-items: center;
		margin-top: 1rem;
	}
</style>
