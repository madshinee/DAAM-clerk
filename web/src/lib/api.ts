export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8091";

export type ApiResult =
  | { ok: true; status: number; data: unknown }
  | { ok: false; status: number | null; error: string };

/** Calls the Spring Boot API, optionally with a Clerk session token as Bearer. */
export async function callApi(path: string, token?: string | null): Promise<ApiResult> {
  try {
    const res = await fetch(`${API_URL}${path}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      cache: "no-store",
    });
    if (!res.ok) {
      return { ok: false, status: res.status, error: res.statusText || "Request failed" };
    }
    return { ok: true, status: res.status, data: await res.json() };
  } catch (e) {
    return { ok: false, status: null, error: `API unreachable at ${API_URL} (${(e as Error).message})` };
  }
}
