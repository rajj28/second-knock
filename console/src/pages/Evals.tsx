// The saved test run: one block for each set of sample conversations.
import { ACTIONS, LANGS, plain, rupees, when } from '../words'

type Count = { n: number; correct: number }
type TestSet = {
  name: string; about: string; total: number; correct: number
  by_language: Record<string, Count>; by_action: Record<string, Count>
  misses: { id: string; said: string; wanted: string; got: string }[]
}
export type EvalRun = {
  run_at?: string; reader?: string; sets?: TestSet[]
  cost?: { model_inr_per_chat: number | null; message_inr_per_chat: number | null; per_rescue_inr: number | null; note: string }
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
          <Counts title="Language" counts={set.by_language} names={LANGS} />
          <Counts title="Action" counts={set.by_action} names={ACTIONS} />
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
        <p className="muted">
          Cost per chat: AI {money(run.cost.model_inr_per_chat)}, messages {money(run.cost.message_inr_per_chat)}. Per rescue: {money(run.cost.per_rescue_inr)}. {run.cost.note}
        </p>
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
