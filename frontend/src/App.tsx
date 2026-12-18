import { lazy, Suspense, useEffect, useState } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import Login from './pages/Login'
import DatasetPage from './pages/DatasetPage'
import DetectionPage from './pages/DetectionPages'
import InvestigationPage from './pages/InvestigationPage'
import ReportsPage from './pages/ReportsPage'
import SettingsPage from './pages/SettingsPage'
import { LoadingSkeleton } from './components/WorkspaceFeedback'
import Workspace from './components/Workspace'
import { Dashboard } from './pages/WorkspacePages'
import { getCurrentUser, signOut, type User } from './services/auth'

const NetworkPage = lazy(() => import('./pages/NetworkPage'))
const AnalyticsPage = lazy(() => import('./pages/AnalyticsPage'))

export default function App() {
  const [user, setUser] = useState<User | null>(null)
  const [sessionState, setSessionState] = useState<'loading' | 'ready' | 'error'>('loading')
  const [signingOut, setSigningOut] = useState(false)
  const [logoutError, setLogoutError] = useState('')

  useEffect(() => {
    if (sessionState !== 'loading') return
    let active = true
    getCurrentUser()
      .then((current) => {
        if (active) {
          setUser(current)
          setSessionState('ready')
        }
      })
      .catch(() => {
        if (active) setSessionState('error')
      })
    return () => { active = false }
  }, [sessionState])

  async function logout() {
    setSigningOut(true)
    setLogoutError('')
    try {
      await signOut()
      setUser(null)
    } catch (failure) {
      setLogoutError(failure instanceof Error ? failure.message : 'Could not sign out.')
    } finally {
      setSigningOut(false)
    }
  }

  if (sessionState === 'loading') return <main className="centered" role="status">Checking your session…</main>
  if (sessionState === 'error') {
    return (
      <main className="centered">
        <section className="panel">
          <h1>Connection unavailable</h1>
          <p>Check that the MoneyTrace AI backend is running.</p>
          <button onClick={() => setSessionState('loading')}>Retry</button>
        </section>
      </main>
    )
  }

  return (
    <Routes>
      <Route path="/login" element={user ? <Navigate to="/" replace /> : <Login onSignIn={setUser} />} />
      <Route element={user ? (
        <Workspace user={user} onLogout={logout} signingOut={signingOut} logoutError={logoutError} />
      ) : <Navigate to="/login" replace />}>
        <Route index element={<Dashboard publicDemo={user?.public_demo} />} />
        <Route path="datasets" element={<DatasetPage publicDemo={user?.public_demo} />} />
        <Route path="transactions" element={<DetectionPage kind="transactions" publicDemo={user?.public_demo} />} />
        <Route path="accounts" element={<DetectionPage kind="accounts" publicDemo={user?.public_demo} />} />
        <Route path="network" element={<Suspense fallback={<LoadingSkeleton label="Loading network" chart />}><NetworkPage /></Suspense>} />
        <Route path="patterns" element={<DetectionPage kind="patterns" publicDemo={user?.public_demo} />} />
        <Route path="investigations" element={<InvestigationPage publicDemo={user?.public_demo} />} />
        <Route path="analytics" element={<Suspense fallback={<LoadingSkeleton label="Loading analytics" chart />}><AnalyticsPage /></Suspense>} />
        <Route path="reports" element={<ReportsPage publicDemo={user?.public_demo} />} />
        <Route path="settings" element={user?.public_demo ? <Navigate to="/" replace /> : <SettingsPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
