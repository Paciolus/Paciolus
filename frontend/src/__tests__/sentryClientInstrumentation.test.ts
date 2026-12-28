/**
 * Sprint 1053 (pre-launch order 28, item 26A): the browser Sentry setup in src/instrumentation-client.ts.
 *
 * The real SDK and the real configuration file run here. The only change is the transport: Sentry.init
 * is wrapped so the SDK sends its envelopes to an in-memory list instead of the network, which lets the
 * test read the event exactly as it would leave the browser, after every scrubbing hook has run.
 */
import type { Envelope, Event, Transport } from '@sentry/core'

// jsdom has no Performance Timeline API; the SDK's web-vitals tracking calls it once tracing starts.
if (typeof performance.getEntriesByType !== 'function') {
  Object.defineProperty(performance, 'getEntriesByType', { value: () => [], configurable: true })
}

const DSN = 'https://examplePublicKey@o0.ingest.sentry.io/0'
const sentEvents: Event[] = []

function memoryTransport(): Transport {
  return {
    send: async (envelope: Envelope) => {
      for (const [header, payload] of envelope[1]) {
        if ((header as { type?: string }).type === 'event') sentEvents.push(payload as Event)
      }
      return { statusCode: 200 }
    },
    flush: async () => true,
  }
}

const initCalls: Array<Record<string, unknown>> = []

jest.mock('@sentry/nextjs', () => {
  const actual = jest.requireActual('@sentry/nextjs')
  return {
    ...actual,
    init: (options: Record<string, unknown>) => {
      initCalls.push(options)
      return actual.init({ ...options, transport: memoryTransport })
    },
  }
})

const Sentry = require('@sentry/nextjs') as typeof import('@sentry/nextjs')

describe('browser Sentry instrumentation', () => {
  let instrumentation: { onRouterTransitionStart?: unknown }

  beforeAll(() => {
    process.env.NEXT_PUBLIC_SENTRY_DSN = DSN
    jest.isolateModules(() => {
      instrumentation = require('../instrumentation-client')
    })
  })

  afterAll(async () => {
    await Sentry.close()
    delete process.env.NEXT_PUBLIC_SENTRY_DSN
  })

  beforeEach(() => {
    sentEvents.length = 0
  })

  it('initializes once, with the privacy and sampling settings unchanged', () => {
    expect(initCalls).toHaveLength(1)
    const options = initCalls[0]!
    expect(options.dsn).toBe(DSN)
    expect(options.tracesSampleRate).toBe(0.1)
    expect(options.replaysSessionSampleRate).toBe(0)
    expect(options.replaysOnErrorSampleRate).toBe(0)
    expect(options.dataCollection).toEqual({
      userInfo: false,
      cookies: false,
      httpHeaders: false,
      httpBodies: [],
      urlQueryParams: false,
      databaseQueryData: false,
      stackFrameVariables: false,
      graphQL: { document: false, variables: false },
      genAI: { inputs: false, outputs: false },
    })
    expect(typeof options.beforeSend).toBe('function')
    expect(typeof options.beforeBreadcrumb).toBe('function')
  })

  it('exports the App Router navigation hook', () => {
    expect(instrumentation.onRouterTransitionStart).toBe(Sentry.captureRouterTransitionStart)
  })

  it('sends a thrown browser error, with the scrubbing hooks applied', async () => {
    window.history.pushState({}, '', '/tools/journal-entry-testing?token=secret-token&email=a%40b.c')
    Sentry.addBreadcrumb({ category: 'fetch', data: { url: 'https://api.paciolus.com/engagements?client_id=42' } })
    // Stands in for data a page could attach; the configuration's beforeSend must strip it.
    Sentry.getGlobalScope().addEventProcessor((event) => ({
      ...event,
      request: {
        ...event.request,
        data: 'uploaded rows',
        headers: { ...event.request?.headers, Referer: 'https://paciolus.com/settings?invite=abc' },
      },
    }))

    const error = new Error('browser boom')
    window.dispatchEvent(new ErrorEvent('error', { error, message: error.message }))
    await Sentry.flush(2000)

    expect(sentEvents).toHaveLength(1)
    const event = sentEvents[0]!
    expect(event.exception?.values?.[0]?.value).toBe('browser boom')
    expect(event.request?.data).toBe('[Stripped — Zero-Storage]')
    expect(event.request?.url).toBe('http://localhost/tools/journal-entry-testing')
    expect(event.request?.headers?.Referer).toBe('https://paciolus.com/settings')
    const fetchCrumb = event.breadcrumbs?.find((b) => b.category === 'fetch')
    expect(fetchCrumb?.data?.url).toBe('https://api.paciolus.com/engagements')
  })
})

describe('browser Sentry instrumentation without a DSN', () => {
  it('does not initialize', () => {
    const before = initCalls.length
    delete process.env.NEXT_PUBLIC_SENTRY_DSN
    jest.isolateModules(() => {
      require('../instrumentation-client')
    })
    expect(initCalls).toHaveLength(before)
  })
})
