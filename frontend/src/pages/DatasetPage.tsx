import { LoadingSkeleton, SuccessToast } from '../components/WorkspaceFeedback'
import { useNavigate } from 'react-router-dom'
import DemoLauncher from '../components/DemoLauncher'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { FileSpreadsheet, Trash2, UploadCloud } from 'lucide-react'
import {
  deleteDataset, importDataset, listDatasets, loadPreview, loadQuality, reviewDataset, selectDataset, uploadFile,
  type Dataset, type Library, type MappingOptions, type Preview, type Quality,
} from '../services/datasets'

const count = new Intl.NumberFormat()
const labels: Record<string, string> = {
  timestamp: 'Transaction timestamp',
  sender_account: 'Sender account',
  receiver_account: 'Receiver account',
  amount: 'Transaction amount',
  transaction_id: 'Transaction ID',
  currency: 'Currency',
  transaction_type: 'Transaction type',
  sender_country: 'Sender country or code',
  receiver_country: 'Receiver country or code',
  label: 'Research label',
}

const fieldLabel = (name: string) => labels[name] ?? name.replaceAll('_', ' ')
const timestamp = (seconds: number) => new Date(seconds * 1000).toLocaleString()

function Section({ title, children }: { title: string; children: ReactNode }) {
  return <section className="data-panel dataset-section"><h2>{title}</h2>{children}</section>
}

function Pager({ offset, total, disabled, onPage, label }: {
  offset: number; total: number; disabled: boolean; onPage: (offset: number) => void; label: string
}) {
  if (total <= 10) return null
  return (
    <div className="dataset-pager" aria-label={label}>
      <span>Rows {offset + 1}–{Math.min(offset + 10, total)} of {count.format(total)}</span>
      <button type="button" className="workspace-action" disabled={disabled || offset === 0} onClick={() => onPage(offset - 10)}>Previous</button>
      <button type="button" className="workspace-action" disabled={disabled || offset + 10 >= total} onClick={() => onPage(offset + 10)}>Next</button>
    </div>
  )
}

