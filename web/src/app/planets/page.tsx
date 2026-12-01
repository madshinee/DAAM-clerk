import { auth } from "@clerk/nextjs/server";
import { callApi } from "@/lib/api";
import BrowserCall from "./browser-call";

export default async function PlanetsPage() {
  // proxy.ts already guarantees a signed-in user here.
  const { userId, sessionClaims, getToken } = await auth();

  // Server-side call: Next.js server -> Spring Boot, with the user's Clerk session token.
  const token = await getToken();
  const result = await callApi("/planets", token);

  const roles = (sessionClaims as Record<string, unknown> | null)?.roles;

  return (
    <div className="space-y-8">
      <section className="space-y-1">
        <h1 className="text-3xl font-semibold">Planets</h1>
        <p className="text-sm text-zinc-600 dark:text-zinc-400">
          User <code>{userId}</code> · roles claim: <code>{JSON.stringify(roles ?? null)}</code>
        </p>
      </section>

      <section className="rounded-lg border border-zinc-200 p-4 dark:border-zinc-800">
        <h2 className="mb-3 font-medium">
          Server-side call <code className="text-sm">GET /planets</code>
        </h2>
        {result.ok ? (
          <ul className="grid grid-cols-2 gap-2 sm:grid-cols-3">
            {(result.data as string[]).map((p) => (
              <li key={p} className="rounded-md bg-zinc-100 px-3 py-2 text-sm dark:bg-zinc-900">
                {p}
              </li>
            ))}
          </ul>
        ) : (
          <ErrorHelp status={result.status} error={result.error} />
        )}
      </section>

      <BrowserCall />
    </div>
  );
}

function ErrorHelp({ status, error }: { status: number | null; error: string }) {
  let hint = "";
  if (status === 403) {
    hint =
      'Signed in, but the token has no "user" role. In the Clerk dashboard: set the user\'s public metadata to {"roles":["user"]} and add the session-token claim {"roles":"{{user.public_metadata.roles}}"}. Then sign out and in again.';
  } else if (status === 401) {
    hint = "The API rejected the token. Check that CLERK_ISSUER in the API matches your Clerk instance.";
  } else if (status === null) {
    hint = "Start the API: cd api, then mvn spring-boot:run (with CLERK_ISSUER set).";
  }
  return (
    <div className="space-y-2 text-sm">
      <p className="font-medium text-red-600 dark:text-red-400">
        Error {status ?? ""}: {error}
      </p>
      {hint && <p className="text-zinc-600 dark:text-zinc-400">{hint}</p>}
    </div>
  );
}
