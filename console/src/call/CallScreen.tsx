// A phone simulated in the browser, so any visitor can take the delivery call without a phone account.
import { useCallback, useEffect, useRef, useState } from 'react'
import './CallScreen.css'

type Line = { text: string; lang: string; audio: string | null }
type Key = { digit: string; label: string }
type Reply = { lines: Line[]; keys: Key[]; ended?: boolean }
type Props = { callId: string; brand: string; onEnded: () => void }

const PAD = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '*', '0', '#']
const SILENCE_MS = 10000
const LANGUAGE_NAMES: Record<string, string> = { en: 'English', hi: 'Hindi', ta: 'Tamil' }

async function post(callId: string, action: string, body?: object) {
  const response = await fetch(`/api/voice/${callId}/${action}`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: body && JSON.stringify(body),
  })
  const data = await response.json()
  if (!response.ok) throw new Error(data.detail ?? 'The call could not continue.')
  return data
}

// Voices load late in some browsers, so wait for them once, but not for long.
function loadVoices(): Promise<SpeechSynthesisVoice[]> {
  const synth = window.speechSynthesis
  if (!synth) return Promise.resolve([])
  if (synth.getVoices().length) return Promise.resolve(synth.getVoices())
  return new Promise((resolve) => {
    const done = () => resolve(synth.getVoices())
    synth.addEventListener('voiceschanged', done, { once: true })
    setTimeout(done, 1500)
  })
}

const pause = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms))

