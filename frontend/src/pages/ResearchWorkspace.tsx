import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Fields, ResearchReport } from '../components/ResearchReport'
import { ScientificPlots } from '../components/ScientificPlots'
import { TargetBrowser } from '../components/TargetBrowser'
import { useInvestigation } from '../hooks/useInvestigation'
import { atPointer, submitInvestigation, title, type DownloadPrompt } from '../services/investigations'

const example = 'Does this Kepler light curve show a repeating transit-like signal, and what else could explain it?'

function StartInvestigation({ onStart }: { onStart: (id: string) => void }) {
  const [target, setTarget] = useState('')
  const [browsing, setBrowsing] = useState(false)
  const [question, setQuestion] = useState('')
  const [busy, setBusy] = useState(false)
  const [prompt, setPrompt] = useState<DownloadPrompt | null>(null)
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    if (prompt) dialog.current?.showModal()
  }, [prompt])
  const [error, setError] = useState('')
  const [targetError, setTargetError] = useState('')
  const [questionError, setQuestionError] = useState('')

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void start()
  }

  async function start(confirmation?: string) {
    if (busy) return
    const targetId = target.trim().toUpperCase().replace(/^(?:KIC[- ]?)?0*([1-9][0-9]{0,8})$/, 'KIC-$1')
    const researchQuestion = question.trim()
    const validTarget = /^KIC-[1-9][0-9]{0,8}$/.test(targetId)
    setTargetError(validTarget ? '' : 'Enter one Kepler target in KIC-12345678 format.')
    setQuestionError(researchQuestion ? '' : 'Enter a research question.')
    setError('')
    if (!validTarget || !researchQuestion) {
      document.getElementById(validTarget ? 'research-question' : 'target-id')?.focus()
      return
    }
    setBusy(true)
    try {
      const response = await submitInvestigation({ target_id: targetId, research_question: researchQuestion }, confirmation)
      if ('investigation_id' in response) onStart(response.investigation_id)
      else setPrompt(response)
    } catch (error) {
      setError(error instanceof Error ? error.message : String(error))
    } finally {
      setBusy(false)
    }
  }

  return <main className="start">
    <div className="page-intro">
      <h1>Research workspace</h1>
      <p>Investigate periodic signals in a Kepler light curve.</p>
    </div>
    <form className="start-form" onSubmit={submit} noValidate>
      <h2>New investigation</h2>
      <label htmlFor="target-id">Kepler target</label>
      <div className="target-entry">
        <input id="target-id" required disabled={busy} value={target} onChange={event => setTarget(event.target.value)}
          placeholder="KIC-11904148" autoComplete="off" aria-invalid={!!targetError} aria-describedby="target-help target-error" />
        <button type="button" disabled={busy} aria-haspopup="dialog" onClick={() => setBrowsing(true)}>Browse targets</button>
      </div>
      {targetError && <p className="error" id="target-error" role="alert">{targetError}</p>}
      <small id="target-help">Enter a KIC number, such as 11904151. For new targets, we check the size and download one quarter from NASA MAST.</small>
      <label htmlFor="research-question">Research question</label>
      <textarea id="research-question" required disabled={busy} rows={4} maxLength={4000} value={question}
        onChange={event => setQuestion(event.target.value)} aria-invalid={!!questionError} aria-describedby="question-error" />
      {questionError && <p className="error" id="question-error" role="alert">{questionError}</p>}
      <button type="button" disabled={busy} className="quiet example" onClick={() => setQuestion(example)}>Use example question</button>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="form-actions"><button className="primary" disabled={busy}>{busy ? 'Checking dataset…' : 'Start investigation'}</button></div>
    </form>
    {browsing && <TargetBrowser onClose={() => setBrowsing(false)} onSelect={id => {
      setTarget(id)
      setTargetError('')
      setError('')
      setBrowsing(false)
    }} />}
    <dialog ref={dialog} className="download-prompt" aria-labelledby="download-title" onClose={() => setPrompt(null)}>
      {prompt && <>
        <h2 id="download-title">Download data for {prompt.target_id}?</h2>
        <p>{prompt.product.size_bytes === null
          ? 'NASA MAST did not report the file size. It may exceed your download limit.'
          : <>This file is <strong>{prompt.product.size_bytes.toLocaleString()} bytes</strong> ({prompt.product.size_bytes / 1_000_000} MB), above your {prompt.threshold_bytes / 1_000_000} MB limit.</>}</p>
        <p className="muted">The server will save this quarter from NASA MAST for future investigations.</p>
        <code>{prompt.product.filename}</code>
        <div className="form-actions">
          <button onClick={() => dialog.current?.close()}>Cancel</button>
          <button className="primary" onClick={() => {
            dialog.current?.close()
            void start(prompt.confirmation)
          }}>Download and analyze</button>
        </div>
      </>}
    </dialog>
  </main>
}

