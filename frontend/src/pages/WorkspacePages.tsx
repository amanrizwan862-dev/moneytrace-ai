import {
  Activity, ArrowLeftRight, ArrowUpRight, BrainCircuit, CircleGauge, Database, Globe2, Pause, Play,
  ScanLine, Search, ShieldAlert, Users, Wallet,
} from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { lazy, Suspense, useState, type FormEvent } from 'react'
import { AnalysisPanel, detectionNames, ResultBars, TransactionsResult, VolumeTotals } from '../components/AnalysisResults'
import { useWorkspaceAnalytics } from '../hooks/useWorkspaceAnalytics'
import { LoadingSkeleton } from '../components/WorkspaceFeedback'
import DemoLauncher from '../components/DemoLauncher'
import AgentStages from '../components/AgentStages'
import MoneyFlowPreview from '../components/MoneyFlowPreview'
import CountryFlag from '../components/CountryFlag'
import { useAnalysis } from '../hooks/useAnalysis'
import { runPublicDemoAnalysis, type AnalysisSummary } from '../services/analysis'
import { AnalysisFeedback, RunAnalysisButton } from './DetectionPages'

const VolumeChart = lazy(() => import('../components/WorkspaceCharts').then(({ VolumeChart }) => ({ default: VolumeChart })))
const RiskChart = lazy(() => import('../components/WorkspaceCharts').then(({ RiskChart }) => ({ default: RiskChart })))
const FlaggedTrend = lazy(() => import('../components/WorkspaceCharts').then(({ FlaggedTrend }) => ({ default: FlaggedTrend })))

const compactNumber = new Intl.NumberFormat(undefined, { notation: 'compact', maximumFractionDigits: 1 })

function MetricSpark({ series, label }: { series: number[]; label: string }) {
  const recent = series.slice(-12)
  const max = Math.max(...recent)
  if (recent.length < 2 || max <= 0) return null
  const points = recent.map((value, index) => `${index / (recent.length - 1) * 100},${30 - value / max * 27}`).join(' ')
  return (
    <svg className="metric-spark" aria-hidden="true" viewBox="0 0 100 32" preserveAspectRatio="none">
      <title>{label}</title>
      <polygon points={`0,32 ${points} 100,32`} fill="currentColor" fillOpacity=".12" />
      <polyline points={points} stroke="currentColor" strokeWidth="1.4" vectorEffect="non-scaling-stroke" fill="none" />
    </svg>
  )
}

