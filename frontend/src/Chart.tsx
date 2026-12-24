import { useEffect, useRef, useState } from 'react'
import { dayLabel, n, type Day } from './api'

const nice = (v: number) => { const p = 10 ** Math.floor(Math.log10(v)), m = v / p; return Math.max(2, (m <= 1 ? 1 : m <= 2 ? 2 : m <= 4 ? 4 : m <= 6 ? 6 : 10) * p) }
const short = (v: number) => new Intl.NumberFormat('fr-FR', { notation: 'compact', maximumFractionDigits: 1 }).format(v)

/** Vues gagnées par jour. Un jour sans deux relevés consécutifs reste vide : il ne vaut pas zéro. */
export function Bars({ data, height = 200 }: { data: Day[]; height?: number }) {
  const box = useRef<HTMLDivElement>(null), [w, setW] = useState(600), [hot, setHot] = useState<number | null>(null)
  useEffect(() => { const o = new ResizeObserver(([e]) => setW(e.contentRect.width)); o.observe(box.current!); return () => o.disconnect() }, [])
  const vals = data.map(d => d.gain ?? 0), max = nice(Math.max(...vals, 1)), low = Math.min(...vals, 0), min = low < 0 ? -nice(-low) : 0
  const L = 46, B = 22, T = 8, H = height - B - T, step = (w - L) / data.length, bw = Math.max(1, Math.min(26, step * .68))
  const y = (v: number) => T + H * (1 - (v - min) / (max - min)), mid = (i: number) => L + (i + .5) * step
  const every = Math.ceil(data.length / Math.max(2, Math.floor((w - L) / 76)))
  const d = hot === null ? null : data[hot], known = data.filter(x => x.gain !== null).length
  return <div ref={box} className="relative select-none" onMouseLeave={() => setHot(null)}>
    <svg width={w} height={height} role="img" aria-label={`Vues gagnées par jour, ${known} jours mesurés sur ${data.length}`} className="block"
      onMouseMove={e => { const i = Math.floor((e.clientX - box.current!.getBoundingClientRect().left - L) / step); setHot(i >= 0 && i < data.length ? i : null) }}>
      {[max, max / 2, 0, ...(min ? [min] : [])].map(v => <g key={v}><line x1={L} x2={w} y1={y(v)} y2={y(v)} stroke="var(--line)" />
        <text x={L - 10} y={y(v) + 4} textAnchor="end" fontSize="11" fill="var(--mut)" className="num">{short(v)}</text></g>)}
      {hot !== null && <rect x={L + hot * step} y={T} width={step} height={H} fill="var(--hover)" />}
      {data.map((p, i) => p.gain === null
        ? <line key={p.day} x1={mid(i) - bw / 2} x2={mid(i) + bw / 2} y1={y(0) - 2} y2={y(0) - 2} stroke="var(--strong)" strokeWidth="2" strokeDasharray="2 2" />
        : <rect key={p.day} x={mid(i) - bw / 2} width={bw} y={Math.min(y(p.gain), y(0))} height={Math.max(1, Math.abs(y(p.gain) - y(0)))} rx={Math.min(2.5, bw / 3)} fill="var(--acc)" opacity={hot === null || hot === i ? 1 : .5} />)}
      {data.map((p, i) => i % every === 0 && <text key={p.day} x={Math.min(w - 20, Math.max(L + 16, mid(i)))} y={height - 5} textAnchor="middle" fontSize="11" fill="var(--mut)">{dayLabel(p.day, { day: 'numeric', month: 'short' })}</text>)}
    </svg>
    {d && <div className="pointer-events-none absolute top-1 z-10 w-max max-w-56 rounded-lg border border-line bg-panel px-3 py-2 text-[12.5px] shadow-lg"
      style={hot! > data.length / 2 ? { right: w - (L + hot! * step) + 6 } : { left: L + (hot! + 1) * step + 6 }}>
      <div className="text-mut">{dayLabel(d.day, { weekday: 'long', day: 'numeric', month: 'long' })}</div>
      <div className="num mt-0.5 font-medium">{d.gain === null ? 'Pas de mesure ce jour-là' : `${d.partial ? 'Au moins ' : ''}${n(d.gain)} vues gagnées`}</div></div>}
  </div>
}