function ActiveInvestigation({ id, onRetry }: { id: string; onRetry: () => void }) {
  const { run, events, result, connection, error } = useInvestigation(id)
  const [selected, setSelected] = useState<number>()
  const event = events.find(item => item.sequence === selected) ?? events.at(-1)
  const trace = event?.workflow
  const pointer = trace?.result_reference
  const artifact = result && pointer ? atPointer(result, pointer) : undefined
  const agents = [...new Set(events.flatMap(item => item.workflow?.agent ? [item.workflow.agent] : []))]
  const pending = run?.status === 'queued' || run?.status === 'running'

  return <main>
    <div className="page-intro run-intro">
      <p className="run-id">{id}</p>
      <h1>{run?.request.target_id ?? 'Investigation'}</h1>
      {run && <p>{run.request.research_question}</p>}
      {run && <div className="run-state" role="status">
        <span className={'status ' + run.status}>{title(run.status)}</span>
        {pending && <span>{title(run.stage)} · {connection}</span>}
      </div>}
    </div>
    {error && <div className="error" role="alert"><p>{error}</p><button onClick={onRetry}>Reload investigation</button></div>}
    {!run && !error && <p role="status">Loading investigation…</p>}
    {run?.failure && <section className="panel failure" role="alert">
      <h2>{title(run.failure.code)}</h2><p>{run.failure.message}</p>
      <p>{run.failure.retryable ? 'Start a new investigation after addressing the issue.' : 'Try a different Kepler target.'}</p>
    </section>}
    {run && <div className="workspace">
      <aside className="panel activity" aria-labelledby="activity-title">
        <h2 id="activity-title">Agent activity</h2>
        {agents.length > 0 && <p className="agents">{agents.map(title).join(' · ')}</p>}
        {events.length ? <ol className="timeline">{events.map(item => <li key={item.sequence}>
          <button type="button" aria-pressed={event?.sequence === item.sequence} onClick={() => setSelected(item.sequence)}>
            <span>{title(item.workflow?.agent ?? item.stage)}</span>
            <small>{item.message}</small>
          </button>
        </li>)}</ol> : <p className="muted">Waiting for progress events…</p>}
        {selected !== undefined && <button type="button" className="quiet" onClick={() => setSelected(undefined)}>Follow latest</button>}
      </aside>
      <div className="results">
        {result ? <>
          <nav className="jump" aria-label="Investigation sections">
            <a href="#plots">Plots</a><a href="#report">Report</a><a href="#literature_evidence">Evidence</a>
          </nav>
          <ScientificPlots result={result} /><ResearchReport result={result} />
        </> : <section className="panel">
          <h2>Scientific results</h2>
          <p className="muted">{run.status === 'failed' ? 'This investigation ended before a report was produced.'
            : run.status === 'completed' ? error ? 'The saved report could not be loaded.' : 'Loading the saved report…'
              : 'Plots and the research report will appear when analysis is complete.'}</p>
        </section>}
      </div>
      <aside className="panel inspector" aria-labelledby="inspector-title">
        <h2 id="inspector-title">Event details</h2>
        {event ? <>
          <p>{event.message}</p>
          <Fields value={{
            sequence: event.sequence, time: new Date(event.timestamp).toLocaleString(),
            stage: title(event.stage), status: title(event.status),
            ...(trace?.agent ? { agent: title(trace.agent) } : {}),
            ...(trace ? { iteration: trace.iteration } : {}),
            ...(trace?.tool ? { tool: trace.tool } : {}),
            ...(pointer ? { result_reference: pointer } : {}),
          }} />
          {artifact && typeof artifact === 'object' && !Array.isArray(artifact) && <details><summary>Saved result</summary><Fields value={artifact} /></details>}
        </> : <p className="muted">Select an event to inspect its stage and tool output.</p>}
      </aside>
    </div>}
  </main>
}

export default function ResearchWorkspace() {
  const getId = () => new URLSearchParams(window.location.search).get('run') ?? ''
  const [id, setId] = useState(getId)
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    const sync = () => setId(getId())
    window.addEventListener('popstate', sync)
    return () => window.removeEventListener('popstate', sync)
  }, [])

  function openRun(id: string) {
    const url = new URL(window.location.href)
    url.hash = ''
    if (id) url.searchParams.set('run', id)
    else url.searchParams.delete('run')
    window.history.pushState(null, '', url)
    setId(id)
    window.scrollTo(0, 0)
  }

  return <>
    <header className="topbar"><a className="brand" href={window.location.pathname}>AstroAgents</a>
      {id && <button className="quiet" onClick={() => openRun('')}>New investigation</button>}
    </header>
    {id ? <ActiveInvestigation key={id + ':' + attempt} id={id} onRetry={() => setAttempt(value => value + 1)} />
      : <StartInvestigation onStart={openRun} />}
  </>
}
