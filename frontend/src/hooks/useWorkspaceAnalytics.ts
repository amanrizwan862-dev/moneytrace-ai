import { useEffect, useState } from 'react'
import { getAnalytics, type AnalyticsData, type DateRange } from '../services/workspace'

export function useWorkspaceAnalytics(id?: string, runId?: string, filters?: DateRange) {
  const from = filters?.from_date
  const to = filters?.to_date
  const [state, setState] = useState<{ data: AnalyticsData | null; error: string; loading: boolean }>({
    data: null, error: '', loading: false,
  })
  useEffect(() => {
    if (!id || !runId) return
    let active = true
    setState({ data: null, error: '', loading: true })
    getAnalytics(id, { from_date: from, to_date: to }).then((data) => {
      if (active) setState({ data, error: '', loading: false })
    }).catch((failure: Error) => {
      if (active) setState({ data: null, error: failure.message, loading: false })
    })
    return () => { active = false }
  }, [id, runId, from, to])
  return state
}
