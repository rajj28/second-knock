// The public page: play the customer and watch what happens behind the chat.
import { FormEvent, useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api, Chat, Trace, usePoll } from '../api'
import CallScreen from '../call/CallScreen'
import { Example, EXAMPLES, NO_REPLY } from '../examples'
import { Settled, suggestions, withDays } from '../replies'
import { Bubbles, Facts, Logo, Problem, Timeline } from '../ui'
import { ACTIONS, LANGS, REASONS, rupees } from '../words'

const FAULTS = [
  ['lost_answer', 'Lose the answer to a successful write'],
  ['server_error', 'Fail with a 500 error'],
  ['slow', 'Answer slowly'],
]

export default function Try() {
  const [params, setParams] = useSearchParams()
  const id = params.get('chat')
  const [reason, setReason] = useState(params.get('reason') ?? 'CUSTOMER_NOT_REACHABLE')
  const [language, setLanguage] = useState(params.get('language') ?? 'en')
  const [name, setName] = useState('Priya')
  const [faults, setFaults] = useState<string[]>([])
  const [starting, setStarting] = useState(false)
  const [example, setExample] = useState<Example>()       // the one that plays now
  const [error, setError] = useState<Error>()
  const phone = useRef<HTMLElement>(null)

  async function start(chosen?: Example) {
    const setup = chosen ?? { reason, language, faults }
    setStarting(true)
    setError(undefined)
    try {
      const made = await api<{ conversation_id: string }>('/api/try', {
        reason: setup.reason, language: setup.language, faults: setup.faults ?? [], name: name.trim() || 'Priya',
      })
      setExample(chosen)
      setReason(setup.reason)
      setLanguage(setup.language)
      setParams({ chat: made.conversation_id, reason: setup.reason, language: setup.language })
      phone.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
    } catch (e) {
      setError(e as Error)
    } finally {
      setStarting(false)
    }
  }

  const toggle = (fault: string) => setFaults((old) => (old.includes(fault) ? old.filter((f) => f !== fault) : [...old, fault]))

  return (
    <>
      <header className="top">
        <span className="brandmark"><Logo /> Second Knock</span>
        <Link to="/desk">Open the delivery desk</Link>
      </header>
      <main className="try">
        <section className={id ? 'intro small' : 'intro'}>
          <h1>A delivery failed. This agent chats with the customer and books it again.</h1>
          {!id && <p>You play the customer. Reply on the phone and watch what gets written to the courier system.</p>}
          <form onSubmit={(e) => { e.preventDefault(); start() }}>
            <div className="setup">
              <label>Why the delivery failed
                <select value={reason} onChange={(e) => setReason(e.target.value)}>
                  {Object.entries(REASONS).map(([code, label]) => <option key={code} value={code}>{label}</option>)}
                </select>
              </label>
              <label>Language
                <select value={language} onChange={(e) => setLanguage(e.target.value)}>
                  {Object.entries(LANGS).map(([code, label]) => <option key={code} value={code}>{label}</option>)}
                </select>
              </label>
              <button className="primary" disabled={starting}>{starting ? 'Starting the chat' : id ? 'Start a new chat' : 'Start the chat'}</button>
            </div>
            <details>
              <summary>Your name, and ways to break the courier system{faults.length > 0 && ` (${faults.length} on)`}</summary>
              <label>Your name<input value={name} maxLength={40} onChange={(e) => setName(e.target.value)} /></label>
              <fieldset>
                <legend>Break the courier system (TMS) on purpose</legend>
                {FAULTS.map(([code, label]) => (
                  <label key={code} className="check"><input type="checkbox" checked={faults.includes(code)} onChange={() => toggle(code)} />{label}</label>
                ))}
              </fieldset>
            </details>
            {error && <Problem error={error} />}
          </form>
          <h2>{id ? 'Watch another example' : 'Or watch an example play by itself'}</h2>
          <div className={id ? 'examples short' : 'examples'}>
            {EXAMPLES.map((e) => (
              <button key={e.title} disabled={starting} aria-pressed={!!id && e === example} onClick={() => start(e)}>
                <strong>{e.title}</strong>
                {!id && <span>{e.shows}</span>}
              </button>
            ))}
          </div>
          {starting ? <p className="shows" role="status">Making a test parcel in the courier system</p> : id && example && <p className="shows">{example.shows}</p>}
        </section>
        <Live key={id ?? 'none'} id={id} steps={example?.steps.map((step) => withDays(step, example.language)) ?? []} reason={params.get('reason') ?? reason} language={params.get('language') ?? language} phone={phone} />
      </main>
    </>
  )
}

