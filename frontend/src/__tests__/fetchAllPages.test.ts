import { fetchAllPages } from '@/utils/fetchAllPages'

const mockGet = jest.fn()
jest.mock('@/utils', () => ({ apiGet: (...args: unknown[]) => mockGet(...args) }))

const page = (ids: number[], total: number) => ({ ok: true, status: 200, data: { items: ids.map(id => ({ id })), total_count: total } })
const ids = (from: number, to: number) => Array.from({ length: to - from + 1 }, (_, i) => from + i)

beforeEach(() => mockGet.mockReset())

it('stops after one request when everything fits on a page', async () => {
  mockGet.mockResolvedValue(page([1, 2], 2))
  const { data } = await fetchAllPages('/clients', 't')
  expect(data).toEqual({ items: [{ id: 1 }, { id: 2 }], totalCount: 2 })
  expect(mockGet).toHaveBeenCalledTimes(1)
})

it('fails as a whole when a later page fails, rather than returning part of the list', async () => {
  mockGet.mockResolvedValueOnce(page(ids(1, 100), 150)).mockResolvedValueOnce({ ok: false, status: 500, error: 'down' })
  expect(await fetchAllPages('/clients', 't')).toMatchObject({ ok: false, status: 500, error: 'down', data: undefined })
})

it('ends, with each item once, when the list shrinks or shifts while it is read', async () => {
  // Item 100 appears on both pages and the promised 150th item was deleted meanwhile.
  mockGet
    .mockResolvedValueOnce(page(ids(1, 100), 150))
    .mockResolvedValueOnce(page(ids(100, 148), 150))
    .mockResolvedValue(page([], 150))
  const { data } = await fetchAllPages('/clients', 't')
  expect(data?.items).toHaveLength(148)
  expect(mockGet).toHaveBeenCalledTimes(3)
})
