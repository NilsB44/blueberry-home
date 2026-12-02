<script lang="ts">
	import { page } from '$app/state';
	import '#lib/economy.css';
	import { useEconomy } from '#lib/economyStore.svelte.ts';
	import Completed from '#lib/goals/Completed.svelte';
	import LifeGoals from '#lib/goals/LifeGoals.svelte';
	import MoneyGoals from '#lib/goals/MoneyGoals.svelte';
	import WhatIf from '#lib/goals/WhatIf.svelte';
	import { session } from '#lib/session.svelte.ts';

	const TABS = ['Life', 'Money', 'What if', 'Completed'] as const;
	// ?tab=money opens on the money goals, as the economy page links here.
	let tab = $state<(typeof TABS)[number]>(page.url.searchParams.get('tab') === 'money' ? 'Money' : 'Life');
	const eco = useEconomy();
</script>

<section class="econ">
	<div class="row">
		<h1>Goals</h1>
		<span class="muted small saved">{eco.saved}</span>
	</div>
	{#if !session.user?.is_owner}
		<p class="muted">Only the hub's owner can see this page.</p>
	{:else if eco.e}
		<nav>
			{#each TABS as t}
				<button type="button" class="tab" class:on={tab === t} onclick={() => (tab = t)}>{t}</button>
			{/each}
		</nav>
		{#if eco.error}<p class="error">{eco.error}</p>{/if}
		{#if tab === 'Life'}
			<LifeGoals e={eco.e} />
		{:else if tab === 'Money'}
			<MoneyGoals e={eco.e} />
		{:else if tab === 'Completed'}
			<Completed e={eco.e} />
		{:else}
			<WhatIf e={eco.e} />
		{/if}
	{:else if eco.error}
		<p class="error">{eco.error}</p>
	{/if}
</section>
