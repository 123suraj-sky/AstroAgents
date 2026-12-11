import { title, type Json, type RecordFields, type Result } from '../services/investigations'

function externalLink(value: string) {
  try {
    const url = new URL(value)
    return ['http:', 'https:'].includes(url.protocol) ? url.href : undefined
  } catch {
    return undefined
  }
}

function FieldValue({ value, links }: { value: Json; links?: Set<string> }) {
  if (value === null) return 'Unavailable'
  if (Array.isArray(value)) {
    if (!value.length) return 'None recorded'
    if (value.length > 30 && value.every(item => typeof item === 'number')) return value.length + ' values (see plot CSV)'
    return <ul className="values">{value.map((item, index) => <li key={index}><FieldValue value={item} links={links} /></li>)}</ul>
  }
  if (typeof value === 'object') return <Fields value={value} links={links} />
  if (typeof value === 'string') {
    if (links?.has(value)) return <a href={'#record-' + encodeURIComponent(value)}>{value}</a>
    if (value.startsWith('#/')) return <code>{value}</code>
    const url = externalLink(value)
    if (url) return <a href={url} target="_blank" rel="noreferrer">{value}</a>
  }
  return String(value)
}

export function Fields({ value, links }: { value: RecordFields; links?: Set<string> }) {
  return <dl className="fields">{Object.entries(value).map(([key, item]) => <div key={key}>
    <dt>{title(key)}</dt><dd><FieldValue value={item} links={links} /></dd>
  </div>)}</dl>
}

const sections = [
  ['conclusions', 'Conclusions', 'statement'],
  ['observed_signals', 'Measured observations', 'quantity', 'observation_id'],
  ['signal_characterization', 'Signal interpretations', 'statement'],
  ['candidate_hypotheses', 'Candidate hypotheses', 'explanation', 'hypothesis_id'],
  ['critic_findings', 'Critic findings', 'issue', 'finding_id'],
  ['additional_analysis', 'Additional analysis', 'method'],
  ['uncertainties_and_limitations', 'Uncertainties and limitations', 'affected_quantity'],
  ['literature_evidence', 'Literature evidence', 'statement', 'evidence_id'],
  ['references', 'References', 'title', 'reference_id'],
  ['citation_checks', 'Citation checks', 'status'],
  ['methodology', 'Methodology'],
] as const

export function ResearchReport({ result }: { result: Result }) {
  const { report } = result
  const links = new Set(sections.flatMap(([key, , , id]) => id ? (report[key] ?? []).map(row => String(row[id])) : []))
  return <section id="report" aria-labelledby="report-title">
    <h2 id="report-title">Research report</h2>
    {sections.map(([key, label, headline, id]) => <section key={key} className="report-block" id={key}>
      <h3>{label}</h3>
      {report[key]?.length ? report[key].map((record, index) => {
        const recordId = id ? String(record[id]) : undefined
        const details = Object.fromEntries(Object.entries(record).filter(([field]) => field !== headline && field !== id))
        return <article key={recordId ?? index} id={recordId ? 'record-' + recordId : undefined}>
          {recordId && <span className="record-id">{recordId}</span>}
          {headline && <p className="finding">{String(record[headline])}</p>}
          <Fields value={details} links={links} />
        </article>
      }) : <p className="muted">None recorded.</p>}
    </section>)}
    <section className="report-block"><h3>Dataset provenance</h3><Fields value={report.dataset} /></section>
  </section>
}