export default function CallScreen({ callId, brand, onEnded }: Props) {
  const [stage, setStage] = useState<'ringing' | 'live' | 'over'>('ringing')
  const [captions, setCaptions] = useState<Line[]>([])
  const [keys, setKeys] = useState<Key[]>([])
  const [notice, setNotice] = useState('')
  const [seconds, setSeconds] = useState(0)
  const [muted, setMuted] = useState(false)
  const mutedRef = useRef(false)
  const turn = useRef(0) // goes up whenever what is being spoken must stop
  const audio = useRef<HTMLAudioElement | null>(null)
  const recordings = useRef(true) // false after one failed: the rest of the call uses this device's voice
  const silence = useRef<number | undefined>(undefined)
  const busy = useRef(false)
  const answered = useRef(false) // keys count only once the server has picked up

  const hush = useCallback(() => {
    turn.current += 1
    clearTimeout(silence.current)
    window.speechSynthesis?.cancel()
    audio.current?.pause()
  }, [])

  useEffect(() => hush, [hush])

  useEffect(() => {
    if (stage !== 'live') return
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000)
    return () => clearInterval(timer)
  }, [stage])

  // True once the recording was heard or stopped. False if it did not start soon: then this device's own voice takes over.
  function playRecording(address: string): Promise<boolean> {
    const player = audio.current!
    return new Promise((resolve) => {
      const done = (heard: boolean) => {
        clearTimeout(tooLate)
        player.onended = player.onpause = player.onerror = player.onplaying = null
        if (!heard) {
          recordings.current = false
          player.pause()
        }
        resolve(heard)
      }
      const tooLate = setTimeout(() => done(false), 5000)
      player.onplaying = () => clearTimeout(tooLate)
      player.onended = () => done(true)
      player.onerror = () => done(false)
      player.src = address
      player.play().then(() => { player.onpause = () => done(true) }, () => done(mutedRef.current))
    })
  }

  // Says one line. Resolves when it has been heard, or after reading time if this device cannot say it.
  async function speak(line: Line) {
    const mine = turn.current
    const readingTime = 1000 + line.text.length * 60
    if (mutedRef.current) return pause(readingTime)
    if (line.audio && recordings.current && await playRecording(line.audio)) return
    if (mutedRef.current || mine !== turn.current) return
    const prefix = line.lang.slice(0, 2)
    const voices = await loadVoices()
    const voice = voices.find((v) => v.lang.replace('_', '-') === line.lang)
      ?? voices.find((v) => v.lang.startsWith(prefix))
    if (!voice) {
      setNotice(`No ${LANGUAGE_NAMES[prefix] ?? prefix} voice on this device, please read the captions`)
      return pause(readingTime)
    }
    return new Promise<void>((resolve) => {
      const speech = new SpeechSynthesisUtterance(line.text)
      speech.voice = voice
      speech.lang = line.lang
      speech.onend = speech.onerror = () => resolve()
      window.speechSynthesis.speak(speech)
    })
  }

  async function play(reply: Reply) {
    hush()
    const mine = turn.current
    answered.current = true
    setKeys(reply.keys)
    if (reply.ended) setStage('over')
    for (const line of reply.lines) {
      if (mine !== turn.current) return
      setCaptions((old) => [...old, line])
      await speak(line)
    }
    if (mine === turn.current && !reply.ended) silence.current = window.setTimeout(() => press(''), SILENCE_MS)
  }

  async function press(digit: string) {
    if (busy.current || !answered.current) return
    busy.current = true
    hush()
    const waiting = setTimeout(() => setNotice('One moment, the courier system is being updated'), 1000)
    try {
      const reply: Reply = await post(callId, 'press', { digit })
      setNotice('')
      busy.current = false
      void play(reply) // not awaited, so the next key can interrupt the voice
    } catch (error) {
      fail(error)
    } finally {
      clearTimeout(waiting)
    }
  }

  function fail(error: unknown) {
    busy.current = false
    setNotice((error as Error).message)
    setStage('over')
  }

  async function accept() {
    // Some phones only allow speech that starts from a tap.
    window.speechSynthesis?.speak(new SpeechSynthesisUtterance(''))
    audio.current = new Audio()
    audio.current.play().catch(() => {})
    setStage('live')
    try {
      void play(await post(callId, 'answer'))
    } catch (error) {
      fail(error)
    }
  }

  function hangUp() {
    hush()
    post(callId, 'hangup').catch(() => {}) // the screen closes even if the server cannot be reached
    onEnded()
  }

  function toggleMute() {
    mutedRef.current = !muted
    setMuted(!muted)
    if (!muted) {
      window.speechSynthesis?.cancel()
      audio.current?.pause()
    }
  }

  const onKey = useRef<(event: KeyboardEvent) => void>(() => {})
  onKey.current = (event) => {
    const typing = event.target instanceof HTMLInputElement || event.target instanceof HTMLTextAreaElement
    if (stage === 'live' && !typing && !event.repeat && PAD.includes(event.key)) press(event.key)
  }
  useEffect(() => {
    const listen = (event: KeyboardEvent) => onKey.current(event)
    window.addEventListener('keydown', listen)
    return () => window.removeEventListener('keydown', listen)
  }, [])

  const clockText = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`

  return (
    <div className="call" role="dialog" aria-label={`Call from the delivery desk for ${brand}`}>
      <p className="call-who">Delivery desk for {brand}</p>
      <p className="call-state">
        {stage === 'ringing' ? 'Incoming automated call' : stage === 'live' ? clockText : `Call ended ${clockText}`}
      </p>
      {stage === 'ringing' ? (
        <div className="call-actions call-ringing">
          <button type="button" className="call-accept" onClick={accept} autoFocus>Accept</button>
          <button type="button" className="call-end" onClick={hangUp}>Decline</button>
        </div>
      ) : (
        <>
          <div className="call-captions" aria-live="polite" ref={(box) => box?.scrollTo(0, box.scrollHeight)}>
            {captions.map((line, i) => <p key={i} lang={line.lang}>{line.text}</p>)}
          </div>
          {notice && <p className="call-notice" role="status">{notice}</p>}
          {stage === 'live' && (
            <>
              <ul className="call-choices">
                {keys.map((key) => <li key={key.digit}><b>{key.digit}</b> {key.label}</li>)}
              </ul>
              <div className="call-pad">
                {PAD.map((digit) => (
                  <button type="button" key={digit} onClick={() => press(digit)}>{digit}</button>
                ))}
              </div>
            </>
          )}
          <div className="call-actions">
            {stage === 'live' && <button type="button" aria-pressed={muted} onClick={toggleMute}>Mute</button>}
            <button type="button" className={stage === 'live' ? 'call-end' : ''} onClick={hangUp}>{stage === 'live' ? 'Hang up' : 'Close'}</button>
          </div>
        </>
      )}
    </div>
  )
}
