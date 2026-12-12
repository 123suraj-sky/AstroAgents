// Exercise the same HTTP and WebSocket origin as the bundled workspace.
import assert from 'node:assert/strict'
import { once } from 'node:events'

const base = new URL(process.argv[2] ?? 'http://127.0.0.1:8080')
const api = new URL('/api/investigations', base)
const timeout = AbortSignal.timeout(120_000)

async function request(url, status = 200, options = {}) {
  const response = await fetch(url, { ...options, signal: timeout })
  assert.equal(response.status, status, `Unexpected response from ${url}`)
  return response
}

const page = await (await request(base)).text()
assert.match(page, /id="root"/)
const script = page.match(/<script[^>]+src="([^"]+)"/)
assert.ok(script, 'Missing workspace script')
assert.match((await request(new URL(script[1], base))).headers.get('content-type'), /javascript/)

const target = 'KIC-11904148'
const submitted = await request(api, 202, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    target_id: target,
    research_question: 'Does this curve show a repeating transit-like signal?',
  }),
})
const { investigation_id: id } = await submitted.json()
const run = `${api}/${id}`

async function eventsAfter(cursor) {
  const url = new URL(`${run}/events?after=${cursor}`)
  url.protocol = base.protocol === 'https:' ? 'wss:' : 'ws:'
  const socket = new WebSocket(url)
  const messages = []
  socket.onmessage = event => messages.push(event.data)
  try {
    const [end] = await once(socket, 'close', { signal: timeout })
    assert.equal(end.code, 1000, end.reason)
  } finally {
    socket.close()
  }
  return messages.map((raw, i) => {
    const event = JSON.parse(raw)
    assert.equal(event.investigation_id, id)
    assert.equal(event.sequence, cursor + i + 1)
    return event
  })
}

const events = await eventsAfter(0)
assert.equal(events.at(-1)?.status, 'completed', events.at(-1)?.message)
assert.deepEqual(await eventsAfter(events.length - 2), events.slice(-2))
const status = await (await request(run)).json()
assert.equal(status.last_sequence, events.length)
assert.equal(status.status, 'completed')
const { report, tools } = await (await request(`${run}/result`)).json()
assert.equal(report.investigation_id, id)
assert.equal(report.target_id, target)
assert.equal(report.dataset.cadences, 4309)
assert.equal(tools.light_curve.source_sha256, report.dataset.curve_sha256)
assert.equal(tools.light_curve.time_bkjd.length, report.dataset.cadences)
assert.ok(tools.periodogram.periods_days.length > 0)
assert.equal(tools.transit_search.candidate_supported, false)
assert.ok(report.conclusions[0].abstention)
assert.ok(report.citation_checks.some(check => check.status === 'verified'))
assert.ok(report.candidate_hypotheses.length >= 2 && report.critic_findings.length)
console.log(`Verified ${events.length} events, replay and saved baseline report at ${base.origin}/?run=${id}`)
