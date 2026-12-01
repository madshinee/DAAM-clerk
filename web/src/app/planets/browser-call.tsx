"use client";

import { useAuth } from "@clerk/nextjs";
import { useState } from "react";
import { callApi, type ApiResult } from "@/lib/api";

/**
 * Same call, but from the browser: shows CORS works and lets you inspect the token.
 * (Keycloak equivalent: keycloak-angular's HTTP interceptor adding the Bearer header.)
 */
export default function BrowserCall() {
  const { getToken } = useAuth();
  const [result, setResult] = useState<ApiResult | null>(null);
  const [claims, setClaims] = useState<Record<string, unknown> | null>(null);

  async function run() {
    const token = await getToken();
    setClaims(token ? decodePayload(token) : null);
    setResult(await callApi("/planets", token));
  }

  return (
    <section className="space-y-3 rounded-lg border border-zinc-200 p-4 dark:border-zinc-800">
      <div className="flex items-center justify-between gap-4">
        <h2 className="font-medium">Browser-side call</h2>
        <button
          onClick={run}
          className="rounded-md bg-zinc-900 px-3 py-1.5 text-sm text-white dark:bg-white dark:text-zinc-900"
        >
          Call API from browser
        </button>
      </div>
      {result && (
        <pre className="overflow-x-auto text-sm">
          {result.ok ? JSON.stringify(result.data) : `Error ${result.status ?? ""}: ${result.error}`}
        </pre>
      )}
      {claims && (
        <details>
          <summary className="cursor-pointer text-sm text-zinc-600 dark:text-zinc-400">
            Session token claims (compare with a Keycloak access token)
          </summary>
          <pre className="mt-2 overflow-x-auto text-xs">{JSON.stringify(claims, null, 2)}</pre>
        </details>
      )}
    </section>
  );
}

function decodePayload(token: string): Record<string, unknown> | null {
  try {
    const part = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    return JSON.parse(atob(part.padEnd(part.length + ((4 - (part.length % 4)) % 4), "=")));
  } catch {
    return null;
  }
}
