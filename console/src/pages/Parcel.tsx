// One parcel: the chat on one side, facts and history on the other.
import { FormEvent, useState } from 'react'
import { Link, useOutletContext, useParams } from 'react-router-dom'
import { api, Detail, Replayed, usePoll } from '../api'
import { Bubbles, Facts, Problem, Timeline } from '../ui'
import { ACTIONS, day, LANGS, plain, reasonName, rupees, STATUSES, when } from '../words'
import Actions from './Actions'

export default function Parcel() {
  const { conversationId } = useParams()
  const me = useOutletContext<string>()
  const base = `/api/desk/conversations/${conversationId}`
  const { data, error, reload } = usePoll<Detail>(base, 3000)
  const [tab, setTab] = useState('chat')
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [failed, setFailed] = useState<Error>()
  const [english, setEnglish] = useState(false)
  const [untranslated, setUntranslated] = useState('')
  const [translated, setTranslated] = useState<{ from: string; to: string }>()

  if (!data) {
    return (
      <main className="page">
        <Link to="/desk">Back to parcels</Link>
        {error ? <Problem error={error} retry={reload} /> : <p role="status">Opening the parcel</p>}
      </main>
    )
  }
  const { parcel } = data
  const foreign = parcel.language !== 'en' && data.messages.length > 0
  const mine = parcel.human && parcel.taken_by === me
  const colleague = parcel.human && !mine ? parcel.taken_by ?? 'A colleague' : ''

  /** Returns what went wrong in the server's words, or '' when it worked. */
  async function post(path: string, body: unknown) {
    setBusy(true)
    setFailed(undefined)
    try {
      await api(base + path, body)
      await reload()
      return ''
    } catch (e) {
      setFailed(e as Error)
      return (e as Error).message
    } finally {
      setBusy(false)
    }
  }

  /** Our own sentences come with an English version. What the customer wrote is translated when somebody asks for it. */
  function showEnglish() {
    setEnglish(!english)
    setUntranslated('')
    if (!english && data?.messages.some((m) => m.sender === 'customer' && !m.english)) {
      setUntranslated('Translating what the customer wrote')
      api(`${base}/english`, {}).then(reload).then(() => setUntranslated(''), (e: Error) => setUntranslated(e.message))
    }
  }

  async function reply(event: FormEvent) {
    event.preventDefault()
    if (!(await post('/reply', { text: text.trim() }))) setText('')
  }

  /** The person writes English and reads the translation before anything goes out. */
  async function translate() {
    setBusy(true)
    setFailed(undefined)
    try {
      const { text: to } = await api<{ text: string }>(`${base}/translate`, { text: text.trim() })
      setTranslated({ from: text.trim(), to })
      setText(to)
    } catch (e) {
      setFailed(e as Error)
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="page parcel">
      <div className="parcel-head">
        <Link to="/desk">Back to parcels</Link>
        <h1>{parcel.customer}, {parcel.brand}</h1>
        <span className={parcel.status === 'desk' ? 'signal' : parcel.status === 'resolved' ? 'ok' : 'muted'}>
          {mine ? 'With you' : colleague ? `With ${colleague}` : STATUSES[parcel.status] ?? plain(parcel.status)}
          {parcel.status === 'desk' && parcel.desk_reason && `: ${plain(parcel.desk_reason)}`}
        </span>
        {parcel.source === 'try' && (
          <a href={`/?${new URLSearchParams({ chat: conversationId!, reason: parcel.reason, language: parcel.language ?? 'en' })}`} target="_blank" rel="noreferrer">Open the customer's phone</a>
        )}
        <button className={parcel.human ? '' : 'primary'} disabled={busy} onClick={() => post('/takeover', { on: !mine, force: !!colleague })}>
          {mine ? 'Hand back to the agent' : colleague ? `Take over from ${colleague}` : 'Take over'}
        </button>
      </div>
      {error && <Problem error={error} retry={reload} />}
      {failed && <Problem error={failed} />}
      <div className="tabs narrow-only">
        {['chat', 'details'].map((t) => <button key={t} aria-current={tab === t ? 'page' : undefined} onClick={() => setTab(t)}>{plain(t)}</button>)}
      </div>
      <div className="split" data-tab={tab}>
        <section className="chat-pane" aria-label="Chat">
          {foreign && (
            <p className="chat-tools">
              <button aria-pressed={english} onClick={showEnglish}>{english ? 'Hide the English version' : 'Show in English'}</button>
              {english && <small className="muted" role="status">{untranslated || 'Customer messages are translated by AI, with private details hidden.'}</small>}
            </p>
          )}
          <Bubbles messages={data.messages} mine="desk" why english={english} />
          {parcel.opted_out ? (
            <p className="muted composer">This customer said STOP, so nobody can message them. You can still change the parcel, and call them if they asked for it.</p>
          ) : mine ? (
            <form className="composer" onSubmit={reply}>
              <div className="ready" role="group" aria-label="Ready-made replies">
                {data.ready_replies.map((r) => <button type="button" key={r.label} title={r.text} onClick={() => setText(r.text)}>{r.label}</button>)}
              </div>
              <textarea aria-label="Reply to the customer" rows={2} value={text} onChange={(e) => setText(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); e.currentTarget.form?.requestSubmit() } }}
                placeholder={foreign ? `Reply in ${LANGS[parcel.language]}, or write English and translate it` : 'Reply to the customer'} />
              {foreign && /[a-z]{2}/i.test(text) && text !== translated?.to && !data.ready_replies.some((r) => r.text === text) && (
                <button type="button" disabled={busy} onClick={translate}>Translate to {LANGS[parcel.language]}</button>
              )}
              <button className="primary" disabled={busy || !text.trim()}>Send</button>
              {text && text === translated?.to && <small className="muted" role="status">Translated by AI. Nothing is sent until you press Send. You wrote: {translated.from}</small>}
            </form>
          ) : (
            <p className="muted composer">
              {colleague ? `${colleague} is looking after this customer. Take over only if you agreed on it.` : parcel.status === 'desk'
                ? 'This customer is waiting for a person. Take over to write to them.'
                : 'The agent is replying. Take over to write to the customer yourself.'}
            </p>
          )}
        </section>
        <section className="details-pane" aria-label="Details">
          {!colleague && <Actions detail={data} busy={busy} write={async (kind, payload) => {
            // The server only accepts changes from the person who has the chat.
            const problem = parcel.human ? '' : await post('/takeover', { on: true })
            return problem || post('/write', { kind, payload })
          }} />}
          {failed && <Problem error={failed} />}
          <h2>Parcel</h2>
          <dl className="grid">
            {[
              ['Parcel number', parcel.awb], ['Item', parcel.item], ['Amount', `${rupees(parcel.amount)}, ${parcel.payment_mode !== 'COD' ? plain(parcel.payment_mode) : data.writes.some((write) => write.kind === 'prepaid' && write.status === 'confirmed') ? 'online, by payment link' : 'cash on delivery'}`],
              ['Why it failed', reasonName(parcel.reason)], ['Courier note', parcel.remark], ['Delivery attempt', parcel.attempt_no],
              ['Phone', parcel.phone_masked], ['Language', LANGS[parcel.language] ?? parcel.language],
              ['Booked', parcel.booked ? `${day(parcel.booked.date)}, ${parcel.booked.slot}` : 'Not yet'], ['AI and message cost', rupees(data.cost_inr)],
            ].map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
            <div><dt>Address</dt><dd>{typeof parcel.address === 'string' ? parcel.address : Object.values(parcel.address ?? {}).filter(Boolean).join(', ')}</dd></div>
          </dl>
          {data.writes.length > 0 && (
            <>
              <h2>Changes sent to the courier system</h2>
              <ul className="write-list">
                {data.writes.map((w) => (
                  <li key={w.id}>
                    <strong>{ACTIONS[w.kind] ?? w.kind}</strong>
                    <span className={w.status === 'confirmed' ? 'ok' : w.status === 'rejected' ? 'signal' : 'warn'}> {plain(w.status)}</span>
                    <small>Sent {w.attempts === 1 ? 'once' : `${w.attempts} times`} by {w.by === 'desk' ? 'the desk' : 'the agent'}{w.error && `. ${w.error}`}</small>
                    <Facts data={w.payload} />
                  </li>
                ))}
              </ul>
            </>
          )}
          <h2>History</h2>
          <Timeline entries={data.timeline} />
          <Review base={base} name={`${reasonName(parcel.reason)}, ${LANGS[parcel.language] ?? parcel.language}, ${when(parcel.first_seen_at)}`} />
        </section>
      </div>
    </main>
  )
}

