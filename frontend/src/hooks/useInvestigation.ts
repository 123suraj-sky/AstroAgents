import { useEffect, useState } from 'react'
import { request, runPath, type ProgressEvent, type Result, type Run } from '../services/investigations'

export function useInvestigation(id: string) {
  const [run, setRun] = useState<Run>()
  const [events, setEvents] = useState<ProgressEvent[]>([])
  const [result, setResult] = useState<Result>()
  const [connection, setConnection] = useState('Connecting')
  const [error, setError] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    const options = { signal: controller.signal }
    const path = runPath(id)
    let socket: WebSocket | undefined
    let reconnect: ReturnType<typeof setTimeout> | undefined
    let cursor = 0
    let delay = 500
    let terminal = false
    let loadingResult = false

    function showError(error: unknown) {
      if (!options.signal.aborted) setError(error instanceof Error ? error.message : String(error))
    }

    function loadResult() {
      if (loadingResult) return
      loadingResult = true
      void request<Result>(path + '/result', options).then(setResult, showError)
    }

    function connect() {
      const url = new URL(path + '/events', window.location.href)
      url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
      url.searchParams.set('after', String(cursor))
      socket = new WebSocket(url)
      socket.onopen = () => setConnection('Connected')
      socket.onmessage = ({ data }) => {
        const event = JSON.parse(data) as ProgressEvent
        if (event.sequence <= cursor) return
        cursor = event.sequence
        delay = 500
        setEvents(previous => [...previous, event])
        setRun(previous => previous && event.sequence >= previous.last_sequence
          ? { ...previous, status: event.status, stage: event.stage, failure: event.failure, last_sequence: event.sequence }
          : previous)
        terminal = event.status === 'completed' || event.status === 'failed'
        if (event.status === 'completed') loadResult()
      }
      socket.onclose = ({ code }) => {
        if (options.signal.aborted) return
        if (terminal || code === 1000) {
          setConnection('Archive')
        } else if (code === 4400 || code === 4404) {
          setConnection('Unavailable')
          showError('Progress history is unavailable. Reload the investigation to try again.')
        } else {
          setConnection('Reconnecting')
          reconnect = setTimeout(connect, delay)
          delay = Math.min(delay * 2, 8_000)
        }
      }
    }

    void request<Run>(path, options).then(snapshot => {
      if (options.signal.aborted) return
      setRun(snapshot)
      connect()
      if (snapshot.status === 'completed') loadResult()
    }, showError)

    return () => {
      controller.abort()
      clearTimeout(reconnect)
      if (socket) {
        socket.onopen = socket.onmessage = socket.onclose = null
        socket.close()
      }
    }
  }, [id])

  return { run, events, result, connection, error }
}
