import { ChevronLeft, ChevronRight, Copy, ExternalLink, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { addDays, api, dayLabel, dayTime, dow, fileUrl, FORMAT, local, NET, refresh, store, time, useBoot, useGet, type Item } from '../api'
import { useQs } from '../filters'
import { OnlineFlow, ScheduleFlow, useCopy } from '../Flow'
import { Badge, Button, cx, Dot, itemTitle, Loading, Page, Segments, Thumb, useRun, useUI, Who } from '../ui'

const monthStart = (d: string) => d.slice(0, 8) + '01'
const shiftMonth = (d: string, n: number) => { const [y, m] = d.split('-').map(Number); return new Date(Date.UTC(y, m - 1 + n, 1)).toISOString().slice(0, 10) }

export default function Calendar() {
  const boot = useBoot(), run = useRun(), { ask } = useUI(), today = local(new Date()).slice(0, 10)
  const [view, setView] = useState<'week' | 'month'>(store.get('cal') === 'month' ? 'month' : 'week')
  const [at, setAt] = useState(today), [sel, setSel] = useState<number | null>(null), [over, setOver] = useState<string | null>(null)
  const start = view === 'week' ? addDays(at, -dow(at)) : addDays(monthStart(at), -dow(monthStart(at)))
  const next = shiftMonth(at, 1), end = view === 'week' ? addDays(start, 7) : addDays(next, (7 - dow(next)) % 7)
  const q = useGet<{ items: Item[]; unplanned: Item[] }>(`/calendar?start=${start}&end=${end}&${useQs()}`)
  if (!q.data) return <Loading error={q.error} retry={q.refetch} />
  const { items, unplanned } = q.data, all = [...items, ...unplanned], picked = all.find(i => i.id === sel)
  const days: string[] = []; for (let d = start; d < end; d = addDays(d, 1)) days.push(d)
  const label = view === 'week' ? `${dayLabel(start, { day: 'numeric', month: 'long' })} – ${dayLabel(addDays(start, 6), { day: 'numeric', month: 'long', year: 'numeric' })}` : dayLabel(monthStart(at), { month: 'long', year: 'numeric' })

  const move = async (i: Item, when: string) => {
    if (i.scheduled_at && local(i.scheduled_at) === when) return
    if (i.status === 'scheduled' && !await ask({ title: `Déjà programmée sur ${NET[i.network]}`, yes: 'Changer la date',
      body: `Studio ne peut pas la déplacer sur ${NET[i.network]}. Elle reviendra dans « À faire à la main » pour que vous changiez aussi la date là-bas.` })) return
    if (await run(() => api(`/targets/${i.id}/plan`, 'POST', { local: when }), 'Date enregistrée')) refresh()
  }
  const drop = (e: React.DragEvent, day: string) => {
    e.preventDefault(); setOver(null)
    const i = all.find(x => String(x.id) === e.dataTransfer.getData('text/plain')); if (!i) return
    const slots = boot.accounts.find(a => a.id === i.account_id)?.slots ?? []
    const h = i.scheduled_at ? local(i.scheduled_at).slice(11) : (slots.find(s => s.dow === dow(day)) ?? slots[0])?.time ?? '18:00'
    move(i, `${day}T${h}`)
  }
  const chip = (i: Item, small?: boolean) => {
    const fixed = i.status === 'published' || i.status === 'uncertain' || i.status === 'sending'
    return <button key={i.id} type="button" draggable={!fixed} onDragStart={e => { e.dataTransfer.setData('text/plain', String(i.id)); e.dataTransfer.effectAllowed = 'move' }} onClick={() => setSel(i.id)}
      title={`${itemTitle(i)}, ${NET[i.network]} @${i.handle}`} className={cx('block w-full rounded-[7px] border text-left transition-colors', sel === i.id ? 'border-acc bg-accbg' : 'border-line bg-panel hover:border-strong', !fixed && 'cursor-grab active:cursor-grabbing', small ? 'px-1.5 py-1' : 'p-2')}>
      {small ? <span className="flex items-center gap-1.5 text-[12px]"><Dot s={i.status} />{i.scheduled_at && <span className="num text-mut">{time(i.scheduled_at)}</span>}<span className="truncate">{itemTitle(i)}</span></span>
        : <><span className="flex items-center justify-between gap-1 text-[12px]"><span className="num text-mut">{i.scheduled_at ? time(i.scheduled_at) : FORMAT[i.format]}</span><Dot s={i.status} /></span>
          <span className="mt-1 flex gap-2"><Thumb file={i.thumb} className="hidden h-10 w-7 lg:block" /><span className="min-w-0"><span className="line-clamp-2 text-[13px] font-medium leading-[1.3]">{itemTitle(i)}</span></span></span>
          <span className="mt-1.5 block truncate text-[12px] text-mut">{NET[i.network]} @{i.handle}</span></>}</button>
  }
  return <div className="flex h-full"><div className="min-w-0 flex-1 overflow-auto"><Page title="Calendrier" sub={<span className="first-letter:uppercase inline-block">{label}</span>} actions={<>
    <Button icon={<ChevronLeft size={16} />} aria-label="Précédent" onClick={() => setAt(view === 'week' ? addDays(at, -7) : shiftMonth(at, -1))} />
    <Button onClick={() => setAt(today)}>Aujourd'hui</Button>
    <Button icon={<ChevronRight size={16} />} aria-label="Suivant" onClick={() => setAt(view === 'week' ? addDays(at, 7) : shiftMonth(at, 1))} />
    <Segments label="Affichage" value={view} onValue={v => { setView(v); store.set('cal', v) }} options={[['week', 'Semaine'], ['month', 'Mois']]} /></>}>
    <div className="overflow-hidden rounded-[10px] border border-line"><div className="grid grid-cols-7">
      {view === 'month' && ['lun.', 'mar.', 'mer.', 'jeu.', 'ven.', 'sam.', 'dim.'].map(d => <div key={d} className="border-b border-line px-2.5 py-1.5 text-[12px] text-mut">{d}</div>)}
      {days.map((d, k) => { const here = items.filter(i => local(i.scheduled_at!).slice(0, 10) === d), out = view === 'month' && d.slice(0, 7) !== at.slice(0, 7), max = here.length > 4 ? 3 : 4
        return <div key={d} onDragOver={e => { e.preventDefault(); setOver(d) }} onDragLeave={() => setOver(null)} onDrop={e => drop(e, d)}
          className={cx('min-w-0 transition-colors', k % 7 !== 6 && 'border-r border-line', view === 'month' && k < days.length - 7 && 'border-b border-line', over === d && 'bg-accbg', view === 'week' ? 'min-h-[330px] p-2' : 'min-h-[112px] p-1.5')}>
          <div className={cx('mb-2 flex items-center gap-1.5 px-0.5 text-[12.5px]', d === today ? 'font-semibold text-acc' : 'text-mut', out && 'opacity-45')}>
            {view === 'week' && <span className="capitalize">{dayLabel(d, { weekday: 'short' })}</span>}<span className="num">{Number(d.slice(8))}</span></div>
          <div className="space-y-1.5">{(view === 'week' ? here : here.slice(0, max)).map(i => chip(i, view === 'month'))}
            {view === 'month' && here.length > max && <button className="px-1.5 text-[12px] text-mut hover:text-ink" onClick={() => { setAt(d); setView('week') }}>{here.length - max} de plus</button>}</div></div> })}
    </div></div>
    <div className="mt-7"><h2 className="mb-1">Sans date</h2><p className="mb-3 text-mut">{unplanned.length ? 'Glissez une publication sur un jour, ou cliquez pour choisir une date.' : 'Toutes vos publications ont une date.'}</p>
      <div className="grid grid-cols-2 gap-2 md:grid-cols-3 xl:grid-cols-4">{unplanned.map(i => chip(i))}</div></div>
  </Page></div>{picked && <Preview key={picked.id} i={picked} onClose={() => setSel(null)} onMove={w => move(picked, w)} />}</div>
}

function Preview({ i, onClose, onMove }: { i: Item; onClose: () => void; onMove: (when: string) => void }) {
  const copy = useCopy(), [flow, setFlow] = useState<'schedule' | 'online' | null>(null), [when, setWhen] = useState(i.scheduled_at ? local(i.scheduled_at) : '')
  useEffect(() => setWhen(i.scheduled_at ? local(i.scheduled_at) : ''), [i.scheduled_at])
  const past = !!i.scheduled_at && new Date(i.scheduled_at) <= new Date(), locked = ['published', 'uncertain', 'sending'].includes(i.status)
  return <aside className="slide flex w-[300px] shrink-0 flex-col overflow-auto border-l border-line bg-panel p-5" aria-label="Aperçu">
    <div className="flex items-start justify-between gap-2"><div className="min-w-0"><h2 className="text-[15px]!">{itemTitle(i)}</h2><p className="mt-0.5 truncate text-[13px]"><Who a={i} /></p></div>
      <Button kind="ghost" aria-label="Fermer l'aperçu" icon={<X size={16} />} onClick={onClose} /></div>
    <div className="mt-2 flex items-center justify-between"><Badge s={i.status} /><span className="text-[12.5px] text-mut">{FORMAT[i.format]}</span></div>
    {i.thumb ? <img src={fileUrl(i.thumb)} alt="" className="mx-auto mt-4 max-h-56 rounded-lg" /> : <p className="mt-4 rounded-lg border border-dashed border-strong px-4 py-6 text-center text-[13px] text-mut">{i.media_id ? "Pas d'image d'aperçu" : 'Pas encore de vidéo'}</p>}
    {!locked && <form className="mt-4" onSubmit={e => { e.preventDefault(); if (when) onMove(when) }}><label className="mb-1.5 block text-[13px] font-medium" htmlFor="when">Date et heure</label>
      <div className="flex gap-2"><input id="when" type="datetime-local" className="field h-8 min-w-0 py-0! text-[13px]" value={when} onChange={e => setWhen(e.target.value)} disabled={!i.no_music} />
        <Button type="submit" disabled={!i.no_music || !when || when === (i.scheduled_at && local(i.scheduled_at))}>OK</Button></div>
      {!i.no_music && <p className="mt-1.5 text-[12.5px] text-warn">{i.media_id ? 'Cochez « Sans musique » dans la publication pour choisir une date.' : 'Ajoutez une vidéo pour choisir une date.'}</p>}</form>}
    {locked && i.scheduled_at && <p className="mt-4 text-mut">{dayTime(i.scheduled_at)}</p>}
    <div className="mt-4 flex items-center justify-between"><h3 className="text-[13px] font-medium">Légende</h3><Button kind="ghost" icon={<Copy size={14} />} onClick={() => copy(i.caption)}>Copier</Button></div>
    <p className="mt-1 max-h-48 overflow-auto whitespace-pre-wrap break-words text-[13px] text-mut">{i.caption || 'Aucune légende.'}</p>
    <div className="mt-5 flex flex-col gap-2">
      {i.status === 'ready' && i.scheduled_at && !past && <Button kind="main" onClick={() => setFlow('schedule')}>Programmer sur {NET[i.network]}</Button>}
      {(i.status === 'scheduled' || (i.status === 'ready' && past)) && <Button onClick={() => setFlow('online')}>C'est en ligne</Button>}
      <Link to={`/publication/${i.post_id}`} className="inline-flex h-8 items-center justify-center gap-1.5 rounded-[7px] border border-line text-[13px] font-medium hover:bg-hover">Ouvrir la publication <ExternalLink size={13} /></Link></div>
    {flow === 'schedule' && <ScheduleFlow t={i} onClose={() => setFlow(null)} />}{flow === 'online' && <OnlineFlow t={i} onClose={() => setFlow(null)} />}
  </aside>
}
