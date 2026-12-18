import type { AnalysisRun } from './analysis'

export interface AgentStage {
  code: string
  label: string
  status: 'queued' | 'running' | 'completed' | 'failed' | 'skipped'
  started_at_ms: number | null
  finished_at_ms: number | null
  result: Record<string, unknown> | null
  failure: string | null
}

export interface AgentTimeline {
  run: AnalysisRun | null
  stages: AgentStage[]
}

export interface ProviderStatus {
  provider: string
  configured: boolean
  available: boolean
}

export interface CaseItem {
  id: string
  run_id: string
  title: string
  target_type: 'transaction' | 'account'
  status: 'open' | 'reviewed'
  created_at_ms: number
}

export interface InvestigationCase extends CaseItem {
  findings: {
    focus: { kind: string; risk_score: number; risk_band: string; transaction_count: number }
    connected_accounts: string[]
    transactions: {
      record_id: number; reference: string; timestamp: string; sender: string; receiver: string;
      amount: string; currency: string | null; risk_score: number;
    }[]
    evidence: {
      id: string; code: string; method: string; strength: number; accounts: string[];
      transaction_ids: number[]; start: string; end: string; explanation: string;
    }[]
  }
  report: {
    summary: string
    interpretations: { evidence_id: string; text: string }[]
    source: 'local_template' | 'gemini'
  }
}

export interface CaseAnswer {
  text: string
  evidence_ids: string[]
  source: 'case_evidence'
}

async function apiRequest<T>(path: string, method = 'GET', payload?: object): Promise<T> {
  const response = await fetch(path, {
    method,
    credentials: 'same-origin',
    cache: 'no-store',
    headers: payload ? { 'Content-Type': 'application/json' } : undefined,
    body: payload ? JSON.stringify(payload) : undefined,
  }).catch(() => { throw new Error('The investigation server is unreachable.') })
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new Error(typeof body?.detail === 'string' ? body.detail : 'The investigation request failed.')
  }
  return response.json()
}

function request<T>(path: string, method = 'GET', payload?: object) {
  return apiRequest<T>('/api/agents' + path, method, payload)
}

export const getAgentTimeline = (dataset: string) => request<AgentTimeline>(`/${dataset}/status`)
export const getProviderStatus = () => request<ProviderStatus>('/provider')
export const listCases = (dataset: string) => request<CaseItem[]>(`/${dataset}/cases`)
export const getCase = (dataset: string, id: string) => request<InvestigationCase>(`/${dataset}/cases/${id}`)
export const openCase = (dataset: string, target_type: CaseItem['target_type'], target: string, use_gemini: boolean) =>
  request<InvestigationCase>(`/${dataset}/investigate`, 'POST', { target_type, target, use_gemini })
export const setCaseStatus = (dataset: string, id: string, status: CaseItem['status']) =>
  request<InvestigationCase>(`/${dataset}/cases/${id}`, 'PATCH', { status })
export const askCase = (dataset: string, id: string, question: string) =>
  request<CaseAnswer>(`/${dataset}/cases/${id}/question`, 'POST', { question })

export interface CaseSubject {
  target_type: CaseItem['target_type']
  target: string
}

interface StoredDemoCase {
  item: InvestigationCase
  subject?: CaseSubject
}

const demoCasesKey = (dataset: string) => 'moneytrace.demo.cases.' + dataset

function storedDemoCases(dataset: string): StoredDemoCase[] {
  try {
    const saved: unknown = JSON.parse(sessionStorage.getItem(demoCasesKey(dataset)) ?? '[]')
    return Array.isArray(saved) ? saved : []
  } catch {
    return []
  }
}

function saveDemoCase(dataset: string, item: InvestigationCase, subject?: CaseSubject) {
  const others = storedDemoCases(dataset).filter((record) => record.item.id !== item.id)
  sessionStorage.setItem(demoCasesKey(dataset), JSON.stringify([{ item, subject }, ...others].slice(0, 100)))
}

export async function listDemoCases(dataset: string): Promise<CaseItem[]> {
  const bundled = await listCases(dataset)
  const saved = new Map(storedDemoCases(dataset).map(({ item }) => [item.id, item]))
  return [...saved.values(), ...bundled.filter(({ id }) => !saved.has(id))]
}

export async function getDemoCase(dataset: string, id: string) {
  return storedDemoCases(dataset).find(({ item }) => item.id === id)?.item ?? await getCase(dataset, id)
}

export function demoCaseSubject(dataset: string, id: string) {
  return storedDemoCases(dataset).find(({ item }) => item.id === id)?.subject
}

export async function openDemoCase(dataset: string, target_type: CaseItem['target_type'], target: string) {
  const subject = { target_type, target }
  const item = await apiRequest<InvestigationCase>('/api/public-demo/cases', 'POST', { dataset_id: dataset, ...subject })
  saveDemoCase(dataset, item, subject)
  return item
}

export function setDemoCaseStatus(dataset: string, current: InvestigationCase, status: CaseItem['status']) {
  const updated = { ...current, status }
  saveDemoCase(dataset, updated, demoCaseSubject(dataset, current.id))
  return updated
}

export function askDemoCase(dataset: string, id: string, question: string) {
  const subject = demoCaseSubject(dataset, id)
  return apiRequest<CaseAnswer>('/api/public-demo/cases/question', 'POST', {
    dataset_id: dataset, question, ...(subject ? { case_subject: subject } : { case_id: id }),
  })
}
