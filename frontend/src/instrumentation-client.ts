/**
 * Sentry Client-side Configuration
 * Sprint 275: APM Integration (Zero-Storage compliant)
 * Sprint 1053: moved from sentry.client.config.ts, which Turbopack builds never load. Next.js runs
 * this file (src/instrumentation-client.ts) in the browser before the app becomes interactive.
 *
 * Initialized only when NEXT_PUBLIC_SENTRY_DSN is set.
 * No session replays, no PII, no request bodies.
 */
import * as Sentry from "@sentry/nextjs";

const dsn = process.env.NEXT_PUBLIC_SENTRY_DSN;

if (dsn) {
  Sentry.init({
    dsn,
    environment: process.env.NODE_ENV,

    // Performance monitoring — sample 10% of transactions
    tracesSampleRate: parseFloat(
      process.env.NEXT_PUBLIC_SENTRY_TRACES_SAMPLE_RATE || "0.1"
    ),

    // Zero-Storage compliance: no session replays
    replaysSessionSampleRate: 0,
    replaysOnErrorSampleRate: 0,

    // No PII collection. Sentry v11 removed `sendDefaultPii` and its
    // replacement, `dataCollection`, collects every category by default — so
    // each one is switched off here explicitly (available since v10.76).
    dataCollection: {
      userInfo: false,
      cookies: false,
      httpHeaders: false,
      httpBodies: [],
      urlQueryParams: false,
      databaseQueryData: false,
      stackFrameVariables: false,
      graphQL: { document: false, variables: false },
      genAI: { inputs: false, outputs: false },
    },

    // Strip request bodies and scrub URLs before sending
    beforeSend(event) {
      if (event.request?.data) {
        event.request.data = "[Stripped — Zero-Storage]";
      }
      // Scrub query strings from page URL (prevents token/email leakage)
      if (event.request?.url) {
        const qIdx = event.request.url.indexOf("?");
        if (qIdx !== -1) {
          event.request.url = event.request.url.slice(0, qIdx);
        }
      }
      // Scrub query strings from Referer header
      const headers = event.request?.headers;
      if (headers?.Referer) {
        const qIdx = headers.Referer.indexOf("?");
        if (qIdx !== -1) {
          headers.Referer = headers.Referer.slice(0, qIdx);
        }
      }
      return event;
    },

    // Strip URL query params from breadcrumbs (engagement/client IDs)
    beforeBreadcrumb(breadcrumb) {
      if (
        (breadcrumb.category === "xhr" || breadcrumb.category === "fetch") &&
        breadcrumb.data?.url
      ) {
        const url = breadcrumb.data.url as string;
        const qIdx = url.indexOf("?");
        if (qIdx !== -1) {
          breadcrumb.data.url = url.slice(0, qIdx);
        }
      }
      return breadcrumb;
    },
  });
}

// App Router navigation spans (sampled by tracesSampleRate above). A no-op when Sentry was not initialized.
export const onRouterTransitionStart = Sentry.captureRouterTransitionStart;
