import DetailDrawer from './DetailDrawer'
import { LoadingSkeleton } from './WorkspaceFeedback'
import { Fragment, useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import {
  getAccountRiskDetail, getScoredAccounts, getScoredTransactions, type AccountRiskDetail,
  type AnalysisResult, type Evaluation, type ExplorerFilters, type ScoredTransaction,
} from '../services/analysis'

export const detectionNames: Record<string, string> = {
  rules: 'Rules', isolation_forest: 'Isolation Forest', graph: 'Graph', hybrid: 'Hybrid', random_forest: 'Random Forest',
  circular_flow: 'Circular flow', rapid_movement: 'Rapid movement', possible_structuring: 'Possible structuring',
  transaction_burst: 'Transaction burst', unusual_amount: 'Unusual amount', high_connectivity: 'High connectivity',
}

export function AnalysisPanel({ title, children }: { title: string; children: ReactNode }) {
  return <section className="data-panel"><h2>{title}</h2>{children}</section>
}

export function ResultBars({ values, total, labels = detectionNames }: {
  values: Record<string, number>; total: number; labels?: Record<string, string>
}) {
  return (
    <ul className="analysis-bars">
      {Object.entries(values).map(([key, value]) => (
        <li key={key}>
          <div><span>{labels[key] ?? key.replaceAll('_', ' ')}</span><strong>{value.toLocaleString()}</strong></div>
          <progress max={Math.max(total, 1)} value={value} aria-label={labels[key] ?? key} />
        </li>
      ))}
    </ul>
  )
}

export function TransactionEvidence({ transaction }: { transaction: ScoredTransaction }) {
  if (!transaction.evidence.length) return <span className="dataset-muted">No signals</span>
  return (
    <details className="transaction-evidence">
      <summary>Evidence ({transaction.evidence.length})</summary>
      <ul>
        {transaction.evidence.map((signal) => (
          <li key={signal.code}>
            <strong>{detectionNames[signal.code] ?? signal.code}</strong>
            <p>{signal.explanation}</p>
            <small>Accounts {signal.accounts.join(', ')} · Record IDs {signal.transaction_ids.join(', ')}</small>
          </li>
        ))}
      </ul>
      {Object.keys(transaction.components).length > 0 && (
        <p className="dataset-muted">
          Weighted signals {Object.entries(transaction.components).map(([family, contribution]) =>
            `${family} ${contribution.toFixed(2)}`,
          ).join(' · ')}
        </p>
      )}
    </details>
  )
}

function ResultsPagination({ offset, limit, total, change }: {
  offset: number; limit: number; total: number; change: (offset: number) => void
}) {
  if (total <= limit) return null
  return (
    <div className="dataset-pager" aria-label="Result pagination">
      <span>{offset + 1}–{Math.min(offset + limit, total)} of {total.toLocaleString()}</span>
      <button className="workspace-action" disabled={offset === 0} onClick={() => change(offset - limit)}>Previous</button>
      <button className="workspace-action" disabled={offset + limit >= total} onClick={() => change(offset + limit)}>Next</button>
    </div>
  )
}

function ExplorerFields({ kind, change, initialQuery = '', aiPriorityAvailable = false }: {
  kind: 'transactions' | 'accounts'; change: (filters: ExplorerFilters) => void
  initialQuery?: string; aiPriorityAvailable?: boolean
}) {
  const [query, setQuery] = useState(initialQuery)
  function apply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    change(Object.fromEntries(Array.from(new FormData(event.currentTarget), ([key, value]) => [key, String(value)])))
  }
  const transactions = kind === 'transactions'
  return (
    <form className="workspace-filters" onSubmit={apply}>
      <label>Search<input name="query" value={query} onChange={(event) => setQuery(event.target.value)} placeholder={transactions ? 'Reference or account' : 'Account identifier'} maxLength={255} /></label>
      {transactions && <>
        <label>Account<input name="account" maxLength={255} /></label>
        <label>Type<input name="transaction_type" maxLength={255} /></label>
        <label>From date<input type="date" name="from_date" /></label>
        <label>To date<input type="date" name="to_date" /></label>
        <label>Minimum amount<input type="number" name="min_amount" min="0" step="0.000001" /></label>
        <label>Maximum amount<input type="number" name="max_amount" min="0" step="0.000001" /></label>
      </>}
      <label>Risk band<select name="risk_band"><option value="">Any risk</option><option value="low">Low</option>
        <option value="medium">Medium</option><option value="high">High</option></select></label>
      {transactions && <label>Status<select name="state"><option value="">Any status</option>
        <option value="flagged">Flagged</option><option value="clear">Clear</option></select></label>}
      <label>Sort<select name="sort"><option value="risk">Highest risk</option>
        {transactions ? <><option value="latest">Most recent</option><option value="amount">Largest face amount</option>
          {aiPriorityAvailable && <option value="ai_priority">AI review priority</option>}</>
          : <><option value="activity">Most transactions</option><option value="account">Account identifier</option></>}
      </select></label>
      <button className="workspace-action primary" type="submit">Apply filters</button>
      <button className="workspace-action" type="reset" onClick={() => { setQuery(''); change({}) }}>Clear filters</button>
    </form>
  )
}

