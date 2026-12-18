import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import App from './App'
import { getCurrentUser, signIn, signOut } from './services/auth'

vi.mock('./services/auth')
const account = { id: 1, name: 'Demo Investigator', email: 'demo@moneytrace-demo.org', role: 'demo' }

afterEach(() => {
  cleanup()
  vi.resetAllMocks()
})

it('protects the workspace and supports sign in and sign out', async () => {
  vi.mocked(getCurrentUser).mockResolvedValue(null)
  vi.mocked(signIn).mockResolvedValue(account)
  vi.mocked(signOut).mockResolvedValue()
  const user = userEvent.setup()
  render(<MemoryRouter initialEntries={['/']}><App /></MemoryRouter>)
  await screen.findByRole('heading', { name: 'Sign in' })
  await user.type(screen.getByLabelText('Email address'), account.email)
  const password = screen.getByLabelText('Password')
  await user.type(password, 'example-password')
  await user.click(screen.getByRole('button', { name: 'Show password' }))
  expect(password.getAttribute('type')).toBe('text')
  await user.click(screen.getByRole('checkbox', { name: 'Remember me' }))
  await user.click(screen.getByRole('button', { name: 'Sign in' }))
  expect(signIn).toHaveBeenCalledWith({ email: account.email, password: 'example-password', remember: true })
  await screen.findByRole('heading', { name: 'AML Command Center' })
  await user.click(screen.getByRole('button', { name: 'Sign out' }))
  await screen.findByRole('heading', { name: 'Sign in' })
})

it('shows API errors and allows a session check retry', async () => {
  vi.mocked(getCurrentUser).mockRejectedValueOnce(new Error('offline')).mockResolvedValueOnce(null)
  vi.mocked(signIn).mockRejectedValue(new Error('Email or password is incorrect.'))
  const user = userEvent.setup()
  render(<MemoryRouter><App /></MemoryRouter>)
  await screen.findByRole('heading', { name: 'Connection unavailable' })
  await user.click(screen.getByRole('button', { name: 'Retry' }))
  await user.type(await screen.findByLabelText('Email address'), account.email)
  await user.type(screen.getByLabelText('Password'), 'incorrect')
  await user.click(screen.getByRole('button', { name: 'Sign in' }))
  expect((await screen.findByRole('alert')).textContent).toBe('Email or password is incorrect.')
})
