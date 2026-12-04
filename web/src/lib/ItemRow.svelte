<!--
	One saved entry as a clean row: what it is (an icon, a .grow part, numbers), then a small edit
	icon and, if it can be removed, a remove icon. With details, tapping the row opens them below it.
-->
<script lang="ts">
	import type { Snippet } from 'svelte';

	let {
		name,
		children,
		details,
		onedit,
		onremove
	}: { name: string; children: Snippet; details?: Snippet; onedit?: () => void; onremove?: () => void } = $props();

	let open = $state(false);
</script>

<!-- Its own class names: a page's global ones (like .econ .line) must not restyle it. -->
<div class="item-row">
	<div class="item-row-line">
		{#if details}
			<button type="button" class="item-row-main" aria-expanded={open} onclick={() => (open = !open)}>{@render children()}</button>
		{:else}
			{@render children()}
		{/if}
		{#if onedit || onremove}
			<span class="item-row-actions">
				{#if onedit}<button type="button" class="ghost item-row-icon" onclick={onedit} aria-label="Edit {name}" title="Edit">✎</button>{/if}
				{#if onremove}<button type="button" class="ghost item-row-icon" onclick={onremove} aria-label="Remove {name}" title="Remove">✕</button>{/if}
			</span>
		{/if}
	</div>
	{#if details && open}<div class="item-row-details">{@render details()}</div>{/if}
</div>

<style>
	.item-row {
		padding: 0.5rem 0;
		border-bottom: 1px solid var(--border);
		width: 100%;
	}
	.item-row:last-child {
		border-bottom: 0;
	}
	.item-row-line,
	.item-row-main {
		display: flex;
		align-items: center;
		gap: 0.5rem;
	}
	.item-row-main {
		flex: 1;
		min-width: 0;
		padding: 0;
		background: none;
		color: inherit;
		font: inherit;
		text-align: left;
	}
	.item-row-line :global(.grow) {
		flex: 1;
		min-width: 0;
		overflow-wrap: anywhere;
	}
	.item-row-actions {
		display: flex;
		flex: none;
		gap: 0.4rem;
	}
	.item-row-icon {
		flex: none;
		width: 2.25rem;
		height: 2.25rem;
		padding: 0;
	}
	.item-row-details {
		display: grid;
		gap: 0.5rem;
		justify-items: start;
		padding-top: 0.5rem;
	}
</style>
