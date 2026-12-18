import { Play } from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import { AccountsResult, AnalysisPanel, ResultBars, TransactionsResult } from '../components/AnalysisResults'
import { useAnalysis } from '../hooks/useAnalysis'
import type { ReactNode } from 'react'

export function RunAnalysisButton({ busy, repeat, onClick }: { busy: boolean; repeat: boolean; onClick: () => void }) {
  return (
    <button type="button" className="workspace-action primary" disabled={busy} onClick={onClick}>
      <Play size={15} aria-hidden="true" />{busy ? 'Analyzing…' : repeat ? 'Run analysis again' : 'Run analysis'}
    </button>
  )
}

export function AnalysisFeedback({ state }: { state: ReturnType<typeof useAnalysis> }) {
  const demo = state.demoSummary
  return (
    <>
      {demo && !state.busy && !state.error && <p className="dataset-feedback" role="status">
        Demo analysis complete. {demo.total_transactions.toLocaleString()} transactions analyzed.
        {' '}{demo.method_counts.hybrid.toLocaleString()} flagged for review.
      </p>}
      {state.error && <p className="dataset-feedback error" role="alert">{state.error}</p>}
      {state.busy && <p className="dataset-feedback" role="status">
        {state.run?.status === 'queued' ? 'Analysis queued.' : 'Analyzing transactions and building risk evidence.'}
      </p>}
      {state.run?.status === 'failed' && <p className="dataset-feedback error" role="alert">{state.run.failure}</p>}
      {state.result && !state.result.summary.isolation_forest.available && (
        <p className="dataset-feedback">
          Isolation Forest needs at least {state.result.summary.isolation_forest.minimum_rows} transactions.
          Graph and rule results are available.
        </p>
      )}
    </>
  )
}

const titles = {
  transactions: ['Transaction Explorer', 'Inspect scored transactions and their detection evidence.'],
  accounts: ['Suspicious Accounts', 'Review prioritized accounts and the evidence behind their risk ratings.'],
  patterns: ['Suspicious Pattern Detection', 'Review flagged behavior and graph patterns from the selected dataset.'],
} as const

export default function DetectionPage({ kind, publicDemo = false }: { kind: keyof typeof titles; publicDemo?: boolean }) {
  const state = useAnalysis(publicDemo)
  const [searchParams] = useSearchParams()
  const query = (searchParams.get('query') ?? '').slice(0, 255)
  const recentAlerts = searchParams.get('state') === 'flagged' && searchParams.get('sort') === 'latest'
  const [title, description] = titles[kind]
  const { selection, result } = state
  let content: ReactNode
  if (selection && result) {
    const { summary } = result
    const aiPriorityAvailable = summary.evaluation.available && summary.evaluation.ai_review?.enabled
    if (kind === 'transactions') {
      content = <AnalysisPanel title="Scored transactions"><TransactionsResult key={result.run.id + query + recentAlerts} id={selection.id} initialQuery={query} recentAlerts={recentAlerts} aiPriorityAvailable={aiPriorityAvailable} /></AnalysisPanel>
    } else if (kind === 'accounts') {
      content = <AnalysisPanel title="Ranked accounts"><AccountsResult key={result.run.id} id={selection.id} /></AnalysisPanel>
    } else if (kind === 'patterns') {
      content = (
        <>
          <AnalysisPanel title="Pattern counts">
            {Object.keys(summary.pattern_counts).length
              ? <ResultBars values={summary.pattern_counts} total={summary.total_transactions} />
              : <p className="dataset-muted">No graph or rule patterns were found.</p>}
          </AnalysisPanel>
          <div className="secondary-panels">
            <AnalysisPanel title="Transaction evidence"><TransactionsResult key={result.run.id} id={selection.id} /></AnalysisPanel>
          </div>
        </>
      )
    }
  } else {
    content = (
      <AnalysisPanel title="Analysis results">
        <p className="dataset-muted">
          {selection ? `Run analysis for ${selection.filename} to see results here.` : 'Select an imported dataset to see results here.'}
        </p>
      </AnalysisPanel>
    )
  }

  return (
    <>
      <div className="workspace-title">
        <div><h1>{title}</h1><p>{description}</p></div>
        {selection
          ? <RunAnalysisButton busy={state.busy} repeat={Boolean(result)} onClick={() => void state.runAnalysis()} />
          : <Link className="workspace-action" to="/datasets">Datasets</Link>}
      </div>
      <AnalysisFeedback state={state} />
      {content}
    </>
  )
}
