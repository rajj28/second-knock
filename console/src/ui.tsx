// Pieces used on more than one screen.
import { Component, useEffect, useRef, type ReactNode } from 'react'
import type { Entry, Message } from './api'
import { plain, time, when, withDays } from './words'

export function Problem({ error, retry }: { error: Error; retry?: () => void }) {
  return (
    <p className="problem" role="alert">
      {error.message} {retry && <button className="link" onClick={retry}>Try again</button>}
    </p>
  )
}

/** Instead of a white page when something in our own code goes wrong. */
export class Fallback extends Component<{ children: ReactNode }, { error?: Error }> {
  state: { error?: Error } = {}
  static getDerivedStateFromError(error: Error) { return { error } }
  render() {
    if (!this.state.error) return this.props.children
    return (
      <main className="page">
        <h1>This page could not be shown</h1>
        <p>Chats and bookings are saved. Load the page again, or <a href="/">go to the start</a>.</p>
        <p><button className="primary" onClick={() => location.reload()}>Load the page again</button></p>
        <p className="muted">{this.state.error.message}</p>
      </main>
    )
  }
}

/** Chat bubbles. `mine` is whoever is looking: their messages sit on the right. */
export function Bubbles({ messages, mine, pending, working, why, english }: { messages: Message[]; mine: 'customer' | 'desk'; pending?: string; working?: boolean; why?: boolean; english?: boolean }) {
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (box.current) box.current.scrollTop = box.current.scrollHeight
  }, [messages.length, pending, working, english && messages.filter((m) => m.english).length])
  useEffect(() => {                                        // The last message stays in view when the reply box below it grows
    const el = box.current
    if (!el) return
    let height = el.clientHeight
    const watch = new ResizeObserver(() => {
      if (el.scrollHeight - el.scrollTop - height < 9) el.scrollTop = el.scrollHeight
      height = el.clientHeight
    })
    watch.observe(el)
    return () => watch.disconnect()
  }, [])
  return (
    <div className="bubbles" ref={box} role="log" aria-label="Chat messages" tabIndex={0}>
      {messages.map((m) => (
        <div key={m.id} className={`bubble from-${m.sender} ${(mine === 'customer') === (m.sender === 'customer') ? 'right' : ''}`}>
          {m.sender === 'desk' && <strong>Delivery desk</strong>}
          <p dir="auto">{m.text}</p>
          {english && m.english && m.english !== m.text && <p className="english" lang="en">{m.english}</p>}
          <time dateTime={m.at}>{time(m.at)}</time>
          {why && m.sender === 'customer' && m.why && Object.keys(m.why).length > 0 && (
            <details>
              <summary>Why</summary>
              <Facts data={m.why} />
            </details>
          )}
        </div>
      ))}
      {pending && <div className="bubble from-customer right"><p dir="auto">{pending}</p></div>}
      {working && <p className="working" role="status">The agent is working on it</p>}
    </div>
  )
}

const LABELS: Record<string, string> = { read: 'What we read', decided: 'What we decided', model_saw: 'What the AI model saw (private details hidden)', reader: 'Who read it', text: 'Customer wrote' }
const READERS: Record<string, string> = { rules: 'Fixed rules', model: 'AI model' }

/** Any nested data as a readable list, so new fields from the server still show. */
export function Facts({ data }: { data: unknown }) {
  if (data === null || data === undefined || data === '') return <span className="muted">none</span>
  if (Array.isArray(data)) {
    if (!data.length) return <span className="muted">none</span>
    return <ul>{data.map((item, i) => <li key={i}><Facts data={item} /></li>)}</ul>
  }
  if (typeof data !== 'object') return <span dir="auto">{typeof data === 'boolean' ? (data ? 'yes' : 'no') : withDays(String(data))}</span>
  const shown = Object.entries(data).filter(([, v]) => v !== '' && v !== null && v !== false && !(typeof v === 'object' && !Object.keys(v as object).length))
  return (
    <dl className="facts">
      {shown.map(([key, value]) => (
        <div key={key}>
          <dt>{LABELS[key] ?? plain(key)}</dt>
          <dd><Facts data={key === 'reader' ? READERS[String(value)] ?? value : value} /></dd>
        </div>
      ))}
    </dl>
  )
}

const tone = (kind: string) =>
  ['WRITE_CONFIRMED', 'RESOLVED'].includes(kind) ? 'ok'
    : ['WRITE_UNCLEAR', 'WRITE_CHECKED', 'PINCODE_REJECTED', 'REMINDER_SENT', 'CALL_STARTED'].includes(kind) ? 'warn'
      : ['WRITE_REJECTED', 'SENT_TO_DESK', 'OPTED_OUT', 'REFUSED_AT_STOP', 'NOBODY_CAME', 'UPSET', 'MISSING_PARCEL', 'EXTRA_MONEY', 'RUDE_RIDER', 'TOLD_TO_COLLECT', 'COMPLAINT'].includes(kind) ? 'signal' : ''

export function Timeline({ entries }: { entries: Entry[] }) {
  return (
    <ol className="timeline">
      {entries.map((e, i) => (
        <li key={i} className={tone(e.kind)}>
          <time dateTime={e.at}>{when(e.at)}</time>
          <div>
            <strong>{e.title}</strong>
            {e.source === 'tms' && <span className="tag">Courier system record</span>}
            {typeof e.detail === 'string' ? <p>{withDays(e.detail)}</p> : e.detail ? <Facts data={e.detail} /> : null}
          </div>
        </li>
      ))}
    </ol>
  )
}

export const Logo = () => (
  <svg width="20" height="20" viewBox="0 0 16 16" aria-hidden="true">
    <rect width="16" height="16" rx="3" fill="var(--accent)" />
    <path d="M4 8.5l2.5 2.5L12 5.5" stroke="var(--on-accent)" strokeWidth="2" fill="none" />
  </svg>
)
