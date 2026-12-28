/**
 * @jest-environment node
 */
/**
 * Sprint 1053 (pre-launch order 28, item 26A): the server Sentry setup.
 *
 * src/instrumentation.ts is the file Next.js calls on server start. Its register() must load
 * sentry.server.config.ts, and its onRequestError must report a thrown server error. The real SDK
 * and the real configuration run; Sentry.init is wrapped only to swap in an in-memory transport, so
 * the test reads each event as it would leave the server, after the scrubbing hooks.
 */
import type { Envelope, Event, Transport } from '@sentry/core'

const DSN = 'https://examplePublicKey@o0.ingest.sentry.io/0'
const sentEvents: Event[] = []
const initCalls: Array<Record<string, unknown>> = []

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

type Instrumentation = typeof import('../instrumentation')

describe('server Sentry instrumentation', () => {
  let instrumentation: Instrumentation

  beforeAll(async () => {
    process.env.NEXT_PUBLIC_SENTRY_DSN = DSN
    process.env.NEXT_RUNTIME = 'nodejs'
    instrumentation = require('../instrumentation')
    // The SDK warns that Jest can't take its module-loader hooks; that concerns span recording, not errors.
    const warn = jest.spyOn(console, 'warn').mockImplementation(() => {})
    await instrumentation.register()
    warn.mockRestore()
  })

  afterAll(async () => {
    await Sentry.close()
    delete process.env.NEXT_PUBLIC_SENTRY_DSN
    delete process.env.NEXT_RUNTIME
  })

  it('register() initializes the server SDK once, with the settings unchanged', () => {
    expect(initCalls).toHaveLength(1)
    const options = initCalls[0]!
    expect(options.dsn).toBe(DSN)
    expect(options.tracesSampleRate).toBe(0.1)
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

  it('onRequestError is the SDK request-error handler', () => {
    expect(instrumentation.onRequestError).toBe(Sentry.captureRequestError)
  })

  it('sends a thrown server error, with the scrubbing hooks applied', async () => {
    Sentry.addBreadcrumb({ category: 'fetch', data: { url: 'https://api.paciolus.com/clients?id=42' } })
    Sentry.getGlobalScope().addEventProcessor((event) => ({
      ...event,
      request: { ...event.request, data: 'uploaded rows' },
    }))

    let thrown: unknown
    try {
      throw new Error('server boom')
    } catch (error) {
      thrown = error
    }
    instrumentation.onRequestError(
      thrown,
      { path: '/tools/journal-entry-testing?token=secret', method: 'GET', headers: { cookie: 'session=1' } },
      { routerKind: 'App Router', routePath: '/tools/journal-entry-testing', routeType: 'render' },
    )
    await Sentry.flush(2000)

    expect(sentEvents).toHaveLength(1)
    const event = sentEvents[0]!
    expect(event.exception?.values?.[0]?.value).toBe('server boom')
    expect(event.request?.data).toBe('[Stripped — Zero-Storage]')
    const fetchCrumb = event.breadcrumbs?.find((b) => b.category === 'fetch')
    expect(fetchCrumb?.data?.url).toBe('https://api.paciolus.com/clients')
    const serialized = JSON.stringify(event)
    expect(serialized).not.toContain('session=1')
    expect(serialized).not.toContain('token=secret')
  })
})