const NEXT: Record<string, string> = {
  reminder: 'A reminder was sent. Skip again to get a phone call.',
  call: 'The phone is ringing.',
  desk: 'Sent to the delivery desk. A person takes it from here.',
  nothing: 'There is no follow-up left for this chat.',
}

type LiveProps = { id: string | null; steps: string[]; reason: string; language: string; phone: React.RefObject<HTMLElement | null> }

function Live({ id, steps, reason, language, phone }: LiveProps) {
  const chat = usePoll<Chat>(id && `/api/chat/${id}`, 2000)
  const trace = usePoll<Trace>(id && `/api/chat/${id}/trace`, 1500)
  const [text, setText] = useState('')
  const [pending, setPending] = useState('')
  const [before, setBefore] = useState(0)      // how many messages there were when the pending one was sent
  const [note, setNote] = useState('')
  const [error, setError] = useState<Error>()
  const [callId, setCallId] = useState('')
  const [left, setLeft] = useState(steps)      // what the example still has to say
  const list = useRef<HTMLDivElement>(null)
  const phoneLine = usePoll<{ real_calls: boolean; test_phones_only: boolean }>('/api/voice/status').data
  const data = chat.data
  const call = data?.call
  const ringing = call?.carrier === 'browser' && ['ringing', 'answered'].includes(call.status) ? call.id : ''

  // The call screen stays until the visitor closes it, so the closing line is not cut off when the server says done.
  useEffect(() => {
    if (ringing) setCallId(ringing)
  }, [ringing])

  // The newest step is at the bottom, so the list follows along like a chat does.
  const seen = trace.data?.timeline.length
  useEffect(() => {
    if (list.current) list.current.scrollTop = list.current.scrollHeight
  }, [seen])

  function closeCall() {
    setNote('')
    setCallId('')
    chat.reload()
    trace.reload()
  }

  async function run(action: () => Promise<unknown>) {
    setError(undefined)
    try {
      await action()
      await Promise.all([chat.reload(), trace.reload()])
    } catch (e) {
      setError(e as Error)
      setLeft([])
    }
  }

  async function send(message: string) {
    if (!message.trim() || pending) return
    setPending(message)
    setBefore(data?.messages.length ?? 0)
    setText('')
    setNote('')
    await run(() => api(`/api/chat/${id}/messages`, { text: message }))
    setPending('')
  }

  const done = (kind: string) => trace.data?.writes.filter((w) => w.kind === kind && w.status === 'confirmed').at(-1)
  const settled: Settled = { stopped: !!data?.opted_out, returned: !!done('rto'), slot: String(done('reattempt')?.payload?.slot ?? '') }
  // The server saves a message before the agent has finished with it, so it can arrive here while we still wait.
  const saved = data?.messages.slice(before).some((m) => m.sender === 'customer')
  const skip = () => run(async () => setNote(NEXT[(await api<{ did: string }>(`/api/chat/${id}/skip-wait`, {})).did] ?? ''))

  // An example says its next line once the agent has answered and there was time to read the answer.
  const next = left[0]
  const coming = pending ? left[1] : next      // the line being sent now is already in the chat
  const last = data?.messages.at(-1)
  const playable = !!next && !!data && !pending && !callId
  useEffect(() => {
    if (!playable) return
    const timer = setTimeout(async () => {
      if (next === NO_REPLY) await skip()
      else await send(next)
      setLeft((lines) => lines.slice(1))
    }, Math.min(1500 + 15 * (last?.text.length ?? 0), 4000))
    return () => clearTimeout(timer)
  }, [playable, next, left.length, last?.id])

  return (
    <>
      <section className="phone-column" ref={phone} aria-label="The customer's phone">
        <div className="phone">
          <div className="phone-head">
            <strong>{data?.brand ?? 'Your phone'}</strong>
            <span>{data ? `${data.item}, ${rupees(data.amount)} ${data.pays_online ? 'to pay online' : 'cash on delivery'}` : 'The customer sees only this'}</span>
          </div>
          {!id && <p className="phone-empty">Press <b>Start the chat</b> or pick an example. The first message arrives here, as it would on the customer's phone.</p>}
          {id && !data && !chat.error && <p className="phone-empty" role="status">Opening the chat</p>}
          {id && !data && chat.error && <div className="phone-empty"><Problem error={chat.error} retry={chat.reload} /><p>Or start a new chat from the form.</p></div>}
          {data && <Bubbles messages={data.messages} mine="customer" pending={saved ? '' : pending} working={!!pending} />}
          {data && (
            <div className="composer">
              {data.opted_out && !coming && <p className="note">This customer said STOP, so they get no more messages.</p>}
              {coming ? (
                <div className="playing">
                  <p role="status">{coming === NO_REPLY ? <>Next: the customer <b>does not reply</b></> : <>Next: <b dir="auto">{coming}</b></>}</p>
                  <button onClick={() => setLeft([])}>Stop and reply myself</button>
                </div>
              ) : (
                <>
                  <div className="suggestions" aria-label="Suggested replies">
                    {suggestions(data.asking, reason, language, data.pays_online, settled).map((s) => <button key={s} disabled={!!pending} onClick={() => send(s)}>{s}</button>)}
                  </div>
                  <form onSubmit={(e) => { e.preventDefault(); send(text) }}>
                    <input aria-label="Your reply" placeholder="Type any reply" value={text} onChange={(e) => setText(e.target.value)} />
                    <button className="primary" disabled={!!pending || !text.trim()}>Send</button>
                  </form>
                </>
              )}
            </div>
          )}
          {callId && data && <div className="call-over"><CallScreen callId={callId} brand={data.brand} onEnded={closeCall} /></div>}
        </div>
        {data && !coming && data.status === 'waiting' && !data.human && <button onClick={skip} disabled={!!pending || !!callId}>Customer does not reply: skip the wait</button>}
        <p className="note" role="status">{note === NEXT.call && call?.status !== 'ringing' ? '' : note}</p>
        {phoneLine?.real_calls && data?.status === 'waiting' && !data.human && <RingMe id={id!} oursOnly={phoneLine.test_phones_only} onCalled={() => setCallId('')} />}
        {error && <Problem error={error} />}
      </section>
      <section className="behind" aria-labelledby="behind-title">
        <h2 id="behind-title">What is happening behind the chat</h2>
        {!id && <Preview />}
        {id && trace.error && <Problem error={trace.error} retry={trace.reload} />}
        {trace.data && (
          <>
            {trace.data.writes.length > 0 && (
              <table className="writes">
                <thead><tr><th>Change in the courier system</th><th className="num">Times sent</th><th>Result</th></tr></thead>
                <tbody>
                  {trace.data.writes.map((w, i) => (
                    <tr key={i}>
                      <td>{ACTIONS[w.kind] ?? w.kind}</td>
                      <td className="num">{w.attempts}</td>
                      <td className={w.status === 'confirmed' ? 'ok' : w.status === 'rejected' ? 'signal' : 'warn'}>
                        {w.status === 'confirmed' ? 'Done once' : w.status === 'rejected' ? 'Refused' : 'Still checking'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            <p className="desk-link"><Link to={`/desk/parcel/${id}`}>See this parcel on the delivery desk</Link></p>
            <div className="steps" ref={list} tabIndex={0} role="region" aria-label="Steps so far"><Timeline entries={trace.data.timeline} /></div>
            {trace.data.reading.length > 0 && (
              <details className="reading">
                <summary>What the agent understood from each reply</summary>
                {trace.data.reading.map((r, i) => <Facts key={i} data={r} />)}
              </details>
            )}
          </>
        )}
      </section>
    </>
  )
}

// Shown only when the server can place real calls.
function RingMe({ id, oursOnly, onCalled }: { id: string; oursOnly: boolean; onCalled: () => void }) {
  const [phone, setPhone] = useState('')
  const [consent, setConsent] = useState(false)
  const [sent, setSent] = useState(false)
  const [error, setError] = useState<Error>()

  async function ring(event: FormEvent) {
    event.preventDefault()
    setSent(false)
    setError(undefined)
    try {
      await api('/api/voice/ring-me', { conversation_id: id, phone, consent })
      setSent(true)
      onCalled() // the server ends the browser call, so one phone rings at a time
    } catch (e) {
      setError(e as Error)
    }
  }

  return (
    <form className="ringme" onSubmit={ring}>
      <label>Or get the call on your own phone<input type="tel" required placeholder="10 digit mobile number" value={phone} onChange={(e) => setPhone(e.target.value)} /></label>
      <label className="check"><input type="checkbox" required checked={consent} onChange={(e) => setConsent(e.target.checked)} />I agree to one automated call on this number</label>
      <button>Ring my phone</button>
      {oursOnly && <p className="muted">This phone line is a trial. It rings only our own test phone, so please use the call in your browser.</p>}
      {sent && <p role="status">Calling your phone now.</p>}
      {error && <Problem error={error} />}
    </form>
  )
}

function Preview() {
  return (
    <>
      <p className="muted">Every step shows here as it happens. In "The courier system loses an answer" you will see this:</p>
      <ol className="timeline example">
        {[
          ['', 'Booking sent to the courier system'],
          ['warn', 'No answer came back'],
          ['warn', 'Checked the parcel before sending again'],
          ['ok', 'It was already booked. Booked once, not twice'],
        ].map(([kind, title], i) => <li key={title} className={kind}><time>{i + 1}</time><div><strong>{title}</strong></div></li>)}
      </ol>
    </>
  )
}
