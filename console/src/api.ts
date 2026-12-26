// Talking to the server, and the shapes it sends back.
import { useCallback, useEffect, useRef, useState } from 'react'
import { mayRepeat, reach } from './reach'

export type Message = { id: number; sender: 'customer' | 'agent' | 'desk'; text: string; at: string; english?: string; why?: Record<string, unknown> }
export type Chat = {
  brand: string; item: string; amount: number; pays_online: boolean; awb: string; status: string; opted_out: boolean; human: boolean; asking: string
  messages: Message[]; call: { id: string; status: string; carrier: string } | null
}
export type Entry = { at: string; kind: string; title: string; detail: unknown; source?: 'ours' | 'tms' }
export type Payload = Record<string, string | boolean>
export type Write = { id?: number; kind: string; payload?: Payload; status: string; attempts: number; by?: string; error?: string | null }
export type Trace = { timeline: Entry[]; writes: Write[]; reading: Record<string, unknown>[] }
export type Row = {
  ndr_id: string; conversation_id: string | null; awb: string; brand: string; item: string; amount: number; customer: string; city: string
  reason: string; language: string; status: string; human: boolean; taken_by: string | null; outcome: string | null; desk_reason: string | null; opted_out: boolean
  booked: { date: string; slot: string } | null; last_message: { text: string; sender: string; at: string } | null
  first_seen_at: string; minutes_open: number; arm: string; source: string
}
export type Parcels = { rows: Row[]; total: number; page: number; pages: number; counts: Record<string, number>; brands: string[] }
export type Detail = {
  parcel: Row & { phone_masked: string; address: unknown; remark: string; attempt_no: number; payment_mode: string }
  messages: Message[]; ready_replies: { label: string; text: string }[]; timeline: Entry[]; writes: Write[]; proposal: { kind: string; payload: Payload }[]; cost_inr: number
}
export type Replayed = { turns: { text: string; then: Turn; now: Turn; same: boolean }[] }
type Turn = { replies: unknown[]; writes: unknown[] }
export type Metrics = Record<
  'received' | 'contacted' | 'replied' | 'resolved' | 'rescued' | 'needs_person' | 'opted_out' |
  'returned' | 'nobody_came' | 'complaints' | 'model_cost_inr' | 'message_cost_inr' | 'call_cost_inr' | 'double_bookings' | 'simulated', number
> & {
  rescued_percent: number | null; reached_percent: number | null
  median_minutes_to_resolve: number | null; nine_in_ten_minutes_to_resolve: number | null; median_minutes_to_first_message: number | null; median_minutes_to_first_message_day_failures: number | null; cost_per_rescue_inr: number | null
  compared: { same: number; moved: number; double: number }
  writes: { confirmed: number; unclear: number; rejected: number; answers_lost: number }
  groups: Record<Split, { name: string; contacted: number; replied: number; rescued: number; returned: number; nobody_came: number }[]>
}
export type Split = 'reason' | 'language' | 'brand' | 'city'
type Group = { parcels: number; rescued: number; returned: number }
export type Pilot = {
  brands: { brand: string; rollout_percent: number; agent: Group; control: Group }[]
  stop_rules: { name: string; limit: number | string; value: number | string | null; ok: boolean }[]
  targets: { name: string; target: string; value: number | null; met: boolean | null; note: string }[]
  paused: boolean; note?: string; resets_after?: number | null
}
export type Brand = {
  name: string; tone: string; languages: string[]; actions: string[]; remind_after_min: number; call_after_min: number
  calls_enabled: boolean; rollout_percent: number; defaults?: Partial<Brand>; resets_after?: number | null
}

export class ApiError extends Error {
  constructor(message: string, public status: number) { super(message) }
}

export async function api<T>(path: string, body?: unknown, method = body === undefined ? 'GET' : 'POST'): Promise<T> {
  let response: Response
  try {
    response = await reach(() => fetch(path, {
      method,
      headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    }), mayRepeat(path, method))
  } catch {
    throw new ApiError('Could not reach the server. Check your connection and try again.', 0)
  }
  const data = await response.json().catch(() => null)
  if (!response.ok || data === null) {
    // A refused form (422) comes as a list of problems, everything else as one sentence.
    const said = Array.isArray(data?.detail) ? data.detail.map((d: { msg: string }) => d.msg).join('. ') : data?.detail
    const detail = typeof said === 'string' ? said : 'The server did not answer properly. Try again in a moment.'
    throw new ApiError(detail, response.status)
  }
  return data as T
}

/** Fetch now, then again every `ms`. Old data stays on screen if one refresh fails. */
export function usePoll<T>(path: string | null, ms = 0) {
  const [state, setState] = useState<{ path: string | null; data?: T; error?: ApiError }>({ path })
  const wanted = useRef(path)
  wanted.current = path
  const reload = useCallback(async () => {
    if (!path) return
    try {
      const data = await api<T>(path)
      if (wanted.current === path) setState({ path, data })
    } catch (error) {
      if (wanted.current === path) setState((old) => ({ path, data: old.path === path ? old.data : undefined, error: error as ApiError }))
    }
  }, [path])

  useEffect(() => {
    reload()
    if (!ms) return
    const timer = setInterval(reload, ms)
    return () => clearInterval(timer)
  }, [reload, ms])

  const current = state.path === path ? state : { data: undefined, error: undefined }
  return { data: current.data, error: current.error, reload }
}
