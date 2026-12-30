// @sentry/nextjs 11 exports withSentryConfig only from the /config entry point; the package root
// no longer has it, so the old import made every build with a DSN set fail to load this file.
const { withSentryConfig } = require('@sentry/nextjs/config');

/** @type {import('next').NextConfig} */
const nextConfig = {
  // Enable standalone output for Docker deployments
  // This creates a minimal production build that includes only necessary dependencies
  output: 'standalone',

  // Production optimizations
  reactStrictMode: true,

  // Disable x-powered-by header for security
  poweredByHeader: false,

  // Sprint 25: Remove all console methods in production builds
  compiler: {
    removeConsole: process.env.NODE_ENV === 'production',
  },

  // Phase LXV: CSP is now set per-request with a unique nonce in src/proxy.ts.
  // Static headers() cannot carry nonces (must be unique per request), so CSP was
  // moved there. The root layout calls headers() to force dynamic rendering so
  // nonces are injected into inline scripts at request time. Remaining headers are
  // static and safe to keep here.
  async headers() {
    const isProd = process.env.NODE_ENV === 'production'
    return [
      {
        source: '/(.*)',
        headers: [
          {
            key: 'X-Content-Type-Options',
            value: 'nosniff',
          },
          {
            key: 'Referrer-Policy',
            value: 'strict-origin-when-cross-origin',
          },
          {
            key: 'Permissions-Policy',
            value: 'camera=(), microphone=(), geolocation=()',
          },
          {
            key: 'X-Frame-Options',
            value: 'DENY',
          },
          {
            key: 'Cross-Origin-Opener-Policy',
            value: 'same-origin',
          },
          ...(isProd
            ? [
                {
                  key: 'Strict-Transport-Security',
                  value: 'max-age=31536000; includeSubDomains; preload',
                },
              ]
            : []),
          // Prevent search engine indexing on preview/non-production deployments
          ...(!isProd
            ? [
                {
                  key: 'X-Robots-Tag',
                  value: 'noindex, nofollow',
                },
              ]
            : []),
        ],
      },
      {
        // Hero background files carry a version in their names, so they never change.
        source: '/marketing/hero/:path*',
        headers: [{ key: 'Cache-Control', value: 'public, max-age=31536000, immutable' }],
      },
    ]
  },
}

// Sprint 275: Sentry APM — wrap only when DSN is configured
module.exports = process.env.NEXT_PUBLIC_SENTRY_DSN
  ? withSentryConfig(nextConfig, {
      // Suppress source map upload logs during build
      silent: true,
      // Don't upload source maps by default (opt-in via SENTRY_AUTH_TOKEN). The token, org and
      // project are read from SENTRY_AUTH_TOKEN, SENTRY_ORG and SENTRY_PROJECT.
      sourcemaps: {
        upload: Boolean(process.env.SENTRY_AUTH_TOKEN),
      },
    })
  : nextConfig;
