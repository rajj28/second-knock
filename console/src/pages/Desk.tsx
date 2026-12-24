// Sign-in, and the frame around the desk screens.
import { FormEvent, useState } from 'react'
import { Link, NavLink, Outlet } from 'react-router-dom'
import { api, usePoll } from '../api'
import { Logo, Problem } from '../ui'

export default function Desk() {
  const me = usePoll<{ name: string }>('/api/me')
  const signedOut = me.error?.status === 401

  if (signedOut) return <SignIn done={me.reload} />
  if (!me.data) return <main className="page">{me.error ? <Problem error={me.error} retry={me.reload} /> : <p role="status">Opening the desk</p>}</main>

  async function signOut() {
    await api('/api/logout', {}).catch(() => {})
    me.reload()
  }

  return (
    <>
      <header className="top">
        <Link to="/" className="brandmark"><Logo /> Second Knock</Link>
        <nav aria-label="Desk">
          <NavLink to="/desk" end>Parcels</NavLink>
          <NavLink to="/desk/results">Results</NavLink>
          <NavLink to="/desk/brands">Brands</NavLink>
        </nav>
        <span className="who">{me.data.name} <button className="link" onClick={signOut}>Sign out</button></span>
      </header>
      <Outlet context={me.data.name} />
    </>
  )
}

function SignIn({ done }: { done: () => void }) {
  const [passcode, setPasscode] = useState('')
  const [name, setName] = useState('')
  const [error, setError] = useState<Error>()

  // The server hands out the passcode only while all the data is made up.
  const demo = usePoll<{ demo: string | null }>('/api/login').data?.demo

  async function signIn(passcode: string, name: string) {
    setError(undefined)
    try {
      await api('/api/login', { passcode, name })
      done()
    } catch (e) {
      setError(e as Error)
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    signIn(passcode, name.trim())
  }

  return (
    <main className="signin">
      <Link to="/" className="brandmark"><Logo /> Second Knock</Link>
      <h1>Delivery desk</h1>
      <p>Work through failed deliveries, read the chats and step in where the agent needs a person.</p>
      <p className="demo">All parcels and customers here are synthetic data.</p>
      {demo && <button className="primary demo-open" onClick={() => signIn(demo, 'Demo reviewer')}>Open the demo desk</button>}
      <form onSubmit={submit}>
        <label>Passcode<input type="password" required value={passcode} onChange={(e) => setPasscode(e.target.value)} autoComplete="current-password" /></label>
        <label>Your name<input required value={name} maxLength={40} onChange={(e) => setName(e.target.value)} autoComplete="given-name" /></label>
        <button className={demo ? '' : 'primary'}>Sign in</button>
        {error && <Problem error={error} />}
      </form>
      <Link to="/">Or play the customer first</Link>
    </main>
  )
}
