export class ApiError extends Error {
	status: number;
	constructor(status: number, message: string) {
		super(message);
		this.status = status;
	}
}

/** For an error without a message of its own: HTTP/2 responses carry no status text, so a crashed
 * or restarting API used to show up as an empty message. */
export function statusMessage(status: number): string {
	if (status === 502 || status === 503 || status === 504)
		return `the hub's API isn't answering (HTTP ${status}); it may still be starting after an update`;
	if (status >= 500) return `the hub's API hit an error (HTTP ${status})`;
	return `HTTP ${status}`;
}

export async function errorFrom(res: Response): Promise<ApiError> {
	let message = res.statusText || statusMessage(res.status);
	try {
		const body = await res.json();
		if (typeof body.detail === 'string') message = body.detail;
		else if (Array.isArray(body.detail)) message = body.detail.map((d: { msg: string }) => d.msg).join('; ');
	} catch {
		// not JSON; keep statusText
	}
	return new ApiError(res.status, message);
}

export async function api<T>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
	const { json, ...rest } = init;
	const res = await fetch(`/api${path}`, {
		...rest,
		credentials: 'same-origin',
		headers: json === undefined ? rest.headers : { 'content-type': 'application/json', ...rest.headers },
		body: json === undefined ? rest.body : JSON.stringify(json)
	});
	if (!res.ok) throw await errorFrom(res);
	if (res.status === 204) return undefined as T;
	return res.json() as Promise<T>;
}

export type User = {
	id: number;
	username: string;
	display_name: string;
	is_admin: boolean;
	is_owner: boolean;
	device: string | null;
	has_password: boolean;
};

export type ModuleInfo = {
	id: string;
	name: string;
	description: string;
	icon: string;
	path: string;
	folder: 'games' | null;
	owner_only: boolean;
};
