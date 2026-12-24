// What each brand allows. Saved per brand and read by the agent on every message.
import { FormEvent, useState } from 'react'
import { api, Brand, usePoll } from '../api'
import { Problem } from '../ui'
import { ACTIONS, LANGS } from '../words'

export default function Brands() {
  const { data: brands, error, reload } = usePoll<Brand[]>('/api/desk/brands')
  return (
    <main className="page">
      <h1>Brands</h1>
      <p className="muted">Changes apply from the next message the agent reads.
        {!!brands?.[0]?.resets_after && ` This is a shared demo, so they go back to the defaults after ${brands[0].resets_after} minutes.`}</p>
      {error && <Problem error={error} retry={reload} />}
      {!brands && !error && <p role="status">Loading brands</p>}
      {brands?.length === 0 && <p className="empty">No brands yet. A brand appears when its first failed delivery arrives.</p>}
      {brands?.map((brand, i) => <BrandForm key={brand.name} initial={brand} open={i === 0} />)}
    </main>
  )
}

function BrandForm({ initial, open }: { initial: Brand; open: boolean }) {
  const [brand, setBrand] = useState(initial)
  const [state, setState] = useState<'' | 'saving' | 'saved' | 'changed'>('')
  const [error, setError] = useState<Error>()

  function change(part: Partial<Brand>) {
    setBrand({ ...brand, ...part })
    setState('changed')
  }

  async function save(next: Brand) {
    setState('saving')
    setError(undefined)
    try {
      const saved = await api<Brand>(`/api/desk/brands/${encodeURIComponent(next.name)}`, next, 'PUT')
      setBrand({ ...next, ...saved })
      setState('saved')
    } catch (e) {
      setState('changed')
      setError(e as Error)
    }
  }

  const boxes = (key: 'languages' | 'actions', legend: string, labels: Record<string, string>, codes: string[]) => (
    <fieldset>
      <legend>{legend}</legend>
      {codes.map((code) => (
        <label key={code} className="check">
          <input type="checkbox" checked={brand[key].includes(code)}
            onChange={(e) => change({ [key]: e.target.checked ? [...brand[key], code] : brand[key].filter((c) => c !== code) })} />
          {labels[code]}
        </label>
      ))}
    </fieldset>
  )
  const number = (key: 'remind_after_min' | 'call_after_min' | 'rollout_percent', label: string, max: number) => (
    <label>{label}<input type="number" min={key === 'rollout_percent' ? 0 : 1} max={max} required value={brand[key]} onChange={(e) => change({ [key]: Number(e.target.value) })} /></label>
  )

  return (
    <details className="brand" open={open}>
      <summary>
        <strong>{brand.name}</strong>
        <span className="muted">{brand.rollout_percent}% of parcels, {brand.calls_enabled ? 'calls on' : 'calls off'}</span>
      </summary>
      <form onSubmit={(e: FormEvent) => { e.preventDefault(); save(brand) }}>
        {boxes('languages', 'Languages', LANGS, Object.keys(LANGS))}
        {boxes('actions', 'The agent may', ACTIONS, ['reattempt', 'address', 'prepaid', 'rto'])}
        <div>
          <label>Tone
            <select value={brand.tone} onChange={(e) => change({ tone: e.target.value })}>
              <option value="warm">Warm</option>
              <option value="formal">Formal</option>
            </select>
          </label>
          {number('rollout_percent', 'Share of parcels the agent handles (%)', 100)}
        </div>
        <div>
          {number('remind_after_min', 'Minutes of silence before a reminder', 1440)}
          {number('call_after_min', 'Minutes after the reminder before a call', 1440)}
          <label className="check"><input type="checkbox" checked={brand.calls_enabled} onChange={(e) => change({ calls_enabled: e.target.checked })} />Call customers who do not reply</label>
        </div>
        <div className="save">
          <button className="primary" disabled={state === 'saving'}>{state === 'saving' ? 'Saving' : 'Save'}</button>
          {brand.defaults && <button type="button" disabled={state === 'saving'} onClick={() => save({ ...brand, ...brand.defaults })}>Back to defaults</button>}
          <span role="status" className={state === 'saved' ? 'ok' : 'warn'}>{state === 'saved' ? `Saved for ${brand.name}` : state === 'changed' ? 'Not saved yet' : ''}</span>
          {error && <Problem error={error} />}
        </div>
      </form>
    </details>
  )
}
