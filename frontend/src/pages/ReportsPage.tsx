import { SuccessToast } from '../components/WorkspaceFeedback'
import { useEffect, useState, type FormEvent } from 'react'
import { Download } from 'lucide-react'
import { Link } from 'react-router-dom'
import { AnalysisPanel } from '../components/AnalysisResults'
import { useAnalysis } from '../hooks/useAnalysis'
import { demoCaseSubject, listCases, listDemoCases, type CaseItem } from '../services/agents'
import { generatePublicDemoReport, generateReport, listReports, reportDownload, type Report } from '../services/workspace'

const kinds = {
  transactions: 'Transaction Analysis Report',
  accounts: 'Suspicious Account Report',
  network: 'Network Investigation Report',
  investigation: 'AI Investigation Summary',
  quality: 'Dataset Quality Report',
  evaluation: 'Model Evaluation Report',
}

type ReportEntry = Report & { file?: Blob }

function ReportFileLink({ report }: { report: ReportEntry }) {
  const [url, setUrl] = useState<string>()

  useEffect(() => {
    if (!report.file) return
    const objectUrl = URL.createObjectURL(report.file)
    setUrl(objectUrl)
    return () => URL.revokeObjectURL(objectUrl)
  }, [report.file])

  if (report.file && !url) return null
  return <a className="workspace-action" href={report.file ? url : reportDownload(report.id)}
    download={report.file ? `moneytrace-${report.kind}-demo.${report.format}` : true}>
    <Download size={15} aria-hidden="true" />Download {report.format.toUpperCase()}
  </a>
}

export default function ReportsPage({ publicDemo = false }: { publicDemo?: boolean }) {
  const { selection, result } = useAnalysis()
  const id = selection?.id
  const [reports, setReports] = useState<ReportEntry[]>([])
  const [cases, setCases] = useState<CaseItem[]>([])
  const [kind, setKind] = useState<keyof typeof kinds>('transactions')
  const [format, setFormat] = useState<Report['format']>('pdf')
  const [caseId, setCaseId] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  useEffect(() => {
    if (!id) return
    let active = true
    Promise.all([listReports(id), (publicDemo ? listDemoCases : listCases)(id)]).then(([items, stored]) => {
      if (active) {
        setReports((current) => [...current.filter((item) => item.file && item.dataset_id === id), ...items])
        setCases(stored)
      }
    }).catch((failure: Error) => { if (active) setError(failure.message) })
    return () => { active = false }
  }, [id, publicDemo])

  async function generate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!id) return
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const selectedCase = kind === 'investigation' ? caseId : undefined
      const created: ReportEntry = publicDemo ? {
        file: await generatePublicDemoReport(id, kind, format, selectedCase, selectedCase ? demoCaseSubject(id, selectedCase) : undefined),
        id: crypto.randomUUID(), dataset_id: id, kind, format, title: kinds[kind], created_at_ms: Date.now(),
      } : await generateReport(id, kind, format, selectedCase)
      setReports((items) => [created, ...items])
      setNotice(`${created.title} is ready to download.`)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not generate the report.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <div className="workspace-title"><div><h1>Reports</h1><p>{publicDemo ? 'Generate PDF and CSV reports from the synthetic demo. New exports stay available while this page is open.' : 'Generate downloadable reports from saved results and investigation cases.'}</p></div></div>
      {selection?.is_demo && <p className="dataset-feedback"><span className="demo-tag">Synthetic demo</span> Fictional sample transactions</p>}
      {error && <p className="dataset-feedback error" role="alert">{error}</p>}
      <SuccessToast message={notice} onDismiss={() => setNotice('')} />
      <AnalysisPanel title="Generate report">
        {selection ? (
          <form onSubmit={generate} className="workspace-filters">
            <label>Dataset<input readOnly value={selection.filename} /></label>
            <label>Report type<select value={kind} onChange={(event) => setKind(event.target.value as keyof typeof kinds)}>
              {Object.entries(kinds).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
            </select></label>
            <label>Export format<select value={format} onChange={(event) => setFormat(event.target.value === 'csv' ? 'csv' : 'pdf')}>
              <option value="pdf">PDF</option><option value="csv">CSV</option>
            </select></label>
            {kind === 'investigation' && <label>Investigation case<select value={caseId} onChange={(event) => setCaseId(event.target.value)}>
              <option value="">Choose a saved case</option>
              {cases.map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}
            </select></label>}
            <button className="workspace-action primary" disabled={busy || (kind === 'investigation' ? !caseId : kind !== 'quality' && !result)}>
              {busy ? 'Generating…' : 'Generate report'}
            </button>
            {kind !== 'quality' && kind !== 'investigation' && !result && <p className="dataset-muted">Run analysis first.</p>}
          </form>
        ) : <Link className="workspace-action" to="/datasets">Select an imported dataset</Link>}
      </AnalysisPanel>
      <div className="secondary-panels">
        <AnalysisPanel title="Report history">
          {reports.length === 0 ? <p className="dataset-muted">No generated reports for this dataset.</p> : (
            <div className="dataset-table-wrap">
              <table className="dataset-table">
                <thead><tr><th scope="col">Report</th><th scope="col">Format</th><th scope="col">Generated</th><th scope="col">Download</th></tr></thead>
                <tbody>{reports.map((item) => <tr key={item.id}>
                  <td>{item.title}</td><td>{item.format.toUpperCase()}</td>
                  <td>{new Date(item.created_at_ms).toLocaleString()}</td>
                  <td><ReportFileLink report={item} /></td>
                </tr>)}</tbody>
              </table>
            </div>
          )}
        </AnalysisPanel>
      </div>
    </>
  )
}
