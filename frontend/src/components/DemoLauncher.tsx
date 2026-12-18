import { useState } from 'react'
import { FlaskConical } from 'lucide-react'
import { getAnalysisStatus, startAnalysis } from '../services/analysis'
import { listDatasets, loadDemo } from '../services/datasets'

export default function DemoLauncher({ onReady, publicDemo = false }: { onReady: () => void; publicDemo?: boolean }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [loaded, setLoaded] = useState(false)

  async function launch() {
    setBusy(true)
    setError('')
    setLoaded(false)
    try {
      if (publicDemo) {
        const library = await listDatasets()
        if (!library.items.some(({ id, is_demo }) => id === library.selected_id && is_demo)) {
          throw new Error('The synthetic demo is unavailable.')
        }
        setLoaded(true)
      } else {
        const dataset = await loadDemo()
        const latest = await getAnalysisStatus(dataset.id)
        if (!latest || latest.status === 'failed') await startAnalysis(dataset.id)
      }
      onReady()
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Could not start the synthetic demo.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="demo-launcher">
      <button type="button" className="workspace-action" disabled={busy} onClick={() => void launch()}>
        <FlaskConical size={16} aria-hidden="true" /> {busy ? 'Loading demo…' : 'Load synthetic demo'}
      </button>
      {loaded && <span className="demo-tag" role="status">Synthetic demo loaded</span>}
      {error && <p className="error" role="alert">{error}</p>}
    </div>
  )
}
