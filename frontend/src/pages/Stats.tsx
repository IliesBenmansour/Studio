import { ArrowDown, ArrowUp } from 'lucide-react'
import { useMemo, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Bars } from '../Chart'
import { api, date, dayTime, FORMAT, mode, plural, refresh, store, useGet, type RemotePost, type Stats as S } from '../api'
import { useQs } from '../filters'
import { Button, cx, Empty, Loading, Page, Panel, Section, Segments, Select, useRun, Value, Who } from '../ui'

type P = '7' | '28' | '90' | 'all'
type Key = 'title' | 'account' | 'published_at' | 'views' | 'gain' | 'likes' | 'comments' | 'shares'
const COLS: [Key, string][] = [['title', 'Publication'], ['account', 'Compte'], ['published_at', 'Publiée le'], ['views', 'Vues'], ['gain', 'Gagnées'], ['likes', "J'aime"], ['comments', 'Comm.'], ['shares', 'Partages']]
const val = (p: RemotePost, k: Key) => k === 'account' ? p.network + p.handle : p[k]

export default function Stats() {
  const [period, setPeriod] = useState<P>((['7', '28', '90', 'all'].find(x => x === store.get('period')) ?? '28') as P)
  const [sort, setSort] = useState<{ k: Key; up: boolean }>({ k: 'gain', up: false }), [limit, setLimit] = useState(25)
  const q = useGet<S>(`/stats?period=${period}&${useQs()}`), run = useRun()
  const rows = useMemo(() => [...(q.data?.posts ?? [])].sort((a, b) => {
    const x = val(a, sort.k), y = val(b, sort.k)
    if (x === null || y === null) return x === y ? 0 : x === null ? 1 : -1 // les valeurs absentes restent en bas dans les deux sens
    const c = typeof x === 'number' ? x - (y as number) : String(x).localeCompare(String(y), 'fr')
    return sort.up ? c : -c
  }), [q.data, sort])
  if (!q.data) return <Loading error={q.error} retry={q.refetch} />
  const d = q.data, t = d.totals, measured = d.daily.some(x => x.gain !== null), missing = d.posts.length - d.posts.filter(p => p.gain !== null).length
  const Stat = ({ l, children, note }: { l: string; children: ReactNode; note?: string | false }) => <div className="px-5 py-4"><dt className="text-[13px] text-mut">{l}</dt>
    <dd className="mt-1 text-[24px] font-semibold leading-tight tracking-tight">{children}</dd>{note && <p className="mt-1 text-[12px] text-mut">{note}</p>}</div>
  return <Page title="Statistiques" sub={d.since ? `Relevés depuis le ${date(d.since)}` : 'Aucun chiffre relevé'} actions={
    <Segments label="Période" value={period} onValue={v => { setPeriod(v); store.set('period', v) }} options={[['7', '7 jours'], ['28', '28 jours'], ['90', '90 jours'], ['all', 'Tout']]} />}>
    <Panel><dl className="grid grid-cols-2 divide-line border-b border-line max-md:divide-y md:grid-cols-4 md:divide-x">
      <Stat l={period === 'all' ? 'Vues gagnées depuis le premier relevé' : 'Vues gagnées'} note={t.gain_missing > 0 && `${plural(t.gain_missing, 'publication')} sans assez de relevés`}><Value v={t.gain} exact={t.exact} /></Stat>
      <Stat l="Vues au total" note={t.views_missing > 0 && `${plural(t.views_missing, 'valeur')} non lues`}><Value v={t.views} exact={!t.views_missing} /></Stat>
      <Stat l="J'aime au total" note={t.likes_missing > 0 && `${plural(t.likes_missing, 'valeur')} non lues`}><Value v={t.likes} exact={!t.likes_missing} /></Stat>
      <Stat l="Abonnés" note={t.followers_missing > 0 && `${plural(t.followers_missing, 'compte')} sans chiffre`}><Value v={t.followers} exact={!t.followers_missing} /></Stat></dl>
      <div className="p-5"><h2 className="mb-3">Vues gagnées par jour</h2>{measured ? <><Bars data={d.daily} height={220} />
        {d.daily.some(x => x.gain === null) && <p className="mt-3 text-[12.5px] text-mut">Pointillés : jours sans mesure. Studio ne les remplit pas avec une estimation.</p>}</>
        : <Empty title="Pas encore assez d'historique">Il faut des relevés sur deux jours de suite. Studio lit TikTok une fois par jour, et les autres réseaux toutes les heures tant qu'il est ouvert.</Empty>}</div></Panel>
    {d.unknown_format > 0 && <p className="mt-3 text-[13px] text-mut">{plural(d.unknown_format, 'publication')} sans format connu, donc non comptées ici. Enlevez le filtre pour leur donner un format.</p>}

    <Section title="Par compte" className="mt-8"><Panel className="overflow-x-auto"><table className="w-full"><thead><tr className="border-b border-line text-left text-[12.5px] text-mut">
      {['Compte', 'Publications', 'Vues', 'Vues gagnées', 'Abonnés', 'Abonnés gagnés'].map((h, i) => <th key={h} className={cx('px-4 py-2 font-medium', i > 0 && 'text-right')}>{h}</th>)}</tr></thead>
      <tbody className="divide-y divide-line">{d.accounts.map(a => <tr key={a.id}><td className="px-4 py-2.5"><Who a={a} /></td><td className="num px-4 text-right"><Value v={a.posts} /></td>
        <td className="px-4 text-right"><Value v={a.views} exact={!a.views_missing} /></td><td className="px-4 text-right"><Value v={a.gain} exact={a.exact} sign /></td>
        <td className="px-4 text-right" title={a.followers_at ? `Relevé ${dayTime(a.followers_at)}` : undefined}><Value v={a.followers} /></td><td className="px-4 text-right"><Value v={a.followers_gain} exact={a.followers_exact} sign /></td></tr>)}</tbody></table>
      {d.accounts.length === 0 && <Empty title="Aucun compte pour ce filtre" />}</Panel></Section>

    <Section title="Par publication" className="mt-8" right={missing > 0 && <span className="text-[12.5px] text-mut">– : pas assez de relevés ou chiffre non fourni</span>}><Panel className="overflow-x-auto">
      {rows.length === 0 ? <Empty title="Aucune publication relevée" action={mode === 'real' ? <Link to="/reglages" className="text-acc hover:underline">Ouvrir les réglages</Link> : undefined}>Lisez un compte, tapez vos chiffres ou importez un export TikTok Studio.</Empty>
        : <table className="w-full min-w-[860px] table-fixed"><colgroup><col /><col className="w-[17%]" /><col className="w-[13%]" /><col className="w-[9%]" /><col className="w-[15%]" /><col className="w-[8%]" /><col className="w-[8%]" /><col className="w-[9%]" /></colgroup><thead><tr className="border-b border-line text-left text-[12.5px] text-mut">{COLS.map(([k, l], i) => <th key={k} aria-sort={sort.k === k ? (sort.up ? 'ascending' : 'descending') : 'none'} className={cx('px-3 py-1 font-medium first:pl-4', i > 2 && 'text-right')}>
          <button type="button" className={cx('inline-flex h-7 items-center gap-1 whitespace-nowrap hover:text-ink', sort.k === k && 'text-ink')} onClick={() => setSort({ k, up: sort.k === k ? !sort.up : k === 'title' || k === 'account' })}>{l}{sort.k === k && (sort.up ? <ArrowUp size={12} /> : <ArrowDown size={12} />)}</button></th>)}</tr></thead>
          <tbody className="divide-y divide-line">{rows.slice(0, limit).map(p => <tr key={p.id} className="hover:bg-hover">
            <td className="py-2 pl-4 pr-3"><span className="block truncate font-medium" title={p.title}>{p.title || 'Sans titre'}</span>
              {p.format ? <span className="text-[12px] text-mut">{FORMAT[p.format]}</span> : <Select label="Format de la publication" className="mt-0.5 h-6! w-36! text-[12px]" value="" onValue={async v => { if (v && await run(() => api(`/remote-posts/${p.id}`, 'PATCH', { format: v }))) refresh() }} options={[['', 'Choisir un format'], ...Object.entries(FORMAT)]} />}</td>
            <td className="truncate px-3 text-[13px]"><Who a={p} /></td><td className="num whitespace-nowrap px-3 text-[13px] text-mut">{p.published_at ? date(p.published_at) : '–'}</td>
            {([[p.views], [p.gain, p.exact, true], [p.likes], [p.comments], [p.shares]] as [number | null, boolean?, boolean?][]).map(([v, e, s], i) => <td key={i} className="px-3 text-right"><Value v={v} exact={e} sign={s} /></td>)}</tr>)}</tbody></table>}
      {rows.length > limit && <div className="border-t border-line p-2 text-center"><Button kind="ghost" onClick={() => setLimit(limit + 50)}>Afficher plus ({rows.length - limit})</Button></div>}</Panel></Section>
  </Page>
}
