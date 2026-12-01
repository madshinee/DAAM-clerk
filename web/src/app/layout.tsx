import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";
import { ClerkProvider, Show, SignInButton, SignUpButton, UserButton } from "@clerk/nextjs";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "Planets | Clerk demo",
  description: "The DAAM Keycloak demo, rebuilt with Clerk",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    // dynamic: Clerk renders its <script> tags per request with the CSP nonce (see src/proxy.ts)
    <ClerkProvider dynamic>
      <html
        lang="en"
        className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
      >
        <body className="min-h-full flex flex-col bg-zinc-50 text-zinc-900 dark:bg-zinc-950 dark:text-zinc-100">
          <header className="flex items-center justify-between gap-4 border-b border-zinc-200 px-6 py-3 dark:border-zinc-800">
            <nav className="flex items-center gap-4 text-sm">
              <Link href="/" className="font-semibold">Planets</Link>
              <Link href="/planets" prefetch={false} className="text-zinc-600 hover:underline dark:text-zinc-400">
                Protected page
              </Link>
            </nav>
            {/* Session-dependent UI, streamed inside Suspense */}
            <Suspense fallback={<div className="h-8 w-8" />}>
            <div className="flex items-center gap-3 text-sm">
              <Show when="signed-out">
                <SignInButton />
                <SignUpButton>
                  <button className="rounded-md bg-zinc-900 px-3 py-1.5 text-white dark:bg-white dark:text-zinc-900">
                    Sign up
                  </button>
                </SignUpButton>
              </Show>
              <Show when="signed-in">
                <UserButton />
              </Show>
            </div>
            </Suspense>
          </header>
          <main className="mx-auto w-full max-w-3xl flex-1 px-6 py-10">
            <Suspense fallback={<p className="text-sm text-zinc-500">Loading...</p>}>{children}</Suspense>
          </main>
        </body>
      </html>
    </ClerkProvider>
  );
}
