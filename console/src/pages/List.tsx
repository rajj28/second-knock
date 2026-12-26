// The queue: views, filters and rows. The address bar holds the filters.
import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { api, Parcels, Row, usePoll } from '../api'
import { keepPlaces } from '../order'
import { Problem } from '../ui'
import { age, day, LANGS, plain, reasonName, REASONS, rupees, STATUSES } from '../words'

const VIEWS = [['needs_person', 'Needs a person'], ['waiting', 'Waiting'], ['resolved', 'Resolved'], ['closed', 'Closed'], ['not_messaged', 'Not messaged'], ['all', 'All']]

/** The server's order, the same as in the sheet. Only while the pointer or the keyboard is on the list do rows keep their
 *  place, so that nobody opens the wrong customer. `catchUp` takes the server's order at once. */
function useSteadyRows(rows: Row[], key: string, reload: () => void) {
  const list = useRef<HTMLDivElement>(null)
  const shown = useRef<{ key: string; ids: string[] }>({ key: '', ids: [] })
  const inUse = shown.current.key === key && list.current?.matches(':hover, :focus-within')
  const sorted = keepPlaces(rows, inUse ? shown.current.ids : [])
  if (rows.length) shown.current = { key, ids: sorted.map((r) => r.ndr_id) }
  const catchUp = () => {
    shown.current = { key: '', ids: [] }
    reload()
  }
  return { list, rows: sorted, catchUp }
}

export default function List() {
  const [params, setParams] = useSearchParams()
  const view = params.get('view') ?? 'needs_person'
  const query = new URLSearchParams(params)
  query.set('view', view)
  const { data, error, reload } = usePoll<Parcels>(`/api/desk/parcels?${query}`, 4000)
  // The tab counts and brand names should not blink while a new filter loads.
  const last = useRef<Parcels>(undefined)
  if (data) last.current = data
  // With nothing to do, the desk opens on all parcels: an empty first list tells nobody anything.
  const opened = useRef(false)
  useEffect(() => {
    if (!data || opened.current) return
    opened.current = true
    if (!params.get('view') && !data.counts.needs_person) set('view', 'all', true)
  }, [data])
  const { list, rows, catchUp } = useSteadyRows(data?.rows ?? [], query.toString(), reload)

  function set(key: string, value: string, replace = key === 'q') {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    if (key !== 'page') next.delete('page')
    setParams(next, { replace })
  }

  const filtered = ['reason', 'brand', 'language', 'q'].some((k) => params.get(k))
  const select = (key: string, label: string, options: [string, string][]) => (
    <select aria-label={label} value={params.get(key) ?? ''} onChange={(e) => set(key, e.target.value)}>
      <option value="">{label}: any</option>
      {options.map(([value, text]) => <option key={value} value={value}>{text}</option>)}
    </select>
  )

  return (
    <main className="page">
      <h1 className="hidden">Parcels</h1>
      <nav className="tabs" aria-label="Views">
        {VIEWS.map(([key, label]) => (
          <button key={key} aria-current={view === key ? 'page' : undefined} onClick={() => set('view', key)}>
            {label} <span className={key === 'needs_person' && last.current?.counts[key] ? 'count signal' : 'count'}>{last.current?.counts[key] ?? ''}</span>
          </button>
        ))}
      </nav>
      <div className="filters">
        <input type="search" aria-label="Search by name, parcel number or city" placeholder="Search name, parcel number or city" value={params.get('q') ?? ''} onChange={(e) => set('q', e.target.value)} />
        {select('reason', 'Reason', Object.entries(REASONS))}
        {select('brand', 'Brand', (last.current?.brands ?? []).map((b) => [b, b]))}
        {select('language', 'Language', Object.entries(LANGS))}
        {!!data?.total && <a href={`/api/desk/parcels.csv?${query}`} download onClick={catchUp} title="Without names, phone numbers and addresses">Download as CSV</a>}
      </div>
      {error && <Problem error={error} retry={reload} />}
      {!data && !error && <p role="status">Loading parcels</p>}
      {data && !rows.length && (
        <p className="empty">
          {filtered ? 'No parcels match these filters. Clear the search or choose "any".'
            : view === 'needs_person' ? 'No one needs you right now. New cases appear here on their own.'
              : <>No parcels here yet. <Link to="/">Start a test chat</Link> to make one.</>}
        </p>
      )}
      {view === 'needs_person' && rows.length > 1 && (
        <p className="muted order">First the customers who need an answer from you, the longest wait on top. Below them those who went quiet, the newest on top.</p>
      )}
      {view === 'not_messaged' && rows.length > 0 && (
        <p className="muted order">Nobody has messaged these customers. The agent starts by itself only when a failure is under 14 hours old, so with older ones you decide. The newest is on top, those the courier has closed come last.</p>
      )}
      <div ref={list} onPointerLeave={reload} onBlur={reload}>
        {rows.length > 0 && <ul className="rows">
          <li className="row head" aria-hidden="true">
            <span>Customer</span><span>Parcel</span><span>Why it failed</span><span>Where it stands</span><span>Last message</span><span className="num">Open for</span>
          </li>
          {rows.map((row) => <ParcelRow key={row.ndr_id} row={row} />)}
        </ul>}
      </div>
      {data && data.pages > 1 && (
        <div className="pager">
          <button disabled={data.page <= 1} onClick={() => set('page', String(data.page - 1))}>Previous</button>
          <span>Page {data.page} of {data.pages}</span>
          <button disabled={data.page >= data.pages} onClick={() => set('page', String(data.page + 1))}>Next</button>
        </div>
      )}
    </main>
  )
}

