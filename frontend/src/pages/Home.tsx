import { ChevronRight } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Bars } from '../Chart'
import { date, dayTime, NET, plural, refresh, time, useBoot, useGet, type Day, type Item, type Network, type Problem, type Task, type Totals } from '../api'
import { useQs } from '../filters'
import { OnlineFlow, ScheduleFlow } from '../Flow'
import { Badge, Button, cx, Empty, itemTitle, Loading, Page, Panel, Section, Thumb, Value, Who } from '../ui'

type HomeData = { today: Item[]; tomorrow: Item[]; tasks: Task[]; problems: Problem[]; ready: { id: number; network: Network; handle: string; days: number | null }[]
  stats: { totals: Totals; daily: Day[]; since: string | null }; drafts: number }

const WHAT: Record<Task['task'], (t: Task) => string> = {
  schedule: t => `À programmer sur ${NET[t.network]} pour ${dayTime(t.scheduled_at!)}`,
  move: t => `Date changée : à modifier aussi sur ${NET[t.network]} (${dayTime(t.scheduled_at!)})`,
  date: () => 'Prêt, mais sans date',
  check: t => `Prévu ${dayTime(t.scheduled_at!)} : vérifiez que c'est en ligne`,
}

const DayList = ({ title, items, empty }: { title: string; items: Item[]; empty: string }) => <div className="min-w-0 p-5">
  <div className="mb-3 flex items-baseline justify-between"><h2>{title}</h2><span className="num text-[12.5px] text-mut">{items.length || ''}</span></div>
  {items.length === 0 ? <p className="py-2 text-mut">{empty}</p> : <ul className="-mx-2">{items.map(i => <li key={i.id}>
    <Link to={`/publication/${i.post_id}`} className="flex items-center gap-3 rounded-lg px-2 py-1.5 transition-colors hover:bg-hover">
      <span className="num w-11 shrink-0 text-mut">{time(i.scheduled_at!)}</span><Thumb file={i.thumb} className="h-10 w-7" />
      <span className="min-w-0 flex-1"><span className="block truncate font-medium">{itemTitle(i)}</span><span className="block truncate text-[12.5px]"><Who a={i} /></span></span><Badge s={i.status} /></Link></li>)}</ul>}
</div>

