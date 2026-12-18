import { useEffect, useState } from 'react'
import {
  Activity, ArrowLeftRight, ChartNoAxesCombined, Database, FileText, LayoutDashboard,
  LogOut, Menu, Network, ScanLine, Settings, ShieldCheck, Siren, Users, X,
} from 'lucide-react'
import { motion, MotionConfig, useReducedMotion } from 'motion/react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import type { User } from '../services/auth'

export const workspacePages = [
  { path: '/', label: 'Overview', icon: LayoutDashboard },
  { path: '/datasets', label: 'Datasets', icon: Database },
  { path: '/transactions', label: 'Transactions', icon: ArrowLeftRight },
  { path: '/accounts', label: 'Suspicious accounts', icon: Users },
  { path: '/network', label: 'Money flow network', icon: Network },
  { path: '/patterns', label: 'Pattern detection', icon: ScanLine },
  { path: '/investigations', label: 'Investigation center', icon: Siren },
  { path: '/analytics', label: 'Risk analytics', icon: ChartNoAxesCombined },
  { path: '/reports', label: 'Reports', icon: FileText },
  { path: '/settings', label: 'Settings', icon: Settings },
] as const

const shortcuts = [
  { path: '/', label: 'Command Center' },
  { path: '/transactions', label: 'Monitoring' },
  { path: '/network', label: 'Money Flow' },
  { path: '/investigations', label: 'Investigations' },
  { path: '/analytics', label: 'Analytics' },
  { path: '/reports', label: 'Reports' },
]

interface Props {
  user: User
  onLogout: () => void
  signingOut: boolean
  logoutError: string
}

export default function Workspace({ user, onLogout, signingOut, logoutError }: Props) {
  const { pathname } = useLocation()
  const reducedMotion = useReducedMotion()
  const [navigationOpen, setNavigationOpen] = useState(false)
  const page = workspacePages.find(({ path }) => path === pathname)
  const initials = user.name.split(/\s+/).slice(0, 2).map((part) => part.charAt(0)).join('')
  const role = user.role === 'administrator' ? 'Administrator' : 'Demo investigator'
  const pages = user.public_demo ? workspacePages.filter(({ path }) => path !== '/settings') : workspacePages

  useEffect(() => {
    if (!navigationOpen) return

    function closeOnEscape(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        setNavigationOpen(false)
        document.getElementById('navigation-toggle')?.focus()
      }
    }
    window.addEventListener('keydown', closeOnEscape)
    return () => window.removeEventListener('keydown', closeOnEscape)
  }, [navigationOpen])

  return (
    <MotionConfig reducedMotion="user">
      <div className={pathname === '/' ? 'workspace workspace-overview' : 'workspace'}>
        <a href="#workspace-content" className="skip-link">Skip to content</a>
        <aside id="workspace-sidebar" className={navigationOpen ? 'sidebar is-open' : 'sidebar'}>
          <Link to="/" className="workspace-brand" onClick={() => setNavigationOpen(false)}>
            <span className="brand-mark"><ShieldCheck size={20} aria-hidden="true" /></span>
            <span>MoneyTrace <strong>AI</strong></span>
          </Link>
          <nav aria-label="Workspace">
            {pages.map(({ path, label, icon: Icon }) => (
              <NavLink key={path} to={path} end={path === '/'} onClick={() => setNavigationOpen(false)}>
                <Icon size={17} aria-hidden="true" /><span>{label}</span>
              </NavLink>
            ))}
          </nav>
          <Link className="sidebar-investigation" to="/investigations" onClick={() => setNavigationOpen(false)}>
            <span className="metric-icon tone-teal"><Siren size={15} aria-hidden="true" /></span>
            <span><strong>AI Investigation</strong><small>Review case evidence</small></span>
          </Link>
        </aside>
        <div className="workspace-body">
          <header className="workspace-header">
            <button
              id="navigation-toggle"
              className="menu-toggle"
              aria-expanded={navigationOpen}
              aria-controls="workspace-sidebar"
              aria-label={navigationOpen ? 'Close navigation' : 'Open navigation'}
              onClick={() => setNavigationOpen((open) => !open)}
            >
              {navigationOpen ? <X size={20} /> : <Menu size={20} />}
            </button>
            <nav className="workspace-shortcuts" aria-label="Quick navigation">
              {shortcuts.map(({ path, label }) => <NavLink key={path} to={path} end={path === '/'}>{label}</NavLink>)}
            </nav>
            <div className="workspace-location">
              <Activity size={16} aria-hidden="true" /><span>Workspace</span><span className="location-slash">/</span>
              <strong>{page?.label ?? 'Overview'}</strong>
            </div>
            {user.public_demo ? <span className="header-account"><span className="avatar" aria-hidden="true">{initials}</span>
              <span><strong>Public demo</strong><small>Synthetic dataset</small></span>
            </span> : <>
            <Link className="header-account" to="/settings" aria-label="Account settings">
              <span className="avatar" aria-hidden="true">{initials}</span>
              <span><strong>{user.name}</strong><small>{role}</small></span>
            </Link>
            <button type="button" className="workspace-action signout" onClick={onLogout} disabled={signingOut}>
              <LogOut size={16} aria-hidden="true" />{signingOut ? 'Signing out…' : 'Sign out'}
            </button>
            </>}
          </header>
          <motion.main key={pathname} id="workspace-content" tabIndex={-1} className={`workspace-content${pathname === '/analytics' ? ' analytics-console' : pathname === '/network' ? ' network-console' : ''}`}
            initial={reducedMotion ? false : { opacity: 0.78 }} animate={{ opacity: 1 }} transition={{ duration: 0.18 }}>
            {logoutError && <p className="error" role="alert">{logoutError}</p>}
            <Outlet />
          </motion.main>
        </div>
      </div>
    </MotionConfig>
  )
}
