// The saved test run: one block for each set of sample conversations.
import { TEST_ACTIONS, TEST_LANGS, plain, rupees, when } from '../words'

type Count = { n: number; correct: number }
type TestSet = {
  name: string; about: string; total: number; correct: number; unasked: number; booked_twice: number
  by_language: Record<string, Count>; by_action: Record<string, Count>
  misses: { id: string; said: string; wanted: string; got: string }[]
}
export type EvalRun = {
  run_at?: string; reader?: string; sets?: TestSet[]
  cost?: { model_inr_per_chat: number | null; message_inr_per_chat: number | null; per_rescue_inr: number | null; note: string
    scenarios: { replies: number; per_rescue_inr: number }[] }
}

const money = (value: number | null) => (value === null ? 'no data yet' : rupees(value))

export default function Evals({ run }: { run: EvalRun }) {
  if (!run.sets?.length) return <p className="empty">No test run saved yet. Run the evaluation script and reload this page.</p>
  return (
    <>
      {run.run_at && <p className="muted">Run {when(run.run_at)}. Messages read by: {run.reader}.</p>}
      {run.sets.map((set) => (
        <section key={set.name}>
          <h3>{set.name}: {set.correct} of {set.total} right</h3>
          <p className="muted">{set.about}</p>
          <p>Changes nobody asked for: <strong>{set.unasked}</strong>. Booked twice: <strong>{set.booked_twice}</strong>.</p>
          <Counts title="Language" counts={set.by_language} names={TEST_LANGS} />
          <Counts title="Action" counts={set.by_action} names={TEST_ACTIONS} />
          {set.misses.length > 0 && (
            <details>
              <summary>{set.misses.length} missed</summary>
              <ul className="misses">
                {set.misses.map((miss) => (
                  <li key={miss.id}><strong dir="auto">{miss.said}</strong><span className="muted">Wanted {miss.wanted}, got {miss.got}</span></li>
                ))}
              </ul>
            </details>
          )}
        </section>
      ))}
      {run.cost && (
        <section>
          <h3>Cost per rescue: {money(run.cost.per_rescue_inr)}</h3>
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
