import { useEffect, useState } from 'react'
import { getAnalysisResult, getAnalysisStatus, runPublicDemoAnalysis, startAnalysis, type AnalysisResult, type AnalysisRun, type AnalysisSummary } from '../services/analysis'
import { listDatasets, type Dataset } from '../services/datasets'

import { getAgentTimeline, type AgentStage } from '../services/agents'

export function useAnalysis(publicDemo = false) {
  const [revision, setRevision] = useState(0)
  const [selection, setSelection] = useState<Dataset | null>()
  const [run, setRun] = useState<AnalysisRun | null>(null)
  const [result, setResult] = useState<AnalysisResult | null>(null)
  const [starting, setStarting] = useState(false)
  const [agentStages, setAgentStages] = useState<AgentStage[]>([])
  const [error, setError] = useState('')
  const [demoSummary, setDemoSummary] = useState<AnalysisSummary>()
  const activeRunId = run?.status === 'queued' || run?.status === 'running' ? run.id : undefined

  useEffect(() => {
    let active = true
    async function load() {
      setError('')
      let selected: Dataset | null | undefined
      try {
        const library = await listDatasets()
        selected = library.items.find(({ id }) => id === library.selected_id) ?? null
        if (!active) return

        if (!selected) {
          setRun(null)
          setResult(null)
          setAgentStages([])
          return
        }
        const [latest, saved, timeline] = await Promise.all([
          getAnalysisStatus(selected.id), getAnalysisResult(selected.id), getAgentTimeline(selected.id).catch(() => null),
        ])
        if (active) {
          setRun(latest)
          setResult(saved)
          setAgentStages(timeline?.stages ?? [])
        }
      } catch (failure) {
        if (active) setError(failure instanceof Error ? failure.message : 'Analysis could not be loaded.')
      } finally {
        if (active) setSelection(selected)
      }
    }
    void load()
    return () => { active = false }
  }, [revision])

  useEffect(() => {
    if (!selection || !activeRunId) return
    const datasetId = selection.id
    let active = true
    let timer: number
    async function check() {
      try {
        const [latest, timeline] = await Promise.all([
          getAnalysisStatus(datasetId), getAgentTimeline(datasetId).catch(() => null),
        ])
        if (!active) return
        setError('')
        if (timeline) setAgentStages(timeline.stages)
        if (latest?.status === 'queued' || latest?.status === 'running') {
          setRun(latest)
          timer = window.setTimeout(check, 850)
          return
        }
        const [finished, finalStages] = await Promise.all([getAnalysisResult(datasetId), getAgentTimeline(datasetId).catch(() => null)])
        if (active) {
          if (finalStages) setAgentStages(finalStages.stages)
          setResult(finished)
          setRun(latest)
        }
      } catch (failure) {
        if (active) {
          setError(failure instanceof Error ? failure.message : 'Could not check analysis progress.')
          timer = window.setTimeout(check, 2000)
        }
      }
    }
    timer = window.setTimeout(check, 450)
    return () => { active = false; window.clearTimeout(timer) }
  }, [selection, activeRunId])

  async function runAnalysis() {
    if (!selection || activeRunId || starting) return
    setStarting(true)
    setError('')
    try {
      if (publicDemo) {
        setDemoSummary(await runPublicDemoAnalysis())
        return
      }
      const accepted = await startAnalysis(selection.id)
      setAgentStages([])
      setRun(accepted)
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Could not start analysis.')
    } finally {
      setStarting(false)
    }
  }

  return {
    selection, result, run, error, agentStages, demoSummary, busy: starting || Boolean(activeRunId), runAnalysis,
    reload: () => setRevision((previous) => previous + 1),
  }
}
