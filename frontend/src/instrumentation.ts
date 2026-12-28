/**
 * Next.js server instrumentation — Sprint 1053.
 *
 * Next.js calls register() once when a server instance starts. It loads the Sentry server
 * configuration (sentry.server.config.ts, which initializes only when NEXT_PUBLIC_SENTRY_DSN is set)
 * in the Node.js runtime. onRequestError reports errors thrown in Server Components, route handlers
 * and the proxy; before this file existed nothing loaded the server configuration.
 */
import * as Sentry from "@sentry/nextjs";

export async function register() {
  if (process.env.NEXT_RUNTIME === "nodejs") {
    await import("../sentry.server.config");
  }
}

export const onRequestError = Sentry.captureRequestError;
