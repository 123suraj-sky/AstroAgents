import { useEffect, useRef, useState } from 'react'
import { request } from '../services/investigations'
import './TargetBrowser.css'

interface TargetPage {
  items: { target_id: string; prepared: boolean }[]
  total: number
  matched: number
  page: number
  page_size: number
  fetched_at: string | null
  updating: boolean
  warning: string | null
}

function normalize(query: string) {
  return query.trim().replace(/^kic[ -]?/i, '').replace(/^0+(?=\d)/, '')
}

interface Props {
  onSelect: (target: string) => void
  onClose: () => void
}

export function TargetBrowser({ onSelect, onClose }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [query, setQuery] = useState('')
  const [local, setLocal] = useState(false)
  const [page, setPage] = useState(1)
  const [revision, setRevision] = useState(0)
  const refreshed = useRef(0)
  const [result, setResult] = useState<TargetPage>()
  const [error, setError] = useState('')
  const prefix = normalize(query)
  const valid = /^[0-9]{0,9}$/.test(prefix)

  useEffect(() => {
    const element = dialog.current!
    element.showModal()
    return () => element.close()
  }, [])

  useEffect(() => {
    if (!valid) return
    const controller = new AbortController()
    let timer: number
    async function load() {
      const params = new URLSearchParams({ prefix, page: String(page), local: String(local) })
      if (revision !== refreshed.current) params.set('refresh', 'true')
      try {
        const data = await request<TargetPage>('/api/targets?' + params, { signal: controller.signal })
        if (controller.signal.aborted) return
        refreshed.current = revision
        setResult(data)
        setError('')
        if (data.updating) timer = window.setTimeout(load, 2500)
      } catch (reason) {
        if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : 'Could not load targets.')
      }
    }
    timer = window.setTimeout(load, prefix ? 250 : 0)
    return () => {
      controller.abort()
      window.clearTimeout(timer)
    }
  }, [prefix, valid, page, local, revision])

  function changePage(next: number) {
    setPage(next)
    setResult(undefined)
    setError('')
  }
  const pages = result ? Math.ceil(result.matched / result.page_size) : 0
  const warning = error || result?.warning

  return <dialog className="target-browser" ref={dialog} aria-labelledby="browse-title" onCancel={onClose}>
    <header>
      <h2 id="browse-title">Kepler targets</h2>
      <button type="button" className="quiet" onClick={onClose}>Close</button>
    </header>
    <p className="muted">Public long-cadence observations from NASA MAST. Selecting a target only fills the form.</p>
    <label htmlFor="catalog-search">Search by KIC number or prefix</label>
    <input id="catalog-search" type="search" autoFocus value={query} placeholder="11904151"
      onChange={event => {
        setQuery(event.target.value)
        if (normalize(event.target.value) !== prefix) changePage(1)
      }} aria-invalid={!valid} />
    {!valid && <p role="alert" className="error">Enter a KIC number with up to nine digits.</p>}
    <div className="catalog-controls">
      <label><input type="checkbox" checked={local} onChange={event => {
        setLocal(event.target.checked)
        changePage(1)
      }} /> Ready locally only</label>
      <button type="button" disabled={!valid || (!!result?.updating && !error)} onClick={() => {
        setError('')
        setRevision(value => value + 1)
      }}>{warning ? 'Retry' : 'Refresh list'}</button>
    </div>
    {valid && <>
      {warning && <p role="alert" className="error">{warning} {result?.fetched_at && 'Showing the saved list.'}</p>}
      {!warning && !result?.fetched_at && <p role="status" className="muted">
        {result?.updating ? 'Fetching target IDs from MAST. This can take a few minutes. You can close this window and return later.' : 'Looking up targets…'}
      </p>}
      {result?.fetched_at && <>
        <p role="status" className="catalog-count">{result.matched.toLocaleString()} of {result.total.toLocaleString()} targets</p>
        {result.items.length ? <ul>
          {result.items.map(item => <li key={item.target_id}>
            <button type="button" onClick={() => onSelect(item.target_id)}>
              <span>{item.target_id}</span>
              <small className={item.prepared ? 'ready' : ''}>{item.prepared ? 'Ready locally' : 'On MAST'}</small>
            </button>
          </li>)}
        </ul> : <p className="muted">No matching targets. Try a shorter number or change the filter.</p>}
        {pages > 1 && <nav aria-label="Target pages">
          <button type="button" disabled={result.page <= 1} onClick={() => changePage(result.page - 1)}>Previous</button>
          <span>{result.page.toLocaleString()} / {pages.toLocaleString()}</span>
          <button type="button" disabled={result.page >= pages} onClick={() => changePage(result.page + 1)}>Next</button>
        </nav>}
        <small>{result.updating ? 'Refreshing from MAST…' : 'Fetched ' + new Date(result.fetched_at).toLocaleString()}</small>
      </>}
    </>}
  </dialog>
}
