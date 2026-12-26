// What the agent has achieved, the pilot against the control group, and test results.
import { ReactNode, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, Metrics, Pilot, Split, usePoll } from '../api'
import { Problem } from '../ui'
import { age, LANGS, plain, reasonName, rupees } from '../words'
import Evals, { EvalRun } from './Evals'

// A share of nothing is unknown, not 0%.
const percent = (part: number, whole: number) => (whole ? `${Math.round((part / whole) * 100)}%` : '–')
const width = (part: number, whole: number) => `${whole ? (part / whole) * 100 : 0}%`
const minutes = (value: number | null) => (value === null ? 'No data yet' : value < 1 ? 'Under 1 min' : age(value))

function headline(m: Metrics): [string, string, string][] {
  return [
    ['Resolved', `${m.resolved}`, 'Parcels settled: a chat marked resolved, or a confirmed return.'],
    ['Time to resolve', minutes(m.median_minutes_to_resolve), `Middle value, from the failed delivery to the confirmed outcome. Nine in ten took at most: ${minutes(m.nine_in_ten_minutes_to_resolve)}. Only failures since the agent was switched on, without chats from the test page.`],
    ['Time to first message', minutes(m.median_minutes_to_first_message), `Middle value, from the failed delivery. Failures between 8 AM and 9 PM: ${minutes(m.median_minutes_to_first_message_day_failures)}. Target: 30 min.`],
    ['Cost per rescue', m.cost_per_rescue_inr === null ? 'No data yet' : rupees(m.cost_per_rescue_inr), 'AI, message and call cost divided by rescued parcels.'],
    ['Double bookings', `${m.double_bookings}`, 'Parcels booked more than once by us. This must stay at zero.'],
    ['Needs a person', `${m.needs_person}`, 'Chats waiting for the delivery desk.'],
    ['Returned', `${m.returned}`, 'Parcels the customer asked to send back.'],
    ['Asked us to stop', `${m.opted_out}`, 'Customers who opted out. They get no more messages.'],
    ['Nobody came', `${m.nobody_came}`, 'Customers who say the rider never visited.'],
    ['Rider complaints', `${m.complaints}`, 'Rude, asked for extra money, told to fetch the parcel, or marked as delivered by mistake.'],
  ]
}

// From the first message to the new booking. A short bar shows where customers get lost.
function Funnel({ m }: { m: Metrics }) {
  const steps: [string, number, ReactNode][] = [
    ['Messaged', m.contacted, <>Out of {m.received} failed deliveries received. Those over 14 hours old when they came in are <Link to="/desk?view=not_messaged">left to the desk</Link>.</>],
    ['Replied', m.replied, `${percent(m.replied, m.contacted)} of those messaged, by chat or on a call.`],
    ['Rescued', m.rescued, `${percent(m.rescued, m.contacted)} of those messaged have a new delivery booked. It still has to be delivered.`],
  ]
  return (
    <ol className="funnel">
      {steps.map(([label, count, meaning]) => (
        <li key={label}>
          <span>{label}</span><b>{count}</b>
          <div className="bar full" aria-hidden="true"><div style={{ width: width(count, m.contacted) }} /></div>
          <span className="muted">{meaning}</span>
        </li>
      ))}
    </ol>
  )
}

