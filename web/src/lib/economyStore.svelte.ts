/** The owner's economy, loaded and saved the same way by the economy and goals pages. */
import { api } from './api.ts';
import { complete, pick, project, record, syncAccounts, type Economy, type Prices } from './economy.ts';
import { session } from './session.svelte.ts';

export type PriceHistory = { prices: Prices; ig_configured: boolean; error: string };

/** Load the economy for the owner and save every change a moment after it is made, so typing
 * doesn't send a request per key. Call while a page sets up. */
export function useEconomy() {
	const s = $state({
		e: null as Economy | null,
		error: '',
		saved: '',
		ph: { prices: {}, ig_configured: true, error: '' } as PriceHistory,
		// Accounts that holdings name take their value, which the save below then keeps.
		async loadPrices(request: Promise<PriceHistory>) {
			s.ph = await request;
			if (s.e && syncAccounts(s.e, s.ph.prices)) record(s.e);
		}
	});
	let last = '';

	$effect(() => {
		if (session.user?.is_owner)
			api<Economy>('/economy')
				.then((r) => {
					// Saved as loaded, so this month's history note below is saved too.
					last = JSON.stringify(r);
					record(r);
					for (const g of r.goals) {
						// Goals from before accounts could be chosen: "investments only" becomes those accounts.
						if (g.kind === 'investments')
							(g.accounts = pick(g, r.accounts).map((a) => a.name)), (g.kind = 'net_worth');
						// Goals saved before progress was measured from where they started: from today.
						g.start ??= project(g, r.accounts, r.growth).points[0];
					}
					s.e = r;
					return s.loadPrices(api<PriceHistory>('/economy/prices'));
				})
				.catch((err) => (s.error = err.message));
	});

	$effect(() => {
		if (!s.e) return;
		complete(s.e);
		const json = JSON.stringify(s.e);
		if (json === last) return;
		const t = setTimeout(async () => {
			try {
				await api('/economy', { method: 'PUT', body: json, headers: { 'content-type': 'application/json' } });
				last = json;
				s.error = '';
				s.saved = 'Saved';
			} catch (err) {
				s.error = (err as Error).message;
				s.saved = '';
			}
		}, 600);
		return () => clearTimeout(t);
	});

	return s;
}
