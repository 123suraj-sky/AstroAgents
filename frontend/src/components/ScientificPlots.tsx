import { useEffect, useMemo, useRef } from 'react'
import type { Result } from '../services/investigations'

type Point = readonly [number, number]

function Plot({ name, xLabel, yLabel, points, line = false, note }: {
  name: string; xLabel: string; yLabel: string; points: Point[]; line?: boolean; note: string
}) {
  const canvas = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const element = canvas.current
    const context = element?.getContext('2d')
    if (!context || !element || !points.length) return

    function draw(element: HTMLCanvasElement, ctx: CanvasRenderingContext2D) {
      const { width, height } = element.getBoundingClientRect()
      const ratio = devicePixelRatio || 1
      element.width = Math.round(width * ratio)
      element.height = Math.round(height * ratio)
      ctx.scale(ratio, ratio)
      let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity
      for (const [x, y] of points) {
        minX = Math.min(minX, x)
        maxX = Math.max(maxX, x)
        minY = Math.min(minY, y)
        maxY = Math.max(maxY, y)
      }
      minY -= (maxY - minY || 1) * 0.05
      maxY += (maxY - minY) * 0.05
      const left = Math.min(76, width / 3), top = 16, right = width - 25, bottom = height - 30
      ctx.font = '11px monospace'
      for (let tick = 0; tick <= 4; tick++) {
        const share = tick / 4
        const x = left + share * (right - left)
        const y = bottom - share * (bottom - top)
        ctx.strokeStyle = '#27364a'
        ctx.beginPath()
        ctx.moveTo(left, y)
        ctx.lineTo(right, y)
        ctx.moveTo(x, top)
        ctx.lineTo(x, bottom)
        ctx.stroke()
        ctx.fillStyle = '#afbed1'
        ctx.textAlign = 'right'
        ctx.fillText(Number((minY + share * (maxY - minY)).toPrecision(5)).toString(), left - 7, y + 4)
        if (width > 310 || tick % 2 === 0) {
          ctx.textAlign = 'center'
          ctx.fillText(Number((minX + share * (maxX - minX)).toPrecision(4)).toString(), x, bottom + 17)
        }
      }
      ctx.strokeStyle = '#80e5d4'
      ctx.fillStyle = '#80e5d4'
      ctx.beginPath()
      points.forEach(([x, y], index) => {
        const px = left + ((x - minX) / (maxX - minX || 1)) * (right - left)
        const py = bottom - ((y - minY) / (maxY - minY)) * (bottom - top)
        if (!line) ctx.fillRect(px - 1, py - 1, 2, 2)
        else if (index === 0) ctx.moveTo(px, py)
        else ctx.lineTo(px, py)
      })
      if (line) ctx.stroke()
    }

    const observer = new ResizeObserver(() => draw(element, context))
    observer.observe(element)
    return () => observer.disconnect()
  }, [points, line])

  function download() {
    const csv = ['"' + xLabel + '","' + yLabel + '"', ...points.map(([x, y]) => x + ',' + y)].join('\n')
    const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv' }))
    const link = document.createElement('a')
    link.href = url
    link.download = name.toLowerCase().replaceAll(' ', '-') + '.csv'
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }

  return <figure className="plot">
    <figcaption><h3>{name}</h3>{points.length > 0 && <button type="button" className="quiet" onClick={download} aria-label={'Download ' + name + ' CSV'}>CSV</button>}</figcaption>
    {points.length > 0 && <>
      <div className="axis">{yLabel}</div>
      <canvas ref={canvas} role="img" aria-label={name + ', ' + yLabel + ' versus ' + xLabel} />
      <div className="axis x-axis">{xLabel}</div>
    </>}
    <p>{note}</p>
  </figure>
}

export function ScientificPlots({ result }: { result: Result }) {
  const { light_curve: curve, periodogram, transit_search: transit } = result.tools
  const series = useMemo<Point[]>(() => curve?.time_bkjd.map((time, i) => [time, curve.normalized_flux[i]]) ?? [], [curve])
  const power = useMemo<Point[]>(() => periodogram.periods_days.map((period, i) => [1 / period, periodogram.powers[i]]), [periodogram])
  const fold = useMemo<Point[]>(() => {
    if (!transit.candidate_supported) return []
    const { epoch_bkjd, period_days } = transit.best_fit
    return series.map(([time, flux]) => {
      const cycles = (time - epoch_bkjd) / period_days
      return [cycles - Math.floor(cycles + 0.5), flux]
    })
  }, [series, transit])

  const missing = 'This saved run predates light-curve storage. Start a new investigation to generate the plot.'
  return <section id="plots" aria-labelledby="plots-title">
    <h2 id="plots-title">Scientific plots</h2>
    <Plot name="Light curve" xLabel={'Time (days, ' + result.report.dataset.time_basis + ')'}
      yLabel="Normalized flux" points={series} note={curve ? series.length.toLocaleString() + ' retained cadences' : missing} />
    <Plot name="Periodogram" xLabel="Frequency (cycles per day)" yLabel="Lomb–Scargle power"
      points={power} line note="Weighted Lomb–Scargle search. See methodology for the search bounds and warnings." />
    <Plot name="Phase-folded light curve" xLabel="Phase (cycles from fitted center)" yLabel="Normalized flux"
      points={fold} note={!transit.candidate_supported ? 'The BLS screen found no supported fit to fold on.'
        : !curve ? missing : 'Folded on the supported BLS fit at ' + transit.best_fit.period_days.toPrecision(6) + ' days.'} />
  </section>
}
