import { apiGet, type ApiRequestOptions, type ApiResponse } from '@/utils'

/** The most items the API returns in one page. */
const PAGE_SIZE = 100

interface Page<T> {
  items: T[]
  total_count: number
}

export interface AllPages<T> {
  items: T[]
  totalCount: number
}

/**
 * Read every page of a paginated list.
 *
 * Fails as a whole when any page fails, so a partial list is never shown as the full one.
 * An item that moves between pages while they are read is kept once.
 */
export async function fetchAllPages<T extends { id: number }>(
  path: string,
  token: string | null,
  filters: Record<string, string | undefined> = {},
  options?: ApiRequestOptions,
): Promise<ApiResponse<AllPages<T>>> {
  const byId = new Map<number, T>()

  for (let page = 1; ; page++) {
    const params = new URLSearchParams({ page: String(page), page_size: String(PAGE_SIZE) })
    for (const [name, value] of Object.entries(filters)) {
      if (value) params.append(name, value)
    }
    const response = await (options
      ? apiGet<Page<T>>(`${path}?${params}`, token, options)
      : apiGet<Page<T>>(`${path}?${params}`, token))
    if (!response.ok || !response.data) return { ...response, ok: false, data: undefined }

    const seenBefore = byId.size
    for (const item of response.data.items) byId.set(item.id, item)
    const totalCount = response.data.total_count
    if (byId.size >= totalCount || byId.size === seenBefore) {
      return { ...response, data: { items: [...byId.values()], totalCount } }
    }
  }
}
