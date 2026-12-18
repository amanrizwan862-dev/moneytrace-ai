import { useEffect, useState, type FormEvent } from 'react'
import { ArrowRight, CircleHelp, FileSearch, Network, ShieldAlert } from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import AgentStages from '../components/AgentStages'
import { AnalysisPanel, detectionNames } from '../components/AnalysisResults'
import { useAnalysis } from '../hooks/useAnalysis'
import {
  askCase, askDemoCase, getCase, getDemoCase, getProviderStatus, listCases, listDemoCases,
  openCase, openDemoCase, setCaseStatus, setDemoCaseStatus,
  type CaseAnswer, type CaseItem, type InvestigationCase, type ProviderStatus,
} from '../services/agents'
import { getScoredAccounts, getScoredTransactions, type ScoredAccount, type ScoredTransaction } from '../services/analysis'
import { AnalysisFeedback, RunAnalysisButton } from './DetectionPages'

const suggestions = ['Why was this flagged?', 'Which accounts are connected?', 'Summarize the movement of funds.']

function CaseDetail({ current, busy, onStatus, onQuestion }: {
  current: InvestigationCase
  busy: boolean
  onStatus: () => void
  onQuestion: (text: string) => Promise<CaseAnswer>
}) {
  const [question, setQuestion] = useState('')
  const [reply, setReply] = useState<CaseAnswer | null>(null)
  const [failure, setFailure] = useState('')
  const [asking, setAsking] = useState(false)
  const { focus, evidence, connected_accounts, transactions } = current.findings

  async function ask(text: string) {
    setAsking(true)
    setQuestion(text)
    setReply(null)
    setFailure('')
    try {
      setReply(await onQuestion(text))
    } catch (cause) {
      setFailure(cause instanceof Error ? cause.message : 'The question could not be answered.')
    } finally {
      setAsking(false)
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (question.trim().length >= 3) void ask(question.trim())
  }

  return (
    <div className="investigation-content">
      <section className="data-panel case-summary">
        <header>
          <div>
            <h2>{current.title}</h2>
            <p className="dataset-muted">Created {new Date(current.created_at_ms).toLocaleString()} · {current.status}</p>
          </div>
          <button className="workspace-action" disabled={busy} onClick={onStatus}>
            {current.status === 'open' ? 'Mark reviewed' : 'Reopen case'}
          </button>
        </header>
        <span className={`risk-pill risk-${focus.risk_band}`}><ShieldAlert size={14} aria-hidden="true" /> {focus.risk_score}/100 · {focus.risk_band}</span>
        <p>{current.report.summary}</p>
        {current.report.interpretations.length > 0 && (
          <div className="case-interpretation">
            <h3>{current.report.source === 'gemini' ? 'Gemini-assisted review guidance' : 'Evidence-based review guidance'}</h3>
            <ul>
              {current.report.interpretations.map((item) => (
                <li key={item.evidence_id}><strong>{item.evidence_id}</strong> {item.text}</li>
              ))}
            </ul>
          </div>
        )}
      </section>

      <AnalysisPanel title="Findings and evidence">
        {evidence.length === 0 ? <p className="dataset-muted">No detection findings in this case.</p> : (
          <ol className="case-evidence">
            {evidence.map((item) => (
              <li key={item.id}>
                <h3><span>{item.id}</span>{detectionNames[item.code] ?? item.code}</h3>
                <p>{item.explanation}</p>
                <p className="dataset-muted">
                  {item.accounts.join(' → ')} · Record IDs {item.transaction_ids.join(', ')}
                </p>
              </li>
            ))}
          </ol>
        )}
      </AnalysisPanel>
      <AnalysisPanel title="Connected accounts and transfers">
        <div className="case-connections">
          <Network size={17} aria-hidden="true" />
          <p>{connected_accounts.length ? connected_accounts.join(', ') : 'No connected accounts in this case.'}</p>
        </div>
        {transactions.length > 0 && (
          <div className="dataset-table-wrap">
            <table className="dataset-table">
              <thead><tr><th scope="col">Reference</th><th scope="col">Transfer</th><th scope="col">Amount</th><th scope="col">Risk</th></tr></thead>
              <tbody>{transactions.map((row) => (
                <tr key={row.record_id}>
                  <td>{row.reference} <small>#{row.record_id}</small></td>
                  <td>{row.sender} → {row.receiver}</td>
                  <td>{row.amount} {row.currency}</td>
                  <td>{row.risk_score}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        )}
      </AnalysisPanel>
      <AnalysisPanel title="Ask about this case">
        <div className="case-suggestions">
          {suggestions.map((text) => (
            <button type="button" className="workspace-action" key={text} disabled={asking} onClick={() => void ask(text)}>
              <CircleHelp size={14} aria-hidden="true" /> {text}
            </button>
          ))}
        </div>
        <form onSubmit={submit} className="case-question">
          <label htmlFor="case-question">Question about saved evidence</label>
          <input id="case-question" value={question} maxLength={350} onChange={(event) => setQuestion(event.target.value)} />
          <button type="submit" className="workspace-action primary" disabled={asking || question.trim().length < 3}>Ask question</button>
        </form>
        {asking && <p className="dataset-muted" role="status">Reviewing the case evidence…</p>}
        {failure && <p className="error" role="alert">{failure}</p>}
        {reply && (
          <div className="case-answer" aria-label="Case answer" role="status">
            <p>{reply.text}</p>
            {!!reply.evidence_ids.length && <small>Evidence {reply.evidence_ids.join(', ')}</small>}
          </div>
        )}
      </AnalysisPanel>
    </div>
  )
}

export default function InvestigationPage({ publicDemo = false }: { publicDemo?: boolean }) {
  const state = useAnalysis(publicDemo)
  const [params] = useSearchParams()
  const directTarget = params.get('target') ?? ''
  const directKind = params.get('kind') === 'account' ? 'account' : 'transaction'
  const datasetId = state.selection?.id
  const completedRunId = state.result?.run.id
  const [transactions, setTransactions] = useState<ScoredTransaction[]>([])
  const [accounts, setAccounts] = useState<ScoredAccount[]>([])
  const [provider, setProvider] = useState<ProviderStatus | null>(null)
  const [cases, setCases] = useState<CaseItem[]>([])
  const [current, setCurrent] = useState<InvestigationCase | null>(null)
  const [targetType, setTargetType] = useState<CaseItem['target_type']>(directKind)
  const [target, setTarget] = useState(directTarget)
  const [useGemini, setUseGemini] = useState(false)
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!datasetId || !completedRunId) return
    let active = true
    setLoading(true)
    setError('')
    Promise.all([
      getScoredTransactions(datasetId, 0, false, 100), getScoredAccounts(datasetId, 0, 100),
      (publicDemo ? listDemoCases : listCases)(datasetId), getProviderStatus(),
    ]).then(async ([transactionPage, accountPage, caseList, providerStatus]) => {
      if (!active) return
      setTransactions(transactionPage.items)
      setAccounts(accountPage.items)
      setCases(caseList)
      setProvider(providerStatus)
      if (publicDemo && caseList.length) {
        const demoCase = await getDemoCase(datasetId, caseList[0].id)
        if (active) setCurrent(demoCase)
      }
    }).catch((cause: Error) => { if (active) setError(cause.message) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [datasetId, completedRunId, publicDemo])

  async function perform(operation: () => Promise<void>) {
    setBusy(true)
    setError('')
    try {
      await operation()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not update the case.')
    } finally {
      setBusy(false)
    }
  }

  function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!datasetId || !target) return
    void perform(async () => {
      const created = publicDemo
        ? await openDemoCase(datasetId, targetType, target)
        : await openCase(datasetId, targetType, target, useGemini)
      setCases((previous) => [created, ...previous])
      setCurrent(created)
    })
  }

  return (
    <>
      <div className="workspace-title">
        <div><h1>Investigation Center</h1><p>{publicDemo ? 'Open a synthetic transaction or account case. Your cases are saved in this browser tab.' : 'Review agent findings and open a case from the selected dataset.'}</p></div>
        {datasetId
          ? <RunAnalysisButton busy={state.busy} repeat={Boolean(state.result)} onClick={() => void state.runAnalysis()} />
          : <Link className="workspace-action" to="/datasets">Datasets</Link>}
      </div>
      {state.selection?.is_demo && <p className="dataset-feedback"><span className="demo-tag">Synthetic demo</span> Fictional sample transactions</p>}
      <AnalysisFeedback state={state} />
      {error && <p className="error dataset-feedback" role="alert">{error}</p>}
      <div className="investigation-grid">
        <aside className="investigation-tools" aria-label="Investigation controls">
          <AnalysisPanel title="Agent execution">
            <AgentStages stages={state.agentStages} />
          </AnalysisPanel>
          {datasetId && completedRunId && (
            <AnalysisPanel title="Open a case">
              <form className="investigation-form" onSubmit={create}>
                <label htmlFor="case-target-type">Subject type</label>
                <select id="case-target-type" value={targetType} onChange={(event) => {
                  setTargetType(event.target.value === 'account' ? 'account' : 'transaction')
                  setTarget('')
                }}>
                  <option value="transaction">Transaction</option>
                  <option value="account">Account</option>
                </select>
                <label htmlFor="case-target">Subject</label>
                <select id="case-target" value={target} disabled={loading} onChange={(event) => setTarget(event.target.value)}>
                  <option value="">Choose {targetType}</option>
                  {directTarget && targetType === directKind && !(targetType === 'account'
                    ? accounts.some((item) => item.account_identifier === directTarget)
                    : transactions.some((item) => String(item.id) === directTarget))
                    && <option value={directTarget}>Selected subject {directTarget}</option>}
                  {targetType === 'transaction'
                    ? transactions.map((item) => <option key={item.id} value={item.id}>
                        {item.transaction_id ?? `Row ${item.source_row}`} · {item.risk_score}/100
                      </option>)
                    : accounts.map((item) => <option key={item.account_identifier} value={item.account_identifier}>
                        {item.account_identifier} · {item.score}/100
                      </option>)}
                </select>
                {provider?.available ? (
                  <label className="checkbox">
                    <input type="checkbox" checked={useGemini} onChange={(event) => setUseGemini(event.target.checked)} />
                    Use Gemini to prioritize anonymized evidence types
                  </label>
                ) : <p className="dataset-muted">Local evidence summaries enabled.</p>}
                <button className="workspace-action primary" disabled={!target || busy || loading} type="submit">
                  <FileSearch size={16} aria-hidden="true" /> Start investigation
                </button>
              </form>
            </AnalysisPanel>
          )}
          <AnalysisPanel title="Case queue">
            {cases.length === 0
              ? <p className="dataset-muted">No saved cases.</p>
              : <ul className="case-list">
                  {cases.map((item) => (
                    <li key={item.id}>
                      <button className="workspace-action" disabled={busy} aria-pressed={current?.id === item.id}
                        onClick={() => datasetId && void perform(async () =>
                          setCurrent(await (publicDemo ? getDemoCase : getCase)(datasetId, item.id)))}>
                        <span>{item.title}<small>{item.status}</small></span>
                        <ArrowRight size={14} aria-hidden="true" />
                      </button>
                    </li>
                  ))}
                </ul>}
          </AnalysisPanel>
        </aside>
        {current && datasetId ? (
          <CaseDetail key={current.id} current={current} busy={busy}
            onStatus={() => void perform(async () => {
              const status = current.status === 'open' ? 'reviewed' : 'open'
              const updated = publicDemo
                ? setDemoCaseStatus(datasetId, current, status)
                : await setCaseStatus(datasetId, current.id, status)
              setCurrent(updated)
              setCases((items) => items.map((item) => item.id === updated.id ? updated : item))
            })}
            onQuestion={(text) => (publicDemo ? askDemoCase : askCase)(datasetId, current.id, text)}
          />
        ) : (
          <div className="investigation-empty">
            <FileSearch size={33} aria-hidden="true" />
            <h2>{completedRunId ? 'Choose a case to review' : 'Analysis results required'}</h2>
            <p>{completedRunId ? 'Open a saved case or start an investigation from a scored subject.' : 'Select a dataset and complete analysis to open a case.'}</p>
          </div>
        )}
      </div>
    </>
  )
}
