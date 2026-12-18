import type { AgentStage } from '../services/agents'
import { detectionNames } from './AnalysisResults'

function ResultDetails({ stage }: { stage: AgentStage }) {
  if (stage.failure) return <p className="error">{stage.failure}</p>
  const output = stage.result
  if (!output) return null
  if (typeof output.text === 'string') return <p>{output.text}</p>
  const fields = Object.entries(output).filter(([, value]) => typeof value === 'number' || typeof value === 'boolean')
  const patterns = output.findings && typeof output.findings === 'object'
    ? Object.entries(output.findings).filter(([, value]) => typeof value === 'number')
    : []
  if (!fields.length && !patterns.length) return <p>No findings recorded.</p>
  return (
    <dl className="agent-details">
      {[...fields, ...patterns].map(([key, value]) => (
        <div key={key}>
          <dt>{detectionNames[key] ?? key.replaceAll('_', ' ')}</dt>
          <dd>{typeof value === 'boolean' ? (value ? 'Yes' : 'No') : String(value)}</dd>
        </div>
      ))}
    </dl>
  )
}

export default function AgentStages({ stages, compact = false }: { stages: AgentStage[]; compact?: boolean }) {
  if (!stages.length) return <p className="dataset-muted">Run analysis to record the six agent stages.</p>
  if (compact) {
    return <ul className="agent-list">
      {stages.map((stage) => (
        <li key={stage.code}><span>{stage.label}</span><small className={`stage-${stage.status}`}>{stage.status}</small></li>
      ))}
    </ul>
  }
  return (
    <ol className="agent-timeline">
      {stages.map((stage) => (
        <li key={stage.code}>
          <div className="agent-stage-label"><strong>{stage.label}</strong><span className={`stage-${stage.status}`}>{stage.status}</span></div>
          <ResultDetails stage={stage} />
        </li>
      ))}
    </ol>
  )
}
