import assert from 'node:assert/strict';
import { mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { test } from 'node:test';
import { createRawSnippet } from 'svelte';
import { compile } from 'svelte/compiler';
import { render } from 'svelte/server';

const source = readFileSync(new URL('../src/lib/ItemRow.svelte', import.meta.url), 'utf8');

// Compiled for the server into node_modules, so its own `svelte` imports resolve.
async function itemRow(): Promise<any> {
	const dir = new URL('../node_modules/.cache/itemrow-test/', import.meta.url);
	mkdirSync(dir, { recursive: true });
	const file = new URL(`ItemRow-${Date.now()}.js`, dir);
	writeFileSync(file, compile(source, { generate: 'server', filename: 'ItemRow.svelte' }).js.code);
	return (await import(file.href)).default;
}

const html = async (props: Record<string, unknown>) => {
	const children = createRawSnippet(() => ({ render: () => '<span class="grow">Spotify</span>' }));
	const { body } = render(await itemRow(), { props: { name: 'Spotify', children, ...props } });
	// Svelte's own <!--[--> markers stay in: the checks below look past them.
	return body;
};

test('edit and remove sit together at the end of the row, remove after edit', async () => {
	const row = await html({ onedit() {}, onremove() {} });
	const actions = row.match(/<span class="item-row-actions[^"]*">(.*?)<\/span>/s);
	assert.ok(actions, row);
	const labels = [...actions[1].matchAll(/aria-label="([^"]+)"/g)].map((m) => m[1]);
	assert.deepEqual(labels, ['Edit Spotify', 'Remove Spotify']);
	assert.ok(row.indexOf('Spotify</span>') < row.indexOf('item-row-actions'), 'the entry comes before its icons');
});

test('a row without remove shows only the edit icon', async () => {
	const row = await html({ onedit() {} });
	assert.match(row, /Edit Spotify/);
	assert.doesNotMatch(row, /Remove/);
});

// A page's global rule for a common name (like .econ .line, a grid) once broke the row's layout.
test("the row's class names are its own, and no stylesheet restyles them", () => {
	const classes = [...source.matchAll(/class="([^"{]+)"/g)].flatMap((m) => m[1].split(/\s+/));
	assert.deepEqual(classes.filter((c) => !c.startsWith('item-row') && c !== 'ghost'), []);
	const dir = new URL('../src/lib/', import.meta.url);
	const sheets = [new URL('../src/app.css', import.meta.url), ...readdirSync(dir).filter((f) => f.endsWith('.css')).map((f) => new URL(f, dir))];
	for (const sheet of sheets) assert.doesNotMatch(readFileSync(sheet, 'utf8'), /\.item-row/, sheet.pathname);
});
