import type { Evaluation, ScoredTransaction } from './analysis'
import type { CaseSubject, ProviderStatus } from './agents'

export interface DateRange { from_date?: string; to_date?: string }
export interface NetworkFilters extends DateRange { min_amount?: string; account?: string; flagged_only?: string }
export interface NetworkData {
  nodes: { id: string; score: number | null; band: string | null }[]
  edges: ScoredTransaction[]
  paths: { code: string; accounts: string[]; transaction_ids: number[] }[]
  truncated: boolean
}
export interface AnalyticsData {
  count: number
  country_coverage: number
  countries: { country: string; transfers: number; flagged: number }[]
  risk: Record<string, number>
  methods: Record<string, number>
  accounts: Record<string, number>
  patterns: Record<string, number>
  types: Record<string, number>
  volumes: Record<string, string>
  timeline: { period: string; flagged: number; volumes: Record<string, string> }[]
  top_accounts: { account: string; score: number }[]
  network: { accounts: number; transfers: number; connected_groups: number; cyclic_groups: number }
  evaluation: Evaluation
}
export interface Report {
  id: string
  dataset_id: string
  title: string
  kind: string
  format: 'pdf' | 'csv'
  created_at_ms: number
}
export interface Settings {
  profile: { name: string; email: string; role: string }
  provider: ProviderStatus
  selected_id: string | null
  detection: Record<string, number>
}

export function queryString(filters: object) {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(filters)) {
    if (value !== '' && value !== null && value !== undefined) params.set(key, String(value))
  }
  const encoded = params.toString()
  return encoded ? '?' + encoded : ''
}

async function workspaceResponse(path: string, method = 'GET', payload?: object): Promise<Response> {
  const response = await fetch('/api' + path, {
    method, credentials: 'same-origin', cache: 'no-store',
    headers: payload ? { 'Content-Type': 'application/json' } : undefined,
    body: payload ? JSON.stringify(payload) : undefined,
  }).catch(() => { throw new Error('The MoneyTrace AI backend is unreachable.') })
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    const detail = body?.detail
    throw new Error(typeof detail === 'string' ? detail : Array.isArray(detail) && detail[0]?.msg
      ? detail[0].msg : 'The workspace request failed.')
  }
  return response
}

async function request<T>(path: string, method = 'GET', payload?: object): Promise<T> {
  return (await workspaceResponse(path, method, payload)).json()
}

export const getNetwork = (dataset: string, filters: NetworkFilters) =>
  request<NetworkData>('/network/' + dataset + queryString(filters))
export const getAnalytics = (dataset: string, filters: DateRange = {}) =>
  request<AnalyticsData>('/analytics/' + dataset + queryString(filters))
export const listReports = (dataset: string) => request<Report[]>('/reports' + queryString({ dataset_id: dataset }))
export const generateReport = (dataset_id: string, kind: string, format: Report['format'], case_id?: string) =>
  request<Report>('/reports/generate', 'POST', { dataset_id, kind, format, case_id })
export const generatePublicDemoReport = async (
  dataset_id: string, kind: string, format: Report['format'], case_id?: string, case_subject?: CaseSubject,
) => (await workspaceResponse('/public-demo/reports', 'POST', {
  dataset_id, kind, format, ...(case_subject ? { case_subject } : { case_id }),
})).blob()
export const reportDownload = (id: string) => '/api/reports/' + encodeURIComponent(id) + '/download'
export const loadSettings = () => request<Settings>('/settings')
export const saveDetection = (detection: Settings['detection']) =>
  request<Settings['detection']>('/settings/detection', 'PUT', detection)
