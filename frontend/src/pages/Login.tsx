import { useState, type FormEvent } from 'react'
import { signIn, type User } from '../services/auth'

interface Props {
  onSignIn: (user: User) => void
}

export default function Login({ onSignIn }: Props) {
  const [showPassword, setShowPassword] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    setBusy(true)
    setError('')
    try {
      const user = await signIn({
        email: String(data.get('email')).trim(),
        password: String(data.get('password')),
        remember: data.has('remember'),
      })
      onSignIn(user)
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Could not sign in.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="centered">
      <section className="panel" aria-labelledby="login-title">
        <p className="brand">MoneyTrace AI</p>
        <h1 id="login-title">Sign in</h1>
        <form onSubmit={submit}>
          <label htmlFor="email">Email address</label>
          <input id="email" name="email" type="email" autoComplete="username" maxLength={254} required />
          <label htmlFor="password">Password</label>
          <div className="password-field">
            <input id="password" name="password" type={showPassword ? 'text' : 'password'} autoComplete="current-password" maxLength={128} required />
            <button type="button" className="secondary" onClick={() => setShowPassword(!showPassword)}>
              {showPassword ? 'Hide password' : 'Show password'}
            </button>
          </div>
          <label className="checkbox">
            <input type="checkbox" name="remember" /> Remember me
          </label>
          {error && <p className="error" role="alert">{error}</p>}
          <button type="submit" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
        </form>
      </section>
    </main>
  )
}
