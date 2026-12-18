import { useState } from 'react'
import { FlaskConical } from 'lucide-react'
import { getAnalysisStatus, startAnalysis } from '../services/analysis'
import { loadDemo } from '../services/datasets'

export default function DemoLauncher({ onReady }: { onReady: () => void }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function launch() {
    setBusy(true)
    setError('')
    try {
      const dataset = await loadDemo()
      const latest = await getAnalysisStatus(dataset.id)
      if (!latest || latest.status === 'failed') await startAnalysis(dataset.id)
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
      {error && <p className="error" role="alert">{error}</p>}
    </div>
  )
}
