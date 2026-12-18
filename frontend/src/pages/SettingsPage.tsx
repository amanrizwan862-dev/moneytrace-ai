import { SuccessToast } from '../components/WorkspaceFeedback'
import { useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { AnalysisPanel } from '../components/AnalysisResults'
import { listDatasets, selectDataset, type Dataset } from '../services/datasets'
import { loadSettings, saveDetection, type Settings } from '../services/workspace'

const fields = [
  ['medium_threshold', 'Medium risk threshold', 1, 99, 1],
  ['high_threshold', 'High risk threshold', 2, 100, 1],
  ['ml_weight', 'ML weight', 0, 1, 0.01],
  ['graph_weight', 'Graph weight', 0, 1, 0.01],
  ['rule_weight', 'Rule weight', 0, 1, 0.01],
  ['contamination', 'Isolation Forest contamination', 0.01, 0.25, 0.01],
  ['connectivity_minimum', 'High-connectivity threshold', 3, 1000, 1],
  ['burst_count', 'Burst transfer count', 3, 100, 1],
  ['burst_minutes', 'Burst window in minutes', 1, 1440, 1],
  ['rapid_minutes', 'Rapid-transfer window in minutes', 1, 1440, 1],
  ['rapid_amount_tolerance', 'Rapid-transfer amount tolerance', 0.01, 0.75, 0.01],
  ['cycle_hours', 'Cycle window in hours', 1, 168, 1],
  ['repetition_count', 'Repeated-transfer count', 3, 20, 1],
  ['repetition_hours', 'Repeated-transfer window in hours', 1, 168, 1],
  ['repetition_tolerance', 'Repeated-transfer amount tolerance', 0.01, 0.5, 0.01],
  ['unusual_z', 'Unusual-amount deviation threshold', 2, 10, 0.1],
  ['seed', 'Model seed', 0, 4294967295, 1],
] as const

export default function SettingsPage() {
  const [state, setState] = useState<Settings | null>(null)
  const [datasets, setDatasets] = useState<Dataset[]>([])
  const [selected, setSelected] = useState('')
  const [values, setValues] = useState<Record<string, string>>({})
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')

  function apply(config: Record<string, number>) {
    setValues(Object.fromEntries(Object.entries(config).map(([key, value]) => [key, String(value)])))
  }

  useEffect(() => {
    let active = true
    Promise.all([loadSettings(), listDatasets()]).then(([settings, library]) => {
      if (active) {
        setState(settings)
        setDatasets(library.items.filter((item) => item.status === 'ready'))
        setSelected(settings.selected_id ?? '')
        apply(settings.detection)
      }
    }).catch((failure: Error) => { if (active) setError(failure.message) })
    return () => { active = false }
  }, [])

  async function run(action: () => Promise<void>) {
    setBusy(true)
    setNotice('')
    setError('')
    try {
      await action()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not save settings.')
    } finally {
      setBusy(false)
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void run(async () => {
      const saved = await saveDetection(Object.fromEntries(Object.entries(values).map(([key, value]) => [key, Number(value)])))
      apply(saved)
      setNotice('Detection settings saved for future runs.')
    })
  }

  return (
    <>
      <div className="workspace-title"><div><h1>Settings</h1><p>Manage the active dataset and defaults for future analyses.</p></div></div>
      {error && <p className="dataset-feedback error" role="alert">{error}</p>}
      <SuccessToast message={notice} onDismiss={() => setNotice('')} />
      {state && (
        <>
          <div className="analytics-panels">
            <AnalysisPanel title="Profile">
              <dl className="analysis-volume"><dt>Name</dt><dd>{state.profile.name}</dd><dt>Email</dt><dd>{state.profile.email}</dd><dt>Role</dt><dd>{state.profile.role}</dd></dl>
            </AnalysisPanel>
            <AnalysisPanel title="Investigation assistance">
              <p>{state.provider.available ? 'Gemini available with per-case consent.' : 'Local evidence provider active.'}</p>
              <p className="dataset-muted">{state.provider.configured ? 'Gemini configuration detected.' : 'Gemini has not been configured on the server.'}</p>
            </AnalysisPanel>
            <AnalysisPanel title="Active dataset">
              <div className="workspace-filters">
                <label>Default dataset<select value={selected} onChange={(event) => setSelected(event.target.value)}>
                  <option value="">Select a dataset</option>
                  {datasets.map((item) => <option key={item.id} value={item.id}>{item.filename}</option>)}
                </select></label>
                <button className="workspace-action" disabled={busy || !selected} onClick={() => void run(async () => {
                  await selectDataset(selected)
                  setNotice('Active dataset saved.')
                })}>Save selection</button>
                <Link className="workspace-action" to="/datasets">Manage datasets</Link>
              </div>
            </AnalysisPanel>
            <AnalysisPanel title="Application">
              <p>MoneyTrace AI · Local research prototype</p>
              <p className="dataset-muted">Detection settings apply to new runs. Previous cases retain their recorded analysis.</p>
            </AnalysisPanel>
          </div>
          <div className="secondary-panels">
            <AnalysisPanel title="Detection thresholds and weights">
              <form onSubmit={submit} className="workspace-filters">
                {fields.map(([key, label, min, max, step]) => (
                  <label key={key}>{label}<input type="number" required min={min} max={max} step={step === 1 ? 1 : 'any'}
                    value={values[key] ?? ''} onChange={(event) => setValues((prior) => ({ ...prior, [key]: event.target.value }))} /></label>
                ))}
                <button className="workspace-action primary" disabled={busy}>Save detection settings</button>
                <button className="workspace-action" type="button" disabled={busy} onClick={() => void run(async () => {
                  apply(await saveDetection({}))
                  setNotice('Default detection settings restored.')
                })}>Restore defaults</button>
              </form>
            </AnalysisPanel>
          </div>
        </>
      )}
    </>
  )
}
