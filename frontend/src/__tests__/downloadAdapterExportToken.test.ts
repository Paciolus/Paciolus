/**
 * Sprint 1038 (pre-launch order 36A): apiDownload returns the export token.
 *
 * Every export the server builds carries a signed X-Paciolus-Export-Token header
 * for the signed-in user. Share creation accepts bytes only with that token, so
 * the download adapter hands it back with the blob (memory only).
 */
import { apiDownload } from '@/utils/downloadAdapter'

const mockFetch = jest.fn()
global.fetch = mockFetch

function fileResponse(headers: Record<string, string>) {
  return {
    ok: true,
    status: 200,
    headers: new Headers({ 'Content-Disposition': 'attachment; filename="memo.pdf"', ...headers }),
    blob: async () => new Blob(['%PDF-1.4'], { type: 'application/pdf' }),
  }
}

describe('apiDownload export token', () => {
  beforeEach(() => mockFetch.mockReset())

  it('returns the token from the X-Paciolus-Export-Token header', async () => {
    mockFetch.mockResolvedValueOnce(fileResponse({ 'X-Paciolus-Export-Token': 'body.sig' }))
    const result = await apiDownload('/export/pdf', 'tok', { method: 'POST', body: {} })
    expect(result.ok).toBe(true)
    expect(result.filename).toBe('memo.pdf')
    expect(result.exportToken).toBe('body.sig')
  })

  it('returns no token when the header is absent', async () => {
    mockFetch.mockResolvedValueOnce(fileResponse({}))
    const result = await apiDownload('/export/pdf', 'tok', { method: 'POST', body: {} })
    expect(result.ok).toBe(true)
    expect(result.exportToken).toBeUndefined()
    expect('exportToken' in result).toBe(false)
  })
})