export function TransactionsResult({ id, compact = false, recent = false, recentAlerts = false, initialQuery = '', aiPriorityAvailable = false }: {
  id: string; compact?: boolean; recent?: boolean; recentAlerts?: boolean; initialQuery?: string; aiPriorityAvailable?: boolean
}) {
  const [offset, setOffset] = useState(0)
  const [flagged, setFlagged] = useState(recentAlerts || (compact && !recent))
  const [details, setDetails] = useState<ScoredTransaction | null>(null)
  const [filters, setFilters] = useState<ExplorerFilters>({
    ...(recent || recentAlerts ? { sort: 'latest' } : {}),
    ...(initialQuery ? { query: initialQuery } : {}),
  })
  const [rows, setRows] = useState<ScoredTransaction[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const limit = compact ? 5 : 10
  useEffect(() => {
    let active = true
    setLoading(true)
    setError('')
    getScoredTransactions(id, offset, flagged, limit, filters).then((data) => {
      if (!active) return
      setRows(data.items)
      setTotal(data.total)
      setLoading(false)
    }).catch((failure: Error) => {
      if (!active) return
      setError(failure.message)
      setLoading(false)
    })
    return () => { active = false }
  }, [id, offset, flagged, limit, filters])

  return (
    <>
      {!compact && <ExplorerFields kind="transactions" initialQuery={initialQuery} aiPriorityAvailable={aiPriorityAvailable} change={(value) => { setOffset(0); setFilters(value); setFlagged(false) }} />}
      {!compact && (
        <label className="checkbox"><input type="checkbox" checked={flagged}
          onChange={(event) => { setFlagged(event.target.checked); setOffset(0) }} /> Flagged only</label>
      )}
      {loading && <LoadingSkeleton label="Loading transaction scores" />}
      {error && <p className="error" role="alert">{error}</p>}
      {!loading && !error && rows.length === 0 && <p className="dataset-muted">No {flagged ? 'flagged' : 'scored'} transactions.</p>}
      {!loading && !error && rows.length > 0 && (
        <div className="dataset-table-wrap">
          <table className="dataset-table analysis-table">
            <thead><tr><th scope="col">Transaction</th>{!compact && <th scope="col">Transfer</th>}<th scope="col">Amount</th><th scope="col">Risk</th><th scope="col">Evidence</th></tr></thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id}>
                  <td><strong>{row.transaction_id ?? `Row ${row.source_row}`}</strong>
                    <small>{compact ? row.sender + ' → ' + row.receiver : new Date(row.timestamp).toLocaleString()}</small>
                    {compact && recentAlerts && <small><time dateTime={row.timestamp}>{new Date(row.timestamp).toLocaleString(undefined, { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })}</time></small>}</td>
                  {!compact && <td>{row.sender} → {row.receiver}</td>}
                  <td>{row.amount} {row.currency ?? ''}</td>
                  <td><span className={`risk-pill risk-${row.risk_band}`}>{row.risk_score} · {row.risk_band}</span></td>
                  <td>{compact ? <button type="button" className="command-evidence-link" onClick={() => setDetails(row)}
                    aria-label={`Review evidence for ${row.transaction_id ?? 'row ' + row.source_row}`}>View ({row.evidence.length})</button>
                    : <>
                    <TransactionEvidence transaction={row} />
                    <div className="explorer-links">
                      <button type="button" className="workspace-action" onClick={() => setDetails(row)}
                        aria-label={`View details for ${row.transaction_id ?? 'row ' + row.source_row}`}>Details</button>
                      <Link className="workspace-action" to={'/investigations?kind=transaction&target=' + row.id}>Investigate</Link>
                    </div>
                    </>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {!compact && !loading && !error && <ResultsPagination offset={offset} limit={limit} total={total} change={setOffset} />}
      {details && <DetailDrawer title={`Transaction ${details.transaction_id ?? 'row ' + details.source_row}`} onDismiss={() => setDetails(null)}>
        <dl>
          <dt>Source record</dt><dd>{details.source_row}</dd>
          <dt>Timestamp (UTC)</dt><dd>{details.timestamp}</dd>
          <dt>Sender</dt><dd>{details.sender}</dd>
          <dt>Receiver</dt><dd>{details.receiver}</dd>
          <dt>Amount</dt><dd>{details.amount} {details.currency}</dd>
          <dt>Transaction type</dt><dd>{details.transaction_type ?? 'Unspecified'}</dd>
          <dt>Risk score</dt><dd>{details.risk_score ?? 'Pending'}{details.risk_band && ` / 100 ? ${details.risk_band}`}</dd>
          <dt>Isolation Forest score</dt><dd>{details.anomaly_score?.toFixed(4) ?? 'Unavailable'}</dd>
          {details.ai_priority != null && <>
            <dt>AI review rank</dt><dd>{details.ai_priority.toFixed(1)}/100 (relative priority)</dd>
          </>}
        </dl>
        <div className="drawer-evidence"><h3>Detection evidence</h3><TransactionEvidence transaction={details} /></div>
        <div className="explorer-links">
          <Link className="workspace-action" to={'/network?account=' + encodeURIComponent(details.sender)}>View sender network</Link>
          <Link className="workspace-action primary" to={'/investigations?kind=transaction&target=' + details.id}>Start investigation</Link>
        </div>
      </DetailDrawer>}

    </>
  )
}

function AccountRiskEvidence({ dataset, account, onDismiss }: { dataset: string; account: string; onDismiss: () => void }) {
  const [detail, setDetail] = useState<AccountRiskDetail>()
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    getAccountRiskDetail(dataset, account).then((result) => {
      if (active) setDetail(result)
    }).catch((failure: Error) => {
      if (active) setError(failure.message)
    })
    return () => { active = false }
  }, [dataset, account])

  return <DetailDrawer title={`Risk evidence for ${account}`} closeLabel="Close account risk details" onDismiss={onDismiss}>
    {error && <p className="error" role="alert">{error}</p>}
    {!detail && !error && <LoadingSkeleton label="Loading account risk evidence" />}
    {detail && <>
      <dl>
        <dt>Account score</dt><dd>{detail.score}/100 · {detail.category}</dd>
        <dt>Review starts at</dt><dd>{detail.medium_threshold}/100</dd>
        <dt>High risk starts at</dt><dd>{detail.high_threshold}/100</dd>
        <dt>Supporting transfer</dt><dd>{detail.transfer.transaction_id ?? `Row ${detail.transfer.source_row}`}</dd>
        <dt>Transfer score</dt><dd>{detail.transfer.risk_score}/100</dd>
      </dl>
      <p>{detail.specific_evidence_required
        ? 'The highest qualifying linked transfer sets the account score. High risk requires enough evidence linked to this account without counting high connectivity.'
        : 'This saved run uses the highest linked transfer score. Rerun analysis for the new High Risk evidence requirement.'}</p>
      {detail.capped && <p>The transfer score was capped at Medium for this account because its specific evidence did not reach the High Risk threshold.</p>}
      <div className="drawer-evidence"><h3>Supporting transfer signals</h3>
        <TransactionEvidence transaction={detail.transfer} />
      </div>
    </>}
  </DetailDrawer>
}

export function AccountsResult({ id, compact = false }: { id: string; compact?: boolean }) {
  const [offset, setOffset] = useState(0)
  const [filters, setFilters] = useState<ExplorerFilters>({})
  const [result, setResult] = useState<Awaited<ReturnType<typeof getScoredAccounts>> | null>(null)
  const [riskAccount, setRiskAccount] = useState<string | null>(null)
  const [error, setError] = useState('')
  const limit = compact ? 5 : 10
  useEffect(() => {
    let active = true
    setResult(null)
    setError('')
    getScoredAccounts(id, offset, limit, filters).then((data) => {
      if (active) setResult(data)
    }).catch((failure: Error) => {
      if (active) setError(failure.message)
    })
    return () => { active = false }
  }, [id, offset, limit, filters])

  return (
    <>
      {!compact && <ExplorerFields kind="accounts" change={(value) => { setOffset(0); setFilters(value) }} />}
      {error && <p className="error" role="alert">{error}</p>}
      {!result && !error && <LoadingSkeleton label="Loading account scores" />}
      {result?.items.length === 0 && <p className="dataset-muted">No account scores match these filters.</p>}
      {!!result?.items.length && (
        <div className="dataset-table-wrap">
          <table className="dataset-table">
            <thead><tr><th scope="col">Account</th><th scope="col">Transfers</th><th scope="col">Flagged</th><th scope="col">Risk</th>{!compact && <th scope="col">Account profile</th>}</tr></thead>
            <tbody>{result.items.map((row) => (
              <tr key={row.account_identifier}>
                <td>{row.account_identifier}</td><td>{row.transaction_count}</td><td>{row.flagged_count}</td>
                <td><span className={`risk-pill risk-${row.category}`}>{row.score} · {row.category}</span></td>
                {!compact && <td>
                  <details>
                    <summary>Volumes by currency</summary>
                    <ul className="account-volumes">
                      {row.volumes.map((volume) => <li key={volume.currency}>
                        {volume.currency} · Incoming {volume.incoming} · Outgoing {volume.outgoing} · Average {volume.average}
                      </li>)}
                    </ul>
                  </details>
                  <div className="explorer-links">
                    <button type="button" className="workspace-action" onClick={() => setRiskAccount(row.account_identifier)}
                      aria-label={`Why this risk for ${row.account_identifier}?`}>Why this risk?</button>
                    <Link className="workspace-action" to={'/investigations?kind=account&target=' + encodeURIComponent(row.account_identifier)}>Investigate</Link>
                    <Link className="workspace-action" to={'/network?account=' + encodeURIComponent(row.account_identifier)}>View network</Link>
                  </div>
                </td>}
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
      {!compact && result && <ResultsPagination offset={offset} limit={limit} total={result.total} change={setOffset} />}
      {riskAccount && <AccountRiskEvidence dataset={id} account={riskAccount} onDismiss={() => setRiskAccount(null)} />}
    </>
  )
}

const percent = new Intl.NumberFormat(undefined, { style: 'percent', maximumFractionDigits: 1 })
const precisePercent = new Intl.NumberFormat(undefined, { style: 'percent', maximumFractionDigits: 3 })

export function EvaluationResults({ evaluation }: { evaluation: Evaluation }) {
  if (!evaluation.available) return <p className="dataset-muted">{evaluation.reason}</p>
  return (
    <>
      <p className="dataset-muted">
        {evaluation.training_rows} earlier rows and {evaluation.labeled_holdout_rows} labeled rows out of {evaluation.holdout_rows} in the later test period.
      </p>
      <div className="dataset-table-wrap">
        <table className="dataset-table">
          <thead><tr><th scope="col">Method</th><th scope="col">Accuracy</th><th scope="col">Precision</th><th scope="col">Recall</th><th scope="col">F1</th><th scope="col">False positives</th><th scope="col">False negatives</th><th scope="col">TN / FP / FN / TP</th></tr></thead>
          <tbody>
            {Object.entries(evaluation.methods).map(([method, item]) => (
              <tr key={method}>
                <td>{detectionNames[method]}</td>
                {[item.accuracy, item.precision, item.recall, item.f1, item.false_positive_rate, item.false_negative_rate]
                  .map((value, index) => <td key={index}>{percent.format(value)}</td>)}
                <td>{item.confusion_matrix.flat().join(' / ')}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {evaluation.ai_review && <section className="ai-review-evaluation">
        <h3>AI review priority</h3>
        <p>{evaluation.ai_review.enabled
          ? 'Available in Transaction Explorer for the later scored transfers.'
          : evaluation.ai_review.reason}</p>
        {evaluation.ai_review.baseline && evaluation.ai_review.candidate && <>
          <p>Top {evaluation.ai_review.budget} reviews out of {evaluation.ai_review.labeled} labeled transfers, including {evaluation.ai_review.positives} positive labels.</p>
          <div className="dataset-table-wrap"><table className="dataset-table">
            <thead><tr><th scope="col">Ranking</th><th scope="col">Hits</th><th scope="col">False alerts</th><th scope="col">Precision</th><th scope="col">Recall</th><th scope="col">Average precision</th></tr></thead>
            <tbody>
              {([['Hybrid', evaluation.ai_review.baseline], ['Hybrid + Random Forest', evaluation.ai_review.candidate]] as const).map(([label, value]) =>
                <tr key={label}><th scope="row">{label}</th><td>{value.true_positives}</td><td>{value.false_positives}</td>
                  <td>{precisePercent.format(value.precision)}</td><td>{precisePercent.format(value.recall)}</td>
                  <td>{precisePercent.format(value.average_precision)}</td></tr>
              )}
            </tbody>
          </table></div>
        </>}
      </section>}
      {evaluation.models.random_forest !== 'evaluated' && (
        <p className="dataset-muted">Random Forest · {evaluation.models.random_forest}</p>
      )}
    </>
  )
}

export function VolumeTotals({ result }: { result: AnalysisResult }) {
  return (
    <dl className="analysis-volume">
      {Object.entries(result.summary.volumes).map(([currency, value]) => (
        <Fragment key={currency}><dt>{currency}</dt><dd>{value.replace(/(\.\d*?[1-9])0+$|\.0+$/, '$1')}</dd></Fragment>
      ))}
    </dl>
  )
}
