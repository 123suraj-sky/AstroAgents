export type Status = 'queued' | 'running' | 'completed' | 'failed'

export interface RequestFields {
  target_id: string
  research_question: string
}

export interface DownloadPrompt {
  code: 'confirm_download'
  target_id: string
  product: { filename: string; size_bytes: number | null }
  threshold_bytes: number
  confirmation: string
}

export async function submitInvestigation(fields: RequestFields, confirmation?: string): Promise<Run | DownloadPrompt> {
  const query = confirmation ? '?confirm_download=' + encodeURIComponent(confirmation) : ''
  const response = await fetch('/api/investigations' + query, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(fields),
  })
  const body = await response.json().catch(() => null)
  if (response.status === 409 && body?.code === 'confirm_download') return body
  if (!response.ok || !body?.investigation_id) {
    throw new Error(body?.message ?? 'Cannot start the investigation. Try again.')
  }
  return body
}

interface Failure {
  code: string
  message: string
  retryable: boolean
}

export interface Run {
  investigation_id: string
  request: RequestFields
  status: Status
  stage: string
  last_sequence: number
  failure: Failure | null
}

export interface ProgressEvent {
  sequence: number
  timestamp: string
  status: Status
  stage: string
  message: string
  failure: Failure | null
  workflow: {
    agent: string | null
    iteration: number
    tool: string | null
    result_reference: string | null
  } | null
}

export type Json = null | boolean | number | string | Json[] | { [key: string]: Json }
export type RecordFields = { [key: string]: Json }

export interface Result {
  report: {
    research_question: string
    target_id: string
    dataset: RecordFields & { time_basis: string; flux_unit: string }
    conclusions: RecordFields[]
    methodology: RecordFields[]
    observed_signals: RecordFields[]
    signal_characterization: RecordFields[]
    literature_evidence: RecordFields[]
    candidate_hypotheses: RecordFields[]
    critic_findings: RecordFields[]
    additional_analysis: RecordFields[]
    uncertainties_and_limitations: RecordFields[]
    references: RecordFields[]
    citation_checks?: RecordFields[]
  }
  tools: {
    light_curve?: { time_bkjd: number[]; normalized_flux: number[]; source_sha256: string } | null
    periodogram: { periods_days: number[]; powers: number[] }
    transit_search: {
      candidate_supported: boolean
      best_fit: { period_days: number; epoch_bkjd: number }
    }
  }
}

export const title = (value: string) => value.replaceAll('_', ' ').replace(/^./, char => char.toUpperCase())
export const runPath = (id: string) => '/api/investigations/' + encodeURIComponent(id)

export async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(path, options)
  const body = await response.json().catch(() => null)
  if (!response.ok || body === null) {
    throw new Error(body?.message ?? body?.detail?.message ?? 'The investigation service is unavailable. Try again.')
  }
  return body as T
}

export function atPointer(result: Result, pointer: string): Json | undefined {
  if (!pointer.startsWith('#/')) return
  let value = result as unknown as Json | undefined
  for (const segment of pointer.slice(2).split('/')) {
    const key = segment.replaceAll('~1', '/').replaceAll('~0', '~')
    value = value && typeof value === 'object' && Object.hasOwn(value, key)
      ? (value as RecordFields)[key] : undefined
  }
  return value
}
