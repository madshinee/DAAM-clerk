import Link from "next/link";
import { callApi } from "@/lib/api";

export default async function Home() {
  const pub = await callApi("/public");

  return (
    <div className="space-y-8">
      <section className="space-y-3">
        <h1 className="text-3xl font-semibold">Planets, secured by Clerk</h1>
        <p className="text-zinc-600 dark:text-zinc-400">
          The DAAM Keycloak demo, rebuilt: same Spring Boot API, but tokens now come from Clerk.
          Sign in, then open the protected page to call <code>/planets</code>.
        </p>
        <Link
          href="/planets"
          prefetch={false}
          className="inline-block rounded-md bg-zinc-900 px-4 py-2 text-sm text-white dark:bg-white dark:text-zinc-900"
        >
          Go to planets
        </Link>
      </section>

      <section className="rounded-lg border border-zinc-200 p-4 dark:border-zinc-800">
        <h2 className="mb-2 font-medium">
          Public endpoint <code className="text-sm">GET /public</code> (no token)
        </h2>
        <pre className="overflow-x-auto text-sm">
          {pub.ok ? JSON.stringify(pub.data) : `Error ${pub.status ?? ""}: ${pub.error}`}
        </pre>
      </section>
    </div>
  );
}