export default function Results() {
  const metrics = usePoll<Metrics>('/api/desk/metrics?days=7', 15000)
  const pilot = usePoll<Pilot>('/api/desk/pilot', 15000)
  const evals = usePoll<EvalRun>('/api/desk/evals')
  const m = metrics.data
  const [failed, setFailed] = useState<Error>()

  const [asking, setAsking] = useState(false)
  const brands = pilot.data?.brands ?? []
  const working = brands.filter((b) => b.agent.parcels || b.control.parcels)
  const idle = brands.filter((b) => !working.includes(b))

  async function pause(paused: boolean) {
    setAsking(false)
    setFailed(undefined)
    await api('/api/desk/pilot', { paused }).then(pilot.reload, setFailed)
  }

  return (
    <main className="page results">
      <h1>Results, last 7 days</h1>
      {metrics.error && <Problem error={metrics.error} retry={metrics.reload} />}
      {!m && !metrics.error && <p role="status">Adding up the numbers</p>}
      {m && m.simulated > 0 && <p className="simulated">These numbers include {m.simulated} simulated customers. They are not real delivery results.</p>}
      {m && m.received === 0 && <p className="empty">No failed deliveries in this period yet. Numbers appear once parcels arrive.</p>}
      {m && (
        <>
          <Funnel m={m} />
          <dl className="numbers">
            {headline(m).map(([label, value, meaning]) => (
              <div key={label}>
                <dt>{label}</dt>
                <dd className={label === 'Double bookings' ? (m.double_bookings ? 'signal' : 'ok') : ''}>{value}</dd>
                <dd>{meaning}</dd>
              </div>
            ))}
          </dl>
          <p className="muted">
            Bookings read back from the courier's system: {m.compared.same} as agreed, {m.compared.moved} changed there, {m.compared.double} booked twice.
            Courier system writes: {m.writes.confirmed} confirmed, {m.writes.unclear} still being checked, {m.writes.rejected} refused. Lost answers recovered: {m.writes.answers_lost}.
            Cost: AI {rupees(m.model_cost_inr)}, messages {rupees(m.message_cost_inr)}, calls {rupees(m.call_cost_inr)}.
          </p>
          <Splits groups={m.groups} />
        </>
      )}
      {pilot.data && (
        <>
          <h2>What the client asked for</h2>
          {!!m?.simulated && <p className="muted">Counted with the simulated customers. Real ones will give other numbers.</p>}
          <ul className="rules">
            {pilot.data.targets.map((t) => (
              <li key={t.name}>
                <b className={t.met === null ? 'muted' : t.met ? 'ok' : 'signal'}>{t.met === null ? 'Open' : t.met ? 'Met' : 'Missed'}</b>
                <span>{t.name}: {t.target}</span>
                <span className="muted">{t.value !== null && `now ${t.value}. `}{t.note}</span>
              </li>
            ))}
          </ul>
        </>
      )}
      <h2>Pilot group against control group</h2>
      <p className="muted">The agent handles the pilot group. The desk works the control group by hand.</p>
      {pilot.error && <Problem error={pilot.error} retry={pilot.reload} />}
      {pilot.data && (
        <>
          {pilot.data.paused && <p className="signal">The pilot is paused. No new chats are started until someone resumes it.</p>}
          {asking ? (
            <p className="confirm">
              {pilot.data.paused ? 'Resume the pilot? New chats will start again.' : `Pause the pilot? No new chats will start.${pilot.data.resets_after ? ` On this shared demo it resumes by itself after ${pilot.data.resets_after} minutes.` : ''}`}
              <button className="primary" onClick={() => pause(!pilot.data!.paused)}>{pilot.data.paused ? 'Yes, resume' : 'Yes, pause'}</button>
              <button onClick={() => setAsking(false)}>Cancel</button>
            </p>
          ) : <p><button onClick={() => setAsking(true)}>{pilot.data.paused ? 'Resume the pilot' : 'Pause the pilot'}</button></p>}
          {failed && <Problem error={failed} />}
          {pilot.data.note && <p className="muted">{pilot.data.note}</p>}
          {!pilot.data.brands.length && <p className="empty">No parcels in the pilot yet.</p>}
          {working.length > 0 && (
            <div className="scroll">
              <table>
                <thead><tr><th>Brand</th><th className="num">Handled by agent</th><th className="num">Pilot rescued</th><th className="num">Control rescued</th><th className="num">Pilot returned</th><th className="num">Control returned</th></tr></thead>
                <tbody>
                  {working.map((b) => (
                    <tr key={b.brand}>
                      <td>{b.brand}</td><td className="num">{b.rollout_percent}%</td>
                      {(['rescued', 'returned'] as const).flatMap((key) => [b.agent, b.control].map((g, i) => (
                        <td className="num" key={key + i}>{g.parcels ? `${percent(g[key], g.parcels)} of ${g.parcels}` : 'No parcels'}</td>
                      )))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {idle.length > 0 && <p className="muted">No parcels yet: {idle.map((b) => `${b.brand} (${b.rollout_percent}%)`).join(', ')}.</p>}
          <h2>Stop rules</h2>
          <p className="muted">Counted without chats from the test page.</p>
          <ul className="rules">
            {pilot.data.stop_rules.map((rule) => (
              <li key={rule.name}>
                <b className={rule.ok ? 'ok' : 'signal'}>{rule.ok ? 'OK' : 'Broken'}</b>
                <span>{plain(rule.name)}</span>
                <span className="muted">now {rule.value ?? '–'}, limit {rule.limit}</span>
              </li>
            ))}
          </ul>
        </>
      )}
      <h2>Test results</h2>
      <p className="muted">How often the agent reached the right outcome on saved sample conversations.</p>
      {evals.error && <Problem error={evals.error} retry={evals.reload} />}
      {evals.data && <Evals run={evals.data} />}
    </main>
  )
}

const SPLITS: [Split, string, (name: string) => string][] = [
  ['reason', 'Why it failed', reasonName], ['language', 'Language', (name) => LANGS[name] ?? plain(name)],
  ['brand', 'Brand', (name) => name], ['city', 'City', (name) => name],
]

/** The same parcels, split four ways: where does the agent work well, and where does it not? */
function Splits({ groups }: { groups: Metrics['groups'] }) {
  const [by, setBy] = useState<Split>('reason')
  const [, title, name] = SPLITS.find(([key]) => key === by)!
  const rows = groups[by]
  const most = Math.max(1, ...rows.map((r) => r.contacted))
  return (
    <>
      <h2>Where it works, and where it does not</h2>
      <div className="tabs" role="group" aria-label="Split by">
        {SPLITS.map(([key, label]) => <button key={key} aria-current={by === key ? 'true' : undefined} onClick={() => setBy(key)}>{label}</button>)}
      </div>
      <div className="scroll">
        <table>
          <thead><tr><th>{title}</th><th className="bar-cell">Contacted, with rescued in green</th><th className="num">Contacted</th><th className="num">Replied</th><th className="num">Rescued</th><th className="num">Returned</th><th className="num">Nobody came</th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.name}>
                <td>{name(r.name)}</td>
                <td className="bar-cell" aria-hidden="true"><div className="bar" style={{ width: width(r.contacted, most) }}><div style={{ width: width(r.rescued, r.contacted) }} /></div></td>
                <td className="num">{r.contacted}</td><td className="num">{percent(r.replied, r.contacted)}</td>
                <td className="num">{r.rescued} ({percent(r.rescued, r.contacted)})</td><td className="num">{r.returned}</td><td className="num">{r.nobody_came}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {by === 'city' && <p className="muted">The twelve cities with the most chats. "Nobody came" counts customers who say the rider never visited: worth a call to that hub.</p>}
    </>
  )
}
