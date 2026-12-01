import type { NextConfig } from "next";

// Security headers sent on every response. The Content-Security-Policy itself is generated per
// request (with a nonce) by Clerk in src/proxy.ts.
const securityHeaders = [
  // HTTPS only for 2 years, subdomains included (ignored by browsers over plain http://localhost)
  { key: "Strict-Transport-Security", value: "max-age=63072000; includeSubDomains; preload" },
  // No framing (clickjacking); also enforced by CSP frame-ancestors 'none'
  { key: "X-Frame-Options", value: "DENY" },
  // No MIME sniffing
  { key: "X-Content-Type-Options", value: "nosniff" },
  // Send only the origin to other sites, never full URLs
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  // Browser features this app never uses
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(), payment=(), usb=()" },
  // Keep the page isolated from popups it opens
  { key: "Cross-Origin-Opener-Policy", value: "same-origin-allow-popups" },
];

const nextConfig: NextConfig = {
  // Do not advertise the framework ("X-Powered-By: Next.js")
  poweredByHeader: false,
  // Cache Components / Partial Prerendering are turned off on purpose: a nonce-based CSP needs
  // every page to be rendered per request (see Next.js guide "Content Security Policy").
  // Every page here depends on the signed-in user anyway.
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
