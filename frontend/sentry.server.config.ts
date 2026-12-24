/**
 * Sentry Server-side Configuration
 * Sprint 275: APM Integration (Zero-Storage compliant)
 * Loaded by register() in src/instrumentation.ts (Sprint 1053).
 *
 * Initialized only when NEXT_PUBLIC_SENTRY_DSN is set.
 * No PII, no request bodies.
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

    // Strip request bodies before sending
    beforeSend(event) {
      if (event.request?.data) {
        event.request.data = "[Stripped — Zero-Storage]";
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
