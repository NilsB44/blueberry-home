<script lang="ts">
	import { logoDomain } from '#lib/economy.ts';

	/** An entry's icon: the logo of the website typed as its icon, else the emoji, else fallback. */
	let { icon, fallback }: { icon?: string | null; fallback: string } = $props();

	const domain = $derived(logoDomain(icon));
	let failed = $state<string | null>(null);
</script>

{#if domain && failed !== domain}
	<img class="entry-icon" src="/api/economy/logo/{domain}" alt="" onerror={() => (failed = domain)} />
{:else}
	<span class="entry-icon" aria-hidden="true">{(!domain && icon?.trim()) || fallback}</span>
{/if}

<style>
	.entry-icon {
		flex: none;
		width: 1.5rem;
		height: 1.5rem;
		border-radius: 6px;
		display: inline-grid;
		place-items: center;
		font-size: 1.1rem;
		line-height: 1;
		object-fit: contain;
	}
</style>