function Review({ base, name }: { base: string; name: string }) {
  const [result, setResult] = useState<Replayed>()
  const [title, setTitle] = useState(name)
  const [note, setNote] = useState('')
  const [error, setError] = useState<Error>()
  const [busy, setBusy] = useState(false)

  async function run(action: () => Promise<void>) {
    setError(undefined)
    setNote('')
    setBusy(true)
    await action().catch(setError)
    setBusy(false)
  }
  const replay = () => run(async () => setResult(await api<Replayed>(`${base}/replay`, {})))
  const keep = (event: FormEvent) => {
    event.preventDefault()
    run(async () => {
      await api(`${base}/keep`, { name: title.trim() })
      setNote('Saved. The agent must now pass this conversation every time it is tested.')
    })
  }
  const changed = result?.turns.filter((t) => !t.same).length

  return (
    <div className="review">
      <h2>Check the agent's work</h2>
      <p className="muted">Replay runs the same customer messages through today's code. Nothing is sent to the customer or the courier system.</p>
      <button disabled={busy} onClick={replay}>{busy ? 'Working…' : "Replay with today's code"}</button>
      {result && (
        <>
          <p role="status" className={changed ? 'warn' : 'ok'}>
            {changed ? `${changed} of ${result.turns.length} replies would be different today.` : 'Today the agent would do exactly the same.'}
          </p>
          <ol className="replay">
            {result.turns.map((turn, i) => (
              <li key={i}>
                <strong dir="auto">{turn.text}</strong>
                {turn.same ? <Facts data={turn.now} /> : (
                  <div className="compare"><div><small>Then</small><Facts data={turn.then} /></div><div><small>Now</small><Facts data={turn.now} /></div></div>
                )}
              </li>
            ))}
          </ol>
        </>
      )}
      <form className="keep" onSubmit={keep}>
        <label>Name for this test<input required value={title} onChange={(e) => setTitle(e.target.value)} /></label>
        <button disabled={busy}>Keep as a test</button>
      </form>
      <p className="ok" role="status">{note}</p>
      {error && <Problem error={error} />}
    </div>
  )
}
