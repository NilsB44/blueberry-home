// Run with `npm test` (Node strips the types; no test framework needed).
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { errorFrom } from '../src/lib/api.ts';

test('an API error says what went wrong even without a status text', async () => {
	// HTTP/2 has no status text, and uvicorn's 500 is plain text: the 2026-12-04 outage showed nothing.
	const crashed = await errorFrom(new Response('Internal Server Error', { status: 500 }));
	assert.equal(crashed.message, "the hub's API hit an error (HTTP 500)");
	const down = await errorFrom(new Response('', { status: 502 }));
	assert.match(down.message, /isn't answering \(HTTP 502\)/);
	assert.equal((await errorFrom(new Response('', { status: 404 }))).message, 'HTTP 404');
});

test("the API's own message wins", async () => {
	const res = new Response(JSON.stringify({ detail: 'Away access is off' }), { status: 403 });
	assert.equal((await errorFrom(res)).message, 'Away access is off');
});
