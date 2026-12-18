export interface AnalysisRun {
  id: string
  status: 'queued' | 'running' | 'completed' | 'failed'
  started_at_ms: number
  finished_at_ms: number | null
  failure: string | null
}

export interface EvaluationMetrics {
  confusion_matrix: [[number, number], [number, number]]
  accuracy: number
  precision: number
  recall: number
  f1: number
  false_positive_rate: number
  false_negative_rate: number
}

interface ReviewRankingMetrics {
  average_precision: number
  true_positives: number
  false_positives: number
  precision: number
  recall: number
}

interface AIReviewEvaluation {
  enabled: boolean
  reason: string | null
  budget?: number
  labeled?: number
  positives?: number
  baseline?: ReviewRankingMetrics
  candidate?: ReviewRankingMetrics
}

export type Evaluation =
  | { available: false; reason: string }
  | {
    available: true
    training_rows: number
    holdout_rows: number
    labeled_holdout_rows: number
    cutoff: string
    methods: Record<string, EvaluationMetrics>
    models: Record<string, string>
    ai_review?: AIReviewEvaluation
  }

export interface AnalysisSummary {
  investigation_summary?: { source: string; text: string }
  total_transactions: number
  volumes: Record<string, string>
  risk_distribution: Record<string, number>
  method_counts: Record<string, number>
  pattern_counts: Record<string, number>
  graph: { account_count: number; edge_count: number; weak_components: number; cyclic_components: number }
  high_risk_accounts: number
  isolation_forest: { available: boolean; minimum_rows: number }
  evaluation: Evaluation
}

export interface AnalysisResult {
  run: AnalysisRun
  summary: AnalysisSummary
  config: { medium_threshold: number; high_threshold: number }
}

interface Evidence {
  code: string
  method: 'ml' | 'graph' | 'rules'
  family: string
  strength: number
  accounts: string[]
  transaction_ids: number[]
  start: string
  end: string
  explanation: string
}

export interface ScoredTransaction {
  id: number
  source_row: number
  transaction_id: string | null
  timestamp: string
  sender: string
  receiver: string
  amount: string
  currency: string | null
  transaction_type: string | null
  risk_score: number | null
  risk_band: string | null
  anomaly_score: number | null
  ai_priority?: number | null
  flagged: boolean
  evidence: Evidence[]
  components: Record<string, number>
}

export interface ScoredAccount {
  account_identifier: string
  score: number
  category: string
  transaction_count: number
  flagged_count: number
  volumes: { currency: string; incoming: string; outgoing: string; average: string }[]
}

export interface AccountRiskDetail {
  account: string
  score: number
  category: string
  medium_threshold: number
  high_threshold: number
  specific_evidence_required: boolean
  capped: boolean
  transfer: ScoredTransaction
}

export interface ResultsPage<T> {
  items: T[]
  total: number
}

async function requestPath<T>(path: string, method = 'GET'): Promise<T> {
  const response = await fetch(path, { method, credentials: 'same-origin', cache: 'no-store' })
    .catch(() => { throw new Error('The analysis server is unreachable.') })
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new Error(typeof body?.detail === 'string' ? body.detail : 'The analysis request failed.')
  }
  return response.json()
}

function request<T>(id: string, path: string, method = 'GET'): Promise<T> {
  return requestPath<T>('/api/analysis/' + id + path, method)
}

export const runPublicDemoAnalysis = () => requestPath<AnalysisSummary>('/api/public-demo/run', 'POST')
export const startAnalysis = (id: string) => request<AnalysisRun>(id, '/run', 'POST')
export const getAnalysisStatus = (id: string) => request<AnalysisRun | null>(id, '/status')
export const getAnalysisResult = (id: string) => request<AnalysisResult | null>(id, '/results')
export type ExplorerFilters = Record<string, string>

function filterQuery(options: Record<string, string | number | boolean>) {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(options)) {
    if (value !== '') params.set(key, String(value))
  }
  return params.toString()
}

export const getScoredTransactions = (id: string, offset: number, flagged: boolean, limit = 10, filters: ExplorerFilters = {}) =>
  request<ResultsPage<ScoredTransaction>>(id, '/transactions?' + filterQuery({ ...filters, offset, flagged, limit }))
export const getAccountRiskDetail = (id: string, account: string) =>
  request<AccountRiskDetail>(id, '/account-risk?' + filterQuery({ account }))
export const getScoredAccounts = (id: string, offset: number, limit = 10, filters: ExplorerFilters = {}) =>
  request<ResultsPage<ScoredAccount>>(id, '/accounts?' + filterQuery({ ...filters, offset, limit }))
