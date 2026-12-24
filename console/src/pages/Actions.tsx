// Changes a desk agent can make. Each one is filled in, then repeated back exactly before it is written.
import { FormEvent, useRef, useState } from 'react'
import type { Detail, Payload } from '../api'
import { Facts } from '../ui'
import { ACTIONS, day, deliveryDays } from '../words'

type Props = { detail: Detail; write: (kind: string, payload: Payload) => Promise<string>; busy: boolean }

export default function Actions({ detail, write, busy }: Props) {
  const [kind, setKind] = useState('')
  const [payload, setPayload] = useState<Record<string, string>>({})
  const [checking, setChecking] = useState(false)
  const dialog = useRef<HTMLDialogElement>(null)
  const days = deliveryDays()
  const [error, setError] = useState('')
  const replaces = detail.parcel.booked && (kind === 'reattempt' || kind === 'rto') ? detail.parcel.booked : null

  function open(next: string) {
    const proposed = detail.proposal.find((p) => p.kind === next)?.payload as Record<string, string> | undefined
    const address = typeof detail.parcel.address === 'object' ? (detail.parcel.address as Record<string, string>) : {}
    const start: Record<string, Record<string, string>> = {
      reattempt: { date: days[0]?.iso ?? '', slot: days[0]?.slots[0] ?? '', note: '' },
      address: { line1: address.line1 ?? '', landmark: address.landmark ?? '', city: address.city ?? '', pincode: address.pincode ?? '' },
      prepaid: { mode: 'prepaid' },
      rto: { reason: '' },
    }
    setKind(next)
    setPayload({ ...start[next], ...proposed })
    setError('')
    setChecking(next === 'prepaid')
    dialog.current?.showModal()
  }

  const field = (name: string, label: string, extra: React.InputHTMLAttributes<HTMLInputElement> = {}) => (
    <label>{label}<input value={payload[name] ?? ''} onChange={(e) => setPayload({ ...payload, [name]: e.target.value })} {...extra} /></label>
  )

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (!checking) return setChecking(true)
    // The server refuses to overwrite a booking unless we say we mean to.
    const problem = await write(kind, replaces ? { ...payload, replace: true } : payload)
    setError(problem)
    if (!problem) dialog.current?.close()
  }

  const slots = days.find((d) => d.iso === payload.date)?.slots ?? []
  const done = (what: string) => detail.writes.some((w) => w.kind === what && w.status === 'confirmed')
  if (done('rto')) return <p className="muted">This parcel is on its way back to the seller, so nothing more can be changed.</p>

  return (
    <div className="actions">
      {['reattempt', 'address', 'prepaid', 'rto'].filter((k) => k !== 'prepaid' || (detail.parcel.payment_mode === 'COD' && !done('prepaid'))).map((k) => <button key={k} onClick={() => open(k)}>{ACTIONS[k]}</button>)}
      <dialog ref={dialog} aria-labelledby="action-title">
        <form onSubmit={submit}>
          <h2 id="action-title">{ACTIONS[kind]}</h2>
          {checking ? (
            <>
              <p>This will be written to the courier system for parcel <b>{detail.parcel.awb}</b>:</p>
              <Facts data={payload} />
              {replaces && <p className="warn">This replaces the old booking for {day(replaces.date)}, {replaces.slot}.</p>}
              {!detail.parcel.human && <p>You will also take over this chat, so the agent stops replying.</p>}
              {kind === 'rto' && <p className="signal">The parcel goes back to the seller. This cannot be undone here.</p>}
              {kind === 'prepaid' && <p>The customer gets a link and pays online instead of cash.</p>}
            </>
          ) : kind === 'reattempt' ? (
            <>
              <label>Day
                <select value={payload.date} onChange={(e) => setPayload({ ...payload, date: e.target.value, slot: days.find((d) => d.iso === e.target.value)!.slots[0] })}>
                  {days.map((d) => <option key={d.iso} value={d.iso}>{day(d.iso)}</option>)}
                </select>
              </label>
              <label>Time of day
                <select value={payload.slot} onChange={(e) => setPayload({ ...payload, slot: e.target.value })}>
                  {slots.map((s) => <option key={s}>{s}</option>)}
                </select>
              </label>
              {field('note', 'Note for the rider (optional)')}
            </>
          ) : kind === 'address' ? (
            <>
              {field('line1', 'House and street', { required: true, minLength: 5 })}
              {field('landmark', 'Landmark (optional)')}
              {field('city', 'City', { required: true })}
              {field('pincode', 'Pincode', { required: true, pattern: '[1-9][0-9]{5}', inputMode: 'numeric', title: 'Six digits' })}
            </>
          ) : field('reason', 'Why is it going back', { required: true })}
          {error && <p className="signal" role="alert">{error}</p>}
          <div className="dialog-buttons">
            <button type="button" onClick={() => dialog.current?.close()}>Cancel</button>
            {checking && kind !== 'prepaid' && <button type="button" onClick={() => setChecking(false)}>Change</button>}
            <button className="primary" disabled={busy}>{checking ? 'Write it' : 'Check before writing'}</button>
          </div>
        </form>
      </dialog>
    </div>
  )
}
