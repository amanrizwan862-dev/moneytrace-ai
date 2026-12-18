import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App'
import './styles.css'
import './workspace.css'
import './analysis.css'
import './investigation.css'
import './features.css'
import './polish.css'
import './console.css'

const root = document.getElementById('root')
if (!root) throw new Error('Missing application root.')

createRoot(root).render(
  <StrictMode>
    <BrowserRouter><App /></BrowserRouter>
  </StrictMode>,
)
