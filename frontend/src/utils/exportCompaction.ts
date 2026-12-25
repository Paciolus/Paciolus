/**
 * Compact export requests — Sprint 1010 (pre-launch prompt 14, PERF A-02 / B-02).
 *
 * The browser holds the analysis result and used to post all of it back for every
 * export, so a large analysis could not be exported. Each export now sends only the
 * fields its generator reads (the spec for its route, generated from
 * backend/shared/export_compact.py), with each list of records sent column by column
 * and each flagged transaction sent once. The export route expands the request to the
 * shape it has always read, so the PDF and CSV are unchanged.
 *
 * This mirrors `compact_request` in backend/shared/export_compact.py; the golden cases in
 * src/__tests__/fixtures/exportCompaction.golden.json keep the two identical.
 */

import { COMPACT_MARKER, COMPACT_VERSION, EXPORT_SPECS, POOLS_KEY, type ExportSpecNode } from '@/utils/exportSpecs.generated'

type Json = unknown
type JsonObject = Record<string, Json>
type SpecObject = Exclude<ExportSpecNode, true>
type Pools = Map<string, { store: JsonObject[]; index: Map<string, number> }>

interface Table {
  n: number
  m?: number
  c?: Record<string, Json[]>
  k?: Record<string, Json>
  a?: Record<string, number[]>
  p?: Record<string, string>
}

const has = (obj: object, key: string): boolean => Object.prototype.hasOwnProperty.call(obj, key)

function isObject(value: Json): value is JsonObject {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

/** A scalar's JSON kind; null for objects and arrays (never folded into a constant). */
function kind(value: Json): string | null {
  if (value === null) return 'null'
  const t = typeof value
  return t === 'boolean' || t === 'number' || t === 'string' ? t : null
}

function project(value: Json, spec: ExportSpecNode, pools: Pools): Json {
  if (spec === true || value === null || value === undefined) return value
  if (spec.rows) return Array.isArray(value) ? encodeTable(value, spec, pools) : value
  if (spec.list) {
    const item = spec.list
    return Array.isArray(value) ? value.map(v => project(v, item, pools)) : value
  }
  if (spec.fields && isObject(value)) {
    const fields = spec.fields
    const drop = new Set(spec.drop ?? [])
    const out: JsonObject = {}
    for (const [k, v] of Object.entries(value)) {
      if (drop.has(k)) continue
      if (has(fields, k)) out[k] = project(v, fields[k] as ExportSpecNode, pools)
      else if (spec.other) out[k] = v
    }
    return out
  }
  return value
}

function encodeTable(rows: Json[], spec: SpecObject, pools: Pools): Table {
  const n = rows.length
  const filled = spec.limit === undefined ? rows : rows.slice(0, spec.limit)
  const fields = spec.rows ?? {}
  const names: string[] = []
  const seen = new Set<string>()
  for (const r of filled) {
    if (!isObject(r)) continue
    for (const k of Object.keys(r)) {
      if (!seen.has(k) && (has(fields, k) || spec.other)) {
        seen.add(k)
        names.push(k)
      }
    }
  }
  const table: Table = { n }
  if (spec.limit !== undefined && filled.length < n) table.m = filled.length
  const columns: Record<string, Json[]> = {}
  const constants: Record<string, Json> = {}
  const absent: Record<string, number[]> = {}
  const pooled: Record<string, string> = {}
  for (const name of names) {
    const node: ExportSpecNode = has(fields, name) ? (fields[name] as ExportSpecNode) : true
    const values: Json[] = []
    const missing: number[] = []
    filled.forEach((r, i) => {
      if (!isObject(r) || !has(r, name)) {
        missing.push(i)
        values.push(null)
        return
      }
      const v = r[name]
      if (node !== true && node.pool) {
        pooled[name] = node.pool
        if (isObject(v)) {
          const projected = project(v, { fields: node.fields ?? {}, other: false }, pools) as JsonObject
          let pool = pools.get(node.pool)
          if (!pool) {
            pool = { store: [], index: new Map() }
            pools.set(node.pool, pool)
          }
          const key = JSON.stringify(projected)
          let at = pool.index.get(key)
          if (at === undefined) {
            at = pool.store.length
            pool.index.set(key, at)
            pool.store.push(projected)
          }
          values.push(at)
        } else {
          values.push(null)
        }
      } else {
        values.push(project(v, node, pools))
      }
    })
    if (missing.length) absent[name] = missing
    const first = values[0]
    const firstKind = values.length ? kind(first) : null
    if (!has(pooled, name) && !missing.length && firstKind !== null && values.every(v => kind(v) === firstKind && v === first)) {
      constants[name] = first
    } else {
      columns[name] = values
    }
  }
  if (Object.keys(columns).length) table.c = columns
  if (Object.keys(constants).length) table.k = constants
  if (Object.keys(absent).length) table.a = absent
  if (Object.keys(pooled).length) table.p = pooled
  return table
}

/** The compact form of an export request under `spec` (exported for tests). */
export function compactRequest(body: JsonObject, spec: ExportSpecNode): JsonObject {
  const pools: Pools = new Map()
  const out = project(body, spec, pools) as JsonObject
  out[COMPACT_MARKER] = COMPACT_VERSION
  if (pools.size) {
    const encoded: Record<string, Table> = {}
    for (const [name, { store }] of pools) encoded[name] = encodeTable(store, { rows: {}, other: true }, new Map())
    out[POOLS_KEY] = encoded
  }
  return out
}

/**
 * The body to send to an export route: compact when the route has a spec, otherwise
 * the body as it is.
 */
export function compactExportBody(endpoint: string, body: Record<string, unknown>): Record<string, unknown> {
  return has(EXPORT_SPECS, endpoint) ? compactRequest(body, EXPORT_SPECS[endpoint] as ExportSpecNode) : body
}