export function Dashboard({ publicDemo = false }: { publicDemo?: boolean }) {
  const state = useAnalysis()
  const navigate = useNavigate()
  const [ranking, setRanking] = useState<'countries' | 'accounts'>('countries')
  const [orbPaused, setOrbPaused] = useState(false)
  const [demoSummary, setDemoSummary] = useState<AnalysisSummary>()
  const [demoRunning, setDemoRunning] = useState(false)
  const [demoError, setDemoError] = useState('')

  async function runDemo() {
    setDemoRunning(true)
    setDemoError('')
    try {
      setDemoSummary(await runPublicDemoAnalysis())
    } catch (failure) {
      setDemoError(failure instanceof Error ? failure.message : 'The demo analysis failed.')
    } finally {
      setDemoRunning(false)
    }
  }

  function searchTransactions(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const query = String(new FormData(event.currentTarget).get('query') ?? '').trim()
    if (query) navigate('/transactions?' + new URLSearchParams({ query }))
  }
  const { selection, result, error } = state
  const summary = demoSummary ?? result?.summary
  const { data, loading, error: analyticsError } = useWorkspaceAnalytics(selection?.id, result?.run.id)
  const totals = Object.entries(summary?.volumes ?? {})
  const trend = data?.timeline ?? []
  const currency = Object.keys(data?.volumes ?? {})[0]
  const flagged = summary?.method_counts.hybrid
  const leadingPatterns = Object.entries(summary?.pattern_counts ?? {})
    .filter(([code]) => code !== 'high_connectivity')
    .sort(([nameA, countA], [nameB, countB]) => countB - countA || nameA.localeCompare(nameB))
    .slice(0, 3)
  const metrics = [
    { label: 'Total transactions', value: selection?.record_count, icon: ArrowLeftRight, tone: 'blue', caption: 'Imported records' },
    { label: 'Suspicious transactions', value: flagged, icon: ScanLine, tone: 'amber', caption: 'Hybrid detection', series: trend.map((point) => point.flagged), seriesLabel: 'Flagged transfers by period' },
    { label: 'Transaction volume', value: summary && (totals.length === 1 ? totals[0][0] + ' ' + compactNumber.format(Number(totals[0][1])) : totals.length + ' currencies'), icon: Wallet, tone: 'teal', caption: 'Across analyzed transfers', series: currency ? trend.map((point) => Number(point.volumes[currency] ?? 0)) : [], seriesLabel: 'Volume by period' + (currency ? ' in ' + currency : '') },
    { label: 'Accounts analyzed', value: summary?.graph.account_count, icon: Users, tone: 'blue', caption: 'Unique senders and receivers' },
    { label: 'High-risk accounts', value: summary?.high_risk_accounts, icon: ShieldAlert, tone: 'red', caption: 'Prioritized for review' },
  ]

  return (
    <div className="command-center">
      <div className="workspace-title command-title">
        <div><h1>AML Command Center</h1><p>Transaction monitoring, risk signals and active investigations</p></div>
        <form className="command-search" role="search" onSubmit={searchTransactions}>
          <input name="query" aria-label="Search transactions or accounts" placeholder="Search transactions, accounts…" maxLength={255} required />
          <button type="submit" aria-label="Search transactions"><Search size={15} aria-hidden="true" /></button>
        </form>
        <div className="analysis-actions">
          <Link className="workspace-action" to="/datasets"><Database size={14} /> Datasets</Link>
          <DemoLauncher onReady={state.reload} publicDemo={publicDemo} />
          {publicDemo
            ? <RunAnalysisButton busy={demoRunning} repeat onClick={() => void runDemo()} />
            : selection && <RunAnalysisButton busy={state.busy} repeat={Boolean(result)} onClick={() => void state.runAnalysis()} />}
        </div>
      </div>

      <section className="command-dataset" aria-label="Dataset status">
        <Database size={14} aria-hidden="true" />
        <strong>{selection?.filename ?? (error ? 'Dataset status unavailable' : selection === undefined ? 'Checking dataset selection' : 'No dataset selected')}</strong>
        {selection?.is_demo && <span className="demo-tag">Synthetic demo</span>}
        <span className={summary ? 'command-ready' : 'command-pending'}>{summary ? 'Analysis complete' : selection ? 'Ready for analysis' : 'Select or import a dataset'}</span>
      </section>
      <AnalysisFeedback state={state} />
      {demoError && <p className="dataset-feedback error" role="alert">{demoError}</p>}
      {demoRunning
        ? <p className="dataset-feedback" role="status">Analyzing synthetic transactions and building risk evidence.</p>
        : demoSummary && !demoError && <p className="dataset-feedback" role="status">
          Demo analysis complete. {demoSummary.total_transactions.toLocaleString()} transactions analyzed.
          {' '}{demoSummary.method_counts.hybrid.toLocaleString()} flagged for review.
        </p>}

      <section className="metric-row" aria-label="Key metrics">
        {metrics.map(({ label, value, icon: Icon, tone, caption, series, seriesLabel }) => (
          <article className={'metric-card metric-' + tone} key={label}>
            <div className="metric-label"><span className={`metric-icon tone-${tone}`}><Icon size={14} aria-hidden="true" /></span><h2>{label}</h2></div>
            <p>{value === undefined ? <><span aria-hidden="true">–</span><span className="sr-only">No data</span></> : value.toLocaleString()}</p>
            <small>{caption}</small>
            {series && seriesLabel && <MetricSpark series={series} label={seriesLabel} />}
          </article>
        ))}
      </section>

      <div className="command-grid command-summary">
        <MoneyFlowPreview key={result?.run.id ?? 'empty'} datasetId={result ? selection?.id : undefined} demo={selection?.is_demo} />
        <div className="command-signals">
          <Suspense fallback={<LoadingSkeleton label="Loading risk chart" chart />}>
            {summary ? <RiskChart label="Transaction risk distribution" values={summary.risk_distribution} /> :
              <AnalysisPanel title="Transaction risk distribution"><div className="panel-state"><CircleGauge size={20} /> Run analysis to see risk levels.</div></AnalysisPanel>}
            {data ? <FlaggedTrend data={data} /> :
              <AnalysisPanel title="Suspicious transaction trend"><div className="panel-state"><Activity size={20} /> {loading ? 'Loading trend…' : 'No results to chart.'}</div></AnalysisPanel>}
          </Suspense>
        </div>
        <section className="data-panel command-ranked">
          <div className="command-panel-head">
            <h2>{ranking === 'countries' ? <><Globe2 size={15} aria-hidden="true" /> Risk countries</> : 'Top account risk scores'}</h2>
            <select className="command-ranking-select" aria-label="Risk ranking" value={ranking}
              onChange={(event) => setRanking(event.target.value === 'accounts' ? 'accounts' : 'countries')}>
              <option value="countries">Countries</option><option value="accounts">Accounts</option>
            </select>
          </div>
          {ranking === 'countries' ? <>
            {data?.countries?.length ? <>
              <p className="command-country-caption">Ranked by flagged transfers {selection?.is_demo && <span className="demo-tag">Demo countries</span>}</p>
              <ul className="command-ranks command-countries">
                {data.countries.slice(0, 5).map((row) => <li className={row.flagged ? 'rank-medium' : 'rank-low'} key={row.country}>
                  <strong><CountryFlag country={row.country} /><span>{row.country}</span></strong>
                  <span>{row.flagged.toLocaleString()} flagged</span>
                  <progress max={row.transfers} value={row.flagged} aria-label={`${row.country}: ${row.flagged} flagged of ${row.transfers} transfers`} />
                </li>)}
              </ul>
              <p className="command-country-coverage">{data.country_coverage.toLocaleString()} of {data.count.toLocaleString()} transfers have country data</p>
            </> : <p className="dataset-muted">{loading ? 'Loading country risk.' :
              'Map sender or receiver country when importing a dataset to see country-level alerts.'}</p>}
          </> : <>
          {data?.top_accounts.length ? <ul className="command-ranks">
            {data.top_accounts.slice(0, 5).map((row) => {
              const tone = row.score >= (result?.config.high_threshold ?? 100) ? 'high' : row.score >= (result?.config.medium_threshold ?? 100) ? 'medium' : 'low'
              return <li className={'rank-' + tone} key={row.account}>
                <Link to={'/network?account=' + encodeURIComponent(row.account)} title={row.account}>{row.account}</Link>
                <span>{row.score}</span>
                <progress max={100} value={row.score} aria-label={row.account + ' risk score'} />
              </li>
            })}
          </ul> : <p className="dataset-muted">{loading ? 'Loading account scores…' : 'Account scores appear after analysis.'}</p>}
          <Link className="command-panel-footer" to="/accounts">View all accounts <ArrowUpRight size={12} /></Link>
          </>}
        </section>
      </div>

      <div className="command-grid command-monitoring">
        <section className="data-panel command-alerts">
          <div className="command-panel-head"><h2>Recent alerts</h2><Link to="/transactions?state=flagged&sort=latest">View all <ArrowUpRight size={13} /></Link></div>
          {selection && result ? <TransactionsResult key={result.run.id} id={selection.id} compact recentAlerts />
            : <p className="dataset-muted">No alerts available.</p>}
        </section>
        <section className="data-panel command-alerts">
          <div className="command-panel-head"><h2>Transaction monitoring</h2><Link to="/transactions">View all <ArrowUpRight size={13} /></Link></div>
          {selection && result ? <TransactionsResult key={result.run.id} id={selection.id} compact recent />
            : <p className="dataset-muted">No monitored transactions available.</p>}
        </section>
        <section className="data-panel command-agents command-intelligence">
          <div className="command-panel-head">
            <h2><BrainCircuit size={16} aria-hidden="true" /> AI Risk Intelligence</h2>
            <Link to="/investigations" aria-label="Open investigation center"><ArrowUpRight size={15} /></Link>
          </div>
          {summary ? <>
            <div className="command-intelligence-summary">
              <div>
                <strong>{(flagged ?? 0).toLocaleString()} transfers prioritized</strong>
                <span>{summary.high_risk_accounts.toLocaleString()} high-risk accounts</span>
              </div>
              <div className={`intelligence-orb${orbPaused ? ' orb-paused' : ''}`} aria-hidden="true">
                <span className="intelligence-orb-shell">
                  <i /><i /><i /><i /><i />
                </span>
                <span className="intelligence-orb-halo" />
              </div>
              <button type="button" className="intelligence-motion-button"
                aria-label={orbPaused ? 'Play intelligence animation' : 'Pause intelligence animation'}
                onClick={() => setOrbPaused((value) => !value)}>{orbPaused ? <Play size={11} /> : <Pause size={11} />}</button>
            </div>
            {leadingPatterns.length > 0 && <ul className="command-intelligence-patterns" aria-label="Leading detection signals">
              {leadingPatterns.map(([code, count]) =>
                <li key={code}><span>{detectionNames[code] ?? code}</span><strong>{count.toLocaleString()}</strong></li>)}
            </ul>}
            {summary.investigation_summary?.text && <details className="command-agent-disclosure">
              <summary>Analysis agent summary</summary><p>{summary.investigation_summary.text}</p>
            </details>}
          </> : <p className="dataset-muted">Run analysis to see agent findings and risk signals.</p>}
          <details className="command-agent-disclosure">
            <summary>Agent status</summary><AgentStages stages={state.agentStages} compact />
          </details>
          <Link className="command-panel-footer" to="/investigations">Open investigation <ArrowUpRight size={12} /></Link>
        </section>
      </div>
      {data && result && <div className="command-grid command-metrics">
        <Suspense fallback={<LoadingSkeleton label="Loading account risk" chart />}>
          <RiskChart label="Account risk distribution" values={data.accounts} />
        </Suspense>
        <div className="command-volume">
          <Suspense fallback={<LoadingSkeleton label="Loading volume chart" chart />}><VolumeChart data={data} /></Suspense>
        </div>
        <AnalysisPanel title="Detection methods">
          <ResultBars values={data.methods} total={data.count} />
        </AnalysisPanel>
        <AnalysisPanel title="Volume by currency"><VolumeTotals result={result} /></AnalysisPanel>
      </div>}
      {analyticsError && <p className="dataset-feedback error" role="alert">{analyticsError}</p>}
    </div>
  )
}