export default function Home() {
  const q = useGet<HomeData>('/home?' + useQs()), boot = useBoot()
  const [flow, setFlow] = useState<Task | null>(null), [all, setAll] = useState(false)
  if (!q.data) return <Loading error={q.error} retry={q.refetch} />
  const d = q.data, t = d.stats.totals
  const known = d.ready.filter(r => r.days !== null), least = known.length ? Math.min(...known.map(r => r.days!)) : null
  const today = new Intl.DateTimeFormat('fr-FR', { timeZone: boot.timezone, weekday: 'long', day: 'numeric', month: 'long' }).format(new Date())
  const shown = all ? d.tasks : d.tasks.slice(0, 6)
  const red = d.problems.filter(p => p.severity === 'red').length
  const measured = d.stats.daily.some(x => x.gain !== null)
  return <Page title={today[0].toUpperCase() + today.slice(1)} sub={d.tasks.length ? `${plural(d.tasks.length, 'chose')} à faire à la main` : 'Rien à faire à la main pour le moment'}>
    {d.problems.length > 0 && <Link to="/sante" className="group mb-5 flex items-center gap-3 rounded-[10px] border border-line px-4 py-2.5 transition-colors hover:bg-hover">
      <span className={cx('size-2 shrink-0 rounded-full', red ? 'bg-bad' : 'bg-warn')} /><span className="min-w-0 flex-1 truncate"><span className="font-medium">{plural(d.problems.length, 'problème')}</span>
        <span className="text-mut"> · {d.problems[0].title}{d.problems.length > 1 && ` et ${plural(d.problems.length - 1, 'autre')}`}</span></span><ChevronRight size={16} className="text-mut transition-transform group-hover:translate-x-0.5" /></Link>}

    <Panel className="grid divide-line max-md:divide-y md:grid-cols-2 md:divide-x">
      <DayList title="Aujourd'hui" items={d.today} empty="Aucune publication prévue aujourd'hui." /><DayList title="Demain" items={d.tomorrow} empty="Aucune publication prévue demain." /></Panel>

    <div className="mt-8 grid gap-x-8 gap-y-8 lg:grid-cols-[1.45fr_1fr]">
      <Section title="À faire à la main" right={d.tasks.length > 6 && <Button kind="ghost" onClick={() => setAll(!all)}>{all ? 'Réduire' : `Tout voir (${d.tasks.length})`}</Button>}>
        <Panel>{d.tasks.length === 0 ? <Empty title="Tout est fait" action={d.drafts > 0 ? <Link to="/calendrier" className="text-acc hover:underline">Voir {plural(d.drafts, 'brouillon')}</Link> : undefined}>
          {d.drafts > 0 ? 'Vos brouillons attendent une vidéo, une date ou votre validation.' : 'Les publications prêtes à programmer apparaîtront ici.'}</Empty>
          : <ul className="divide-y divide-line">{shown.map(x => <li key={x.id} className="flex items-center gap-3 px-4 py-2.5"><Thumb file={x.thumb} className="h-10 w-7" />
            <div className="min-w-0 flex-1"><Link to={`/publication/${x.post_id}`} className="block truncate font-medium hover:underline">{itemTitle(x)}</Link>
              <p className="truncate text-[12.5px] text-mut" title={WHAT[x.task](x)}>{WHAT[x.task](x)} · @{x.handle}</p></div>
            {x.task === 'date' ? <Link to={`/publication/${x.post_id}`} className="inline-flex h-8 items-center rounded-[7px] border border-line px-3 text-[13px] font-medium hover:bg-hover">Choisir</Link>
              : <Button onClick={() => setFlow(x)}>{x.task === 'check' ? 'Vérifier' : x.task === 'move' ? 'Modifier' : 'Programmer'}</Button>}</li>)}</ul>}</Panel>
      </Section>
      <Section title="Jours d'avance" right={<span className="text-[12.5px] text-mut">jusqu'au premier trou</span>}>
        <Panel className="p-5">{d.ready.length === 0 ? <p className="text-mut">Aucun compte pour ce filtre.</p> : <>
          <p className="num text-[28px] font-semibold leading-none tracking-tight">{least === null ? '–' : plural(least, 'jour')}</p>
          <p className="mt-2 text-[12.5px] text-mut">{least === null ? 'Ajoutez vos horaires dans les réglages.' : least === 0 ? 'Le prochain créneau habituel est encore vide.' : 'de contenu prêt sur tous les comptes affichés.'}</p>
          <ul className="mt-4 space-y-2 border-t border-line pt-4">{d.ready.map(r => <li key={r.id} className="flex justify-between gap-3"><Who a={r} />
            <span className="num shrink-0">{r.days === null ? <span className="text-mut">sans horaires</span> : plural(r.days, 'jour')}</span></li>)}</ul></>}</Panel>
      </Section>
    </div>

    <Section title="7 derniers jours" className="mt-8" right={<Link to="/stats" className="text-[13px] text-mut hover:text-ink">Toutes les statistiques</Link>}>
      <Panel><dl className="grid grid-cols-3 divide-x divide-line border-b border-line">
        {([['Vues gagnées', t.gain, t.exact], ['Vues au total', t.views, t.views_missing === 0], ['Abonnés', t.followers, t.followers_missing === 0]] as const).map(([l, v, e]) =>
          <div key={l} className="px-5 py-4"><dt className="text-[13px] text-mut">{l}</dt><dd className="mt-1 text-[22px] font-semibold tracking-tight"><Value v={v} exact={e} /></dd></div>)}</dl>
        {measured ? <div className="p-5"><Bars data={d.stats.daily} height={170} /></div>
          : <Empty title="Pas encore d'historique">{d.stats.since ? `Premier relevé le ${date(d.stats.since)}. Il faut deux jours de relevés pour mesurer un gain.` : boot.accounts.some(a => a.last_ok && !a.videos) ? "Aucune vidéo publiée pour l'instant. Les chiffres apparaîtront après vos premières publications." : "Aucun chiffre n'a encore été lu. Testez la lecture ou tapez vos chiffres dans les réglages."}</Empty>}</Panel>
    </Section>
    {flow && (flow.task === 'check' ? <OnlineFlow t={flow} onClose={() => { setFlow(null); refresh() }} /> : <ScheduleFlow t={flow} onClose={() => setFlow(null)} />)}
  </Page>
}
