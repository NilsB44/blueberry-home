<script lang="ts">
	// The owner's "Update now" button with the update's progress, on Monitoring and the home page.
	import { api } from '#lib/api.ts';
	import { type Deploys, type Overview, updateStatus, UPDATE_MINUTES } from '#lib/network.ts';
	import { when } from '#lib/security.ts';

	let { deploys = $bindable() }: { deploys: Deploys } = $props();
	let now = $state(Date.now());
	let error = $state('');
	const update = $derived(updateStatus(deploys, now));

	// Every 10 seconds while updating, so the bar moves and the result shows soon. The hub
	// restarts on the way, so a missed refresh is expected.
	$effect(() => {
		if (update?.state !== 'running') return;
		const timer = setInterval(async () => {
			now = Date.now();
			try {
				deploys = (await api<Overview>('/network/overview')).deploys;
			} catch {
				// Restarting.
			}
		}, 10_000);
		return () => clearInterval(timer);
	});

	async function updateNow() {
		error = '';
		try {
			deploys = await api<Deploys>('/network/update', { method: 'POST' });
			now = Date.now();
		} catch (e) {
			error = (e as Error).message;
		}
	}
</script>

{#if update?.state === 'running'}
	<progress max="1" value={update.progress}></progress>
	<p class="muted small">
		Updating since {when(deploys.requested_at!)}: pulling the latest version and rebuilding takes about
		{UPDATE_MINUTES} minutes, and the hub restarts on the way.
	</p>
{:else}
	{#if update?.state === 'done'}
		<p class="done">
			{#if update.fresh && update.latest}
				✓ Updated to <code>{update.latest.commit}</code> {update.latest.subject}
			{:else}
				✓ Already up to date{#if update.latest}: <code>{update.latest.commit}</code>{/if}
			{/if}
		</p>
	{:else if update?.state === 'stuck'}
		<p class="small">The update hasn't finished after 30 minutes. See <code>journalctl -u hub-update</code> on the Pi.</p>
	{/if}
	<button onclick={updateNow}>Update now</button>
	{#if error}<p class="error small">{error}</p>{/if}
{/if}

<style>
	progress {
		width: 100%;
		height: 0.9rem;
	}
	.done {
		color: var(--good);
	}
</style>