function ParcelRow({ row }: { row: Row }) {
  const [state, setState] = useState<'' | 'starting' | Error>('')
  const go = useNavigate()

  async function start() {
    setState('starting')
    try {
      const chat = await api<{ conversation_id: string }>(`/api/desk/parcels/${encodeURIComponent(row.ndr_id)}/start`, {})
      go(`/desk/parcel/${chat.conversation_id}`)
    } catch (e) {
      setState(e as Error)
    }
  }
  const needs = row.status === 'desk' || (row.human && row.status === 'waiting')
  const detail = needs ? plain(row.desk_reason)
    : row.booked ? `${day(row.booked.date)}, ${row.booked.slot}`
      : row.arm === 'control' ? 'Worked by hand (control group)' : plain(row.outcome)
  const cells = (
    <>
      <span className="customer"><strong>{row.customer}</strong><small>{row.city}, {row.language ? LANGS[row.language] ?? row.language : 'language unknown'}</small></span>
      <span><span>{row.brand}, {rupees(row.amount)}</span><small>{row.item}</small></span>
      <span>{reasonName(row.reason)}</span>
      <span className="state">
        {row.conversation_id || row.status === 'closed_elsewhere'
          ? <b className={needs ? 'signal' : row.status === 'resolved' ? 'ok' : ''}>{row.human ? `With ${row.taken_by ?? 'a person'}` : STATUSES[row.status] ?? plain(row.status)}</b>
          : <button disabled={state === 'starting'} onClick={start}>{state === 'starting' ? 'Messaging' : 'Message them'}</button>}
        <small>{detail}</small>
      </span>
      <span className="last" dir="auto">{row.last_message ? `${row.last_message.sender === 'customer' ? '' : 'Us: '}${row.last_message.text}` : 'No message yet'}</span>
      <span className="num">{age(row.minutes_open)}</span>
    </>
  )
  return (
    <li>
      {row.conversation_id
        ? <Link className={needs ? 'row needs' : 'row'} to={`/desk/parcel/${row.conversation_id}`}>{cells}</Link>
        : <div className="row">{cells}</div>}
      {state instanceof Error && <Problem error={state} />}
    </li>
  )
}
