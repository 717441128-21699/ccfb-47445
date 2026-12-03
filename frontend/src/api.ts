import type { Banquet, Catalog, MenuCheck, Schedule, BanquetSummary } from './types'

const BASE = '/api'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(BASE + path, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  })
  const text = await res.text()
  const body = text ? JSON.parse(text) : null
  if (!res.ok) {
    const errors = (body && (body.errors as string[])) || [`请求失败（${res.status}）`]
    throw new ApiError(errors, res.status)
  }
  return body as T
}

export class ApiError extends Error {
  errors: string[]
  status: number
  constructor(errors: string[], status: number) {
    super(errors.join('；'))
    this.errors = errors
    this.status = status
  }
}

export const api = {
  catalog: () => request<Catalog>('/catalog'),
  checkMenu: (kind: string, dish_ids: string[]) =>
    request<MenuCheck>('/menus/check', {
      method: 'POST',
      body: JSON.stringify({ kind, dish_ids }),
    }),
  banquets: (date?: string) =>
    request<BanquetSummary[]>(`/banquets${date ? `?date=${encodeURIComponent(date)}` : ''}`),
  banquet: (id: number) => request<Banquet>(`/banquets/${id}`),
  createBanquet: (payload: {
    host_name: string
    kind: 'wedding' | 'funeral'
    event_date: string
    address: string
    tables: number
    dish_ids: string[]
    tables_detail?: { table_no: number; restrictions: string[] }[]
  }) => request<Banquet>('/banquets', { method: 'POST', body: JSON.stringify(payload) }),
  updatePrep: (
    id: number,
    payload: { tables?: number; tables_detail?: { table_no: number; restrictions: string[] }[]; head_chef_note?: string },
  ) => request<Banquet>(`/banquets/${id}/prep`, { method: 'PATCH', body: JSON.stringify(payload) }),
  addExtraTables: (id: number, tables: number) =>
    request<Banquet>(`/banquets/${id}/extra-tables`, {
      method: 'POST',
      body: JSON.stringify({ tables }),
    }),
  serve: (id: number, table_no: number, dish_id: string, served_by: string) =>
    request<Banquet>(`/banquets/${id}/serve`, {
      method: 'POST',
      body: JSON.stringify({ table_no, dish_id, served_by }),
    }),
  advance: (id: number, table_no: number, served_by: string) =>
    request<Banquet>(`/banquets/${id}/advance`, {
      method: 'POST',
      body: JSON.stringify({ table_no, served_by }),
    }),
  unserve: (id: number, table_no: number, dish_id: string) =>
    request<Banquet>(`/banquets/${id}/serve/${table_no}/${dish_id}`, { method: 'DELETE' }),
  setStatus: (id: number, status: string) =>
    request<Banquet>(`/banquets/${id}/status`, {
      method: 'POST',
      body: JSON.stringify({ status }),
    }),
  schedule: (date: string) => request<Schedule>(`/schedule/${date}`),
}