export default function DatasetPage({ publicDemo = false }: { publicDemo?: boolean }) {
  const navigate = useNavigate()
  const [library, setLibrary] = useState<Library | null>(null)
  const [preview, setPreview] = useState<Preview | null>(null)
  const [previewOffset, setPreviewOffset] = useState(0)
  const [mapping, setMapping] = useState<Record<string, string>>({})
  const [dateFormat, setDateFormat] = useState('iso')
  const [quality, setQuality] = useState<Quality | null>(null)
  const [excludeInvalid, setExcludeInvalid] = useState(false)
  const [pendingDelete, setPendingDelete] = useState<Dataset | null>(null)
  const [busy, setBusy] = useState(false)
  const [dragging, setDragging] = useState(false)
  const [progress, setProgress] = useState<number | null>(null)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const input = useRef<HTMLInputElement>(null)

  useEffect(() => {
    let active = true
    listDatasets()
      .then((data) => { if (active) setLibrary(data) })
      .catch((failure: Error) => { if (active) setError(failure.message) })
    return () => { active = false }
  }, [])

  async function perform(action: () => Promise<void>) {
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await action()
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'The request could not be completed.')
    } finally {
      setBusy(false)
      setProgress(null)
    }
  }

  async function open(dataset: Dataset) {
    const data = await loadPreview(dataset.id)
    const saved = data.status === 'ready' ? await loadQuality(data.id) : null
    setPreview(data)
    setPreviewOffset(0)
    setMapping(data.mapping)
    setDateFormat('iso')
    setQuality(saved)
    setExcludeInvalid(false)
  }

  function upload(file?: File) {
    if (!file || busy) return
    void perform(async () => {
      if (!/\.(csv|xlsx|xls)$/i.test(file.name)) throw new Error('Choose a CSV, XLSX, or XLS file.')
      if (file.size > 8 * 1024 * 1024) throw new Error('The file exceeds the 8 MiB limit.')
      setProgress(0)
      const dataset = await uploadFile(file, setProgress)
      setLibrary(await listDatasets())
      await open(dataset)
      setNotice('File uploaded. Review the preview and choose the matching columns.')
    })
  }

  function options(): MappingOptions {
    return { mapping, date_format: dateFormat, exclude_invalid: excludeInvalid }
  }

  function changeMapping(field: string, value: string) {
    setMapping((previous) => {
      const changed = { ...previous }
      if (value) changed[field] = value
      else delete changed[field]
      return changed
    })
    setQuality(null)
    setExcludeInvalid(false)
  }

  function changeDateFormat(value: string) {
    setDateFormat(value)
    setQuality(null)
    setExcludeInvalid(false)
  }

  async function review(offset = 0) {
    if (!preview) return
    await perform(async () => {
      setQuality(preview.status === 'draft'
        ? await reviewDataset(preview.id, options(), offset)
        : await loadQuality(preview.id, offset))
    })
  }

  async function confirmImport() {
    if (!preview) return
    await perform(async () => {
      const dataset = await importDataset(preview.id, options())
      setLibrary(await listDatasets())
      await open(dataset)
      setNotice(`${count.format(dataset.record_count)} valid ${dataset.record_count === 1 ? 'row' : 'rows'} imported. Select this dataset from the library to use it in the workspace.`)
    })
  }

  async function remove() {
    if (!pendingDelete) return
    await perform(async () => {
      await deleteDataset(pendingDelete.id)
      if (preview?.id === pendingDelete.id) {
        setPreview(null)
        setQuality(null)
      }
      setPendingDelete(null)
      setLibrary(await listDatasets())
      setNotice('Dataset deleted.')
    })
  }

  return (
    <>
      <div className="workspace-title">
        <div><h1>{publicDemo ? 'Demo dataset' : 'Dataset Upload Center'}</h1>
          <p>{publicDemo ? 'Review the bundled synthetic transactions and import quality.' : 'Import transaction files, map their columns, and verify data quality.'}</p></div>
        <DemoLauncher onReady={() => navigate('/')} publicDemo={publicDemo} />
      </div>
      {error && <p role="alert" className="dataset-feedback error">{error}</p>}
      <SuccessToast message={notice} onDismiss={() => setNotice('')} />
      {!publicDemo && <Section title="Upload transactions">
        <div className={dragging ? 'file-drop is-dragging' : 'file-drop'}
          onDragOver={(event) => { event.preventDefault(); if (!busy) setDragging(true) }}
          onDragLeave={() => setDragging(false)}
          onDrop={(event) => {
            event.preventDefault()
            setDragging(false)
            upload(event.dataTransfer.files[0])
          }}
        >
          <UploadCloud size={30} aria-hidden="true" />
          <strong>Drag and drop a file here</strong>
          <p>CSV, XLSX or XLS · Up to 8 MiB and 50,000 rows · First Excel sheet</p>
          <input ref={input} type="file" aria-label="Transaction file" accept=".csv,.xlsx,.xls" hidden
            onChange={(event) => {
              upload(event.target.files?.[0])
              event.target.value = ''
            }}
          />
          <button type="button" className="workspace-action primary" disabled={busy} onClick={() => input.current?.click()}>
            Browse files
          </button>
          {progress !== null && (
            <div className="upload-progress">
              <progress aria-label="Upload progress" value={progress} max={100} />
              <span role="status">{progress === 100 ? 'Reading file…' : `Uploading ${progress}%`}</span>
            </div>
          )}
        </div>
      </Section>}

      {preview && (
        <>
          <Section title={`Preview · ${preview.filename}`}>
            <p className="dataset-muted">{preview.status === 'draft' ? 'Uploaded source rows' : 'Imported transaction rows'} · {count.format(preview.record_count)} records</p>
            <div className="dataset-table-wrap" tabIndex={0} aria-label="Dataset preview table">
              <table className="dataset-table">
                <thead><tr>{preview.columns.map((column) => <th scope="col" key={column}>{column}</th>)}</tr></thead>
                <tbody>{preview.rows.map((row, index) => (
                  <tr key={previewOffset + index}>
                    {row.map((value, cellIndex) => <td key={cellIndex}>{value == null || value === '' ? '—' : String(value)}</td>)}
                  </tr>
                ))}</tbody>
              </table>
            </div>
            <Pager offset={previewOffset} total={preview.record_count} disabled={busy}
              label="Preview pagination" onPage={(next) => void perform(async () => {
                setPreview(await loadPreview(preview.id, next))
                setPreviewOffset(next)
              })}
            />
          </Section>
          {preview.status === 'draft' && (
            <Section title="Map source columns">
              <p className="dataset-muted">Choose one source column for each required field. Times without an offset are imported as UTC.</p>
              <div className="mapping-grid">
                {[...preview.required_fields, ...preview.optional_fields].map((field) => (
                  <label key={field}>
                    <span>{fieldLabel(field)} {preview.required_fields.includes(field) && <small>Required</small>}</span>
                    <select disabled={busy} value={mapping[field] ?? ''} onChange={(event) => changeMapping(field, event.target.value)}>
                      <option value="">Choose column</option>
                      {preview.columns.map((column) => <option key={column} value={column}>{column}</option>)}
                    </select>
                  </label>
                ))}
                <label>
                  <span>Timestamp format</span>
                  <select value={dateFormat} disabled={busy} onChange={(event) => changeDateFormat(event.target.value)}>
                    <option value="iso">ISO · YYYY-MM-DD with optional time</option>
                    <option value="day_first">DD/MM/YYYY</option>
                    <option value="month_first">MM/DD/YYYY</option>
                  </select>
                </label>
              </div>
              <button type="button" className="workspace-action primary" disabled={busy} onClick={() => void review()}>
                Review data quality
              </button>
            </Section>
          )}

          {quality && (
            <Section title="Data quality">
              <dl className="quality-totals">
                <div><dt>Source rows</dt><dd>{count.format(quality.total_rows)}</dd></div>
                <div><dt>Valid rows</dt><dd>{count.format(quality.valid_rows)}</dd></div>
                <div><dt>Rows to exclude</dt><dd>{count.format(quality.excluded_rows)}</dd></div>
              </dl>
              {quality.excluded_rows > 0 && (
                <>
                  <ul className="quality-reasons">
                    {Object.entries(quality.reasons).map(([reason, value]) => <li key={reason}>{reason} <strong>{value}</strong></li>)}
                  </ul>
                  <div className="dataset-table-wrap">
                    <table className="dataset-table">
                      <thead><tr><th scope="col">Source row</th><th scope="col">Reasons</th></tr></thead>
                      <tbody>{quality.issues.map((issue) => <tr key={issue.row}><td>{issue.row}</td><td>{issue.reasons.join(', ')}</td></tr>)}</tbody>
                    </table>
                  </div>
                  <Pager offset={quality.issue_offset} total={quality.excluded_rows} disabled={busy} label="Issue pagination" onPage={(offset) => void review(offset)} />
                </>
              )}
              {preview.status === 'draft' && (
                <div className="dataset-confirm">
                  {quality.excluded_rows > 0 && (
                    <label className="checkbox">
                      <input type="checkbox" checked={excludeInvalid} disabled={busy}
                        onChange={(event) => setExcludeInvalid(event.target.checked)} />
                      Exclude the flagged rows and import the valid rows
                    </label>
                  )}
                  <button type="button" className="workspace-action primary"
                    disabled={busy || quality.valid_rows === 0 || (quality.excluded_rows > 0 && !excludeInvalid)}
                    onClick={() => void confirmImport()}
                  >
                    Import transactions
                  </button>
                </div>
              )}
            </Section>
          )}
        </>
      )}

      <Section title="Dataset library">
        {library === null && !error && <LoadingSkeleton label="Loading datasets" />}
        {library?.items.length === 0 && <p className="dataset-muted">No datasets yet. Upload a transaction file to get started.</p>}
        {library === null && error && <button type="button" className="workspace-action" disabled={busy}
          onClick={() => void perform(async () => setLibrary(await listDatasets()))}>Retry library</button>}
        {library && library.items.length > 0 && (
          <div className="dataset-table-wrap">
            <table className="dataset-table">
              <thead><tr><th scope="col">File</th><th scope="col">Status</th><th scope="col">Records</th><th scope="col">Uploaded</th><th scope="col">Actions</th></tr></thead>
              <tbody>{library.items.map((dataset) => (
                <tr key={dataset.id}>
                  <td><span className="dataset-file"><FileSpreadsheet size={16} aria-hidden="true" />{dataset.filename}{dataset.is_demo && <span className="demo-tag">Synthetic demo</span>}</span></td>
                  <td><span className="dataset-status">{library.selected_id === dataset.id ? 'Selected' : dataset.status === 'ready' ? 'Imported' : 'Draft'}</span></td>
                  <td>{count.format(dataset.record_count)}</td>
                  <td>{timestamp(dataset.uploaded_at)}</td>
                  <td>
                    <div className="dataset-actions">
                      <button className="workspace-action" disabled={busy} onClick={() => void perform(() => open(dataset))}>Review</button>
                      {!publicDemo && dataset.status === 'ready' && library.selected_id !== dataset.id && (
                        <button className="workspace-action" disabled={busy} onClick={() => void perform(async () => {
                          await selectDataset(dataset.id)
                          setLibrary(await listDatasets())
                          setNotice(`${dataset.filename} selected.`)
                        })}>Select</button>
                      )}
                      {!publicDemo && <button className="workspace-action" aria-label={`Delete ${dataset.filename}`} disabled={busy}
                        onClick={() => setPendingDelete(dataset)}><Trash2 size={16} aria-hidden="true" /></button>}
                    </div>
                  </td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        )}
        {pendingDelete && (
          <div className="dataset-confirm" role="group" aria-label="Confirm dataset deletion">
            <p>Delete {pendingDelete.filename} and its transaction records?</p>
            <button className="workspace-action delete-action" disabled={busy} onClick={() => void remove()}>Delete dataset</button>
            <button className="workspace-action" disabled={busy} onClick={() => setPendingDelete(null)}>Cancel</button>
          </div>
        )}
      </Section>
    </>
  )
}
