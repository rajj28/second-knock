// The saved test run: one block for each set of sample conversations.
import { TEST_ACTIONS, TEST_LANGS, plain, rupees, when } from '../words'

type Count = { n: number; correct: number }
type TestSet = {
  name: string; about: string; total: number; correct: number; unasked: number; booked_twice: number
  by_language: Record<string, Count>; by_action: Record<string, Count>
  misses: { id: string; said: string; wanted: string; got: string }[]
}
type Round = { name: string; total: number; correct: number }
type Variant = { name: string; chats: number; right: number; booked_twice: number; false_promise: number; left_in_doubt: number }
export type EvalRun = {
  run_at?: string; reader?: string; sets?: TestSet[]; first_sight?: Round[]; played_live?: Round[]; ablation?: Variant[]
  cost?: { model_inr_per_chat: number | null; message_inr_per_chat: number | null; per_rescue_inr: number | null; note: string
    scenarios: { replies: number; per_rescue_inr: number }[] }
}

const money = (value: number | null) => (value === null ? 'no data yet' : rupees(value))

export default function Evals({ run }: { run: EvalRun }) {
  if (!run.sets?.length) return <p className="empty">No test run saved yet. Run the evaluation script and reload this page.</p>
  return (
    <>
      {run.run_at && <p className="muted">Run {when(run.run_at)}. Messages read by: {run.reader}.</p>}
      <div className="scroll">
        <table>
          <thead><tr><th>Chats</th><th className="num">Right</th><th className="num">Changes nobody asked for</th><th className="num">Booked twice</th></tr></thead>
          <tbody>
            {run.sets.map((set) => (
              <tr key={set.name}><td>{set.name}</td><td className="num">{set.correct} of {set.total}</td><td className="num">{set.unasked}</td><td className="num">{set.booked_twice}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      {run.sets.map((set) => (
        <details key={set.name} className="test-set">
          <summary>{set.name}: by language, by action{set.misses.length > 0 && `, and the ${set.misses.length} missed`}</summary>
          <p className="muted">{set.about}</p>
          <Counts title="Language" counts={set.by_language} names={TEST_LANGS} />
          <Counts title="Action" counts={set.by_action} names={TEST_ACTIONS} />
          <ul className="misses">
            {set.misses.map((miss) => (
              <li key={miss.id}><strong dir="auto">{miss.said}</strong><span className="muted">Wanted {miss.wanted}, got {miss.got}</span></li>
            ))}
          </ul>
        </details>
      ))}
      {run.first_sight && <FirstSight rounds={run.first_sight} />}
      {run.played_live && <PlayedLive rounds={run.played_live} />}
      {run.ablation && <Ablation rows={run.ablation} />}
      {run.cost && (
        <section>
          <h3>Cost per rescue in the sample chats: {money(run.cost.per_rescue_inr)}</h3>
          <p>Per chat: AI {money(run.cost.model_inr_per_chat)}, messages {money(run.cost.message_inr_per_chat)}.</p>
          <ul>
            {run.cost.scenarios.map((s) => <li key={s.replies}>If {Math.round(s.replies * 100)}% reply: {money(s.per_rescue_inr)} per rescue</li>)}
          </ul>
          <p className="muted">{run.cost.note}</p>
        </section>
      )}
    </>
  )
}

/** The scores before we read the misses. They say more about a new customer than the table above. */
function FirstSight({ rounds }: { rounds: Round[] }) {
  return (
    <section>
      <h3>Chats it had never seen: {total(rounds, 'correct')} of {total(rounds, 'total')} right the first time</h3>
      <p className="muted">
        AI agents that had not seen our code wrote them. Each round was scored once, then we fixed what it showed. The second round has 35 labels that we
        corrected later; with those it is 113.
      </p>
      <Rounds rounds={rounds} />
    </section>
  )
}

function PlayedLive({ rounds }: { rounds: Round[] }) {
  return (
    <section>
      <h3>Customers who answer back: {total(rounds, 'correct')} of {total(rounds, 'total')} right the first time</h3>
      <p className="muted">
        A written chat cannot react to what we say. Here AI agents played customers live, each with a card that says what they want, and wrote every message
        after reading our answer. This is harder, and closer to real people.
      </p>
      <Rounds rounds={rounds} />
    </section>
  )
}

const total = (rounds: Round[], key: 'total' | 'correct') => rounds.reduce((all, round) => all + round[key], 0)

function Rounds({ rounds }: { rounds: Round[] }) {
  return (
    <div className="scroll">
      <table>
        <thead><tr><th>Round</th><th className="num">Right at first sight</th><th className="num">Share</th></tr></thead>
        <tbody>
          {rounds.map((round) => (
            <tr key={round.name}><td>{round.name}</td><td className="num">{round.correct} of {round.total}</td><td className="num">{Math.round((100 * round.correct) / round.total)}%</td></tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

/** What each protection against double bookings buys: the same chats with one of them taken away. */
function Ablation({ rows }: { rows: Variant[] }) {
  return (
    <section>
      <h3>Why we never book twice</h3>
      <p className="muted">
        The {rows[0].chats} sample chats again, while three in ten TMS requests fail. Each row takes a protection away.
      </p>
      <div className="scroll">
        <table>
          <thead><tr><th>How a lost answer is handled</th><th className="num">Right</th><th className="num">Booked twice</th><th className="num">Told "booked", but it is not</th><th className="num">Booked, but not told</th></tr></thead>
          <tbody>
            {rows.map((row, i) => (
              <tr key={row.name}>
                <td>{i ? row.name : <strong>{row.name}</strong>}</td><td className="num">{row.right}</td>
                {[row.booked_twice, row.false_promise, row.left_in_doubt].map((n, k) => <td key={k} className={n ? 'num bad' : 'num'}>{n}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}

function Counts({ title, counts, names }: { title: string; counts: Record<string, Count>; names: Record<string, string> }) {
  return (
    <div className="scroll">
      <table>
        <thead><tr><th>{title}</th><th className="num">Right</th></tr></thead>
        <tbody>
          {Object.entries(counts).map(([code, c]) => (
            <tr key={code}><td>{names[code] ?? plain(code)}</td><td className="num">{c.correct} of {c.n}</td></tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
