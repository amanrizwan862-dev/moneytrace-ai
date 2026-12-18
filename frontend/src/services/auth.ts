export interface User {
  id: number
  name: string
  email: string
  role: string
  public_demo?: boolean
}

interface Credentials {
  email: string
  password: string
  remember: boolean
}

async function request(path: string, options?: RequestInit): Promise<Response> {
  try {
    return await fetch('/api/auth' + path, { credentials: 'same-origin', ...options })
  } catch {
    throw new Error('The server is unreachable. Check the connection and try again.')
  }
}

export async function getCurrentUser(): Promise<User | null> {
  const response = await request('/me')
  if (response.status === 401) return null
  if (!response.ok) throw new Error('Could not check your session.')
  return response.json()
}

export async function signIn(credentials: Credentials): Promise<User> {
  const response = await request('/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(credentials),
  })
  if (response.status === 401) throw new Error('Email or password is incorrect.')
  if (response.status === 422) throw new Error('Enter a valid email address and password.')
  if (!response.ok) throw new Error('Could not sign in. Try again.')
  return response.json()
}

export async function signOut(): Promise<void> {
  const response = await request('/logout', { method: 'POST' })
  if (!response.ok) throw new Error('Could not sign out. Try again.')
}
