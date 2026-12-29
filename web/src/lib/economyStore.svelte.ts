/** The owner's economy, loaded and saved the same way by the economy and goals pages. */
import { api } from './api.ts';
import { complete, CURRENCIES, dividendYield, isoDate, pick, project, record, syncAccounts, toLookUp, type Economy, type Found, type Prices } from './economy.ts';
import { session } from './session.svelte.ts';

export type PriceHistory = { prices: Prices; ig_configured: boolean; error: string };

/** Load the economy for the owner and save every change a moment after it is made, so typing
 * doesn't send a request per key. Call while a page sets up. */
export function useEconomy() {
	const s = $state({
		e: null as Economy | null,
		error: '',
		saved: '',
		// What the last Yahoo lookup found, in words, for the holdings tab.
		looked: '',
		ph: { prices: {}, ig_configured: true, error: '' } as PriceHistory,
		// Accounts that holdings name take their value, which the save below then keeps.
		async loadPrices(request: Promise<PriceHistory>) {
			s.ph = await request;
			if (s.e) syncAccounts(s.e, s.ph.prices), record(s.e, undefined, s.ph.prices);
			if (s.e) await s.lookUp(s.e);
		},
		// Once a month, what Yahoo Finance says each holding is, one at a time; then the goals'
		// dividend yield from them. A failed lookup keeps what was found before, until next month.
		lookUp
	});

	// all: every holding now, not only those not asked this month (the Look up now button).
	async function lookUp(e: Economy, all = false) {
		const asked = all ? e.holdings : toLookUp(e.holdings);
		const failed: string[] = [];
		for (const h of asked) {
			try {
				const f = await api<Found>('/economy/lookup', {
					method: 'POST',
					body: JSON.stringify({ name: h.market_name || h.name, symbol: h.yahoo || '' }),
					headers: { 'content-type': 'application/json' }
				});
				(h.found = { ...f, month: isoDate().slice(0, 7) }), (h.yahoo = f.symbol);
				// Priced from Yahoo, so in the currency Yahoo quotes it in, converted with IG's market for it.
				if (!h.epic && f.currency && f.currency in CURRENCIES)
					(h.fx_epic = CURRENCIES[f.currency]), (h.fx_name = f.currency === 'SEK' ? '' : `${f.currency}/SEK`);
			} catch (err) {
				failed.push(`${h.name}: ${(err as Error).message}`);
				const none = { symbol: h.yahoo || '', name: '', type: '', sector: '', region: '', dividend_pct: 0 };
				h.found = { ...(h.found ?? none), symbol: h.yahoo || h.found?.symbol || '', month: isoDate().slice(0, 7) };
			}
		}
		if (asked.length)
			s.looked = failed.length
				? `Yahoo Finance answered for ${asked.length - failed.length} of ${asked.length}. ${failed.join(' ')}`
				: `Yahoo Finance answered for all ${asked.length}.`;
		const y = dividendYield(e, s.ph.prices);
		if (y !== null && y !== e.growth.dividend_pct) e.growth.dividend_pct = y;
	}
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
