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

async function request<T>(path: string, method = 'GET', payload?: object): Promise<T> {
  const response = await fetch('/api/agents' + path, {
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
