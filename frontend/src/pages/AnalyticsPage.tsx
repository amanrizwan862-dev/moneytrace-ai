import { LoadingSkeleton } from '../components/WorkspaceFeedback'
import { useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { AnalysisPanel, EvaluationResults, ResultBars } from '../components/AnalysisResults'
import { DashboardCharts, RiskChart } from '../components/WorkspaceCharts'
import { useWorkspaceAnalytics } from '../hooks/useWorkspaceAnalytics'
import { getAnalysisResult } from '../services/analysis'
import { listDatasets, type Dataset } from '../services/datasets'
import type { DateRange } from '../services/workspace'

export default function AnalyticsPage() {
  const [items, setItems] = useState<Dataset[]>([])
  const [id, setId] = useState('')
  const [runId, setRunId] = useState<string | null>()
  const [error, setError] = useState('')
  const [filters, setFilters] = useState<DateRange>({})
  const { data, loading, error: metricsError } = useWorkspaceAnalytics(id, runId ?? undefined, filters)

  useEffect(() => {
    let active = true
    listDatasets().then(({ items, selected_id }) => {
      if (active) {
        const ready = items.filter((item) => item.status === 'ready')
        setItems(ready)
        setId(selected_id ?? ready[0]?.id ?? '')
      }
    }).catch((failure: Error) => { if (active) setError(failure.message) })
    return () => { active = false }
  }, [])

  useEffect(() => {
    if (!id) return
    let active = true
    getAnalysisResult(id).then((result) => {
      if (active) setRunId(result?.run.id ?? null)
    }).catch((failure: Error) => { if (active) setError(failure.message) })
    return () => { active = false }
  }, [id])

  function apply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setFilters({ from_date: String(form.get('from_date') ?? ''), to_date: String(form.get('to_date') ?? '') })
  }

  return (
    <>
      <div className="workspace-title"><div><h1>Risk Analytics</h1><p>Compare transaction risk, volume and detection methods.</p></div></div>
      {items.length > 0 ? (
        <form className="workspace-filters" onSubmit={apply}>
          <label>Dataset<select value={id} onChange={(event) => { setRunId(undefined); setError(''); setId(event.target.value) }}>
            {items.map((item) => <option value={item.id} key={item.id}>{item.filename}{item.is_demo ? ' · Synthetic demo' : ''}</option>)}
          </select></label>
          <label>From date<input type="date" name="from_date" /></label>
          <label>To date<input type="date" name="to_date" /></label>
          <button className="workspace-action primary">Apply date range</button>
        </form>
      ) : <Link className="workspace-action" to="/datasets">Datasets</Link>}
      {(error || metricsError) && <p className="dataset-feedback error" role="alert">{error || metricsError}</p>}
      {loading && <LoadingSkeleton label="Loading analytics" chart />}
      {runId === null && <p className="dataset-feedback">Run analysis for this dataset to view its results.</p>}
      {data && runId && (
        <>
          <div className="analytics-summary" aria-label="Selected range totals">
            <div><span>Transactions</span><strong>{data.count.toLocaleString()}</strong></div>
            <div><span>Flagged</span><strong>{(data.methods.hybrid ?? 0).toLocaleString()}</strong></div>
            <div><span>Accounts</span><strong>{data.network.accounts.toLocaleString()}</strong></div>
            <div><span>Connected groups</span><strong>{data.network.connected_groups.toLocaleString()}</strong></div>
          </div>
          <DashboardCharts data={data} includeRisk />
          <div className="analytics-panels analytics-support">
            <RiskChart label="Account risk distribution" values={data.accounts} />
            <AnalysisPanel title="Most frequent patterns">
              {Object.keys(data.patterns).length ? <ResultBars values={data.patterns} total={data.count} />
                : <p className="dataset-muted">No patterns in the selected range.</p>}
            </AnalysisPanel>
            <AnalysisPanel title="Network statistics"><dl className="analysis-volume">
              <dt>Accounts</dt><dd>{data.network.accounts}</dd>
              <dt>Transfers</dt><dd>{data.network.transfers}</dd>
              <dt>Connected groups</dt><dd>{data.network.connected_groups}</dd>
              <dt>Cyclic groups</dt><dd>{data.network.cyclic_groups}</dd>
            </dl></AnalysisPanel>
          </div>
          <div className="secondary-panels">
            <AnalysisPanel title="Model evaluation">
              <p className="dataset-muted">Evaluation uses the full saved run's chronological holdout.</p>
              <EvaluationResults evaluation={data.evaluation} />
            </AnalysisPanel>
          </div>
        </>
      )}
    </>
  )
}
