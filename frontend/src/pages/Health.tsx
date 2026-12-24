import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, dayTime, refresh, useGet, type Problem } from '../api'
import { Button, cx, Empty, Loading, Page, Panel, useRun, useUI } from '../ui'

export default function Health() {
  const q = useGet<Problem[]>('/health'), run = useRun(), { ask } = useUI(), [busy, setBusy] = useState(false)
  if (!q.data) return <Loading error={q.error} retry={q.refetch} />
  const resolve = async (p: Problem, online: boolean) => {
    if (!online && !await ask({ title: "Elle n'est pas sur le réseau ?", yes: "J'ai vérifié, elle n'y est pas", body: 'Regardez aussi dans les brouillons et les vidéos privées. Si vous vous trompez, un nouvel envoi la publierait deux fois.' })) return
    setBusy(true); if (await run(() => api(`/targets/${p.target_id}/resolve`, 'POST', { online }), 'Noté')) refresh(); setBusy(false)
  }
  return <Page title="Santé" sub="Seulement ce qui ne va pas, et quoi faire. Les filtres ne cachent jamais un problème.">
    <Panel>{q.data.length === 0 ? <Empty title="Aucun problème">Tout fonctionne. Cette page se remplit seulement quand quelque chose demande votre attention.</Empty>
      : <ul className="divide-y divide-line">{q.data.map((p, i) => <li key={i} className="flex items-start gap-4 px-5 py-4"><span title={p.severity === 'red' ? 'Important' : 'À surveiller'} className={cx('mt-[7px] size-2 shrink-0 rounded-full', p.severity === 'red' ? 'bg-bad' : 'bg-warn')} />
        <div className="min-w-0 flex-1"><h2>{p.title}</h2><p className="mt-0.5 max-w-[70ch] text-mut">{p.why}{p.until && ` Reprise ${dayTime(p.until)}.`}{p.since && ` Dernier relevé ${dayTime(p.since)}.`}</p><p className="mt-1.5 max-w-[70ch]">{p.fix}</p></div>
        {p.kind === 'uncertain' ? <div className="flex flex-col gap-2"><Button disabled={busy} onClick={() => resolve(p, true)}>Elle y est</Button><Button disabled={busy} onClick={() => resolve(p, false)}>Elle n'y est pas</Button></div>
          : p.link && <Link to={p.link} className="inline-flex h-8 shrink-0 items-center rounded-[7px] border border-line px-3 text-[13px] font-medium transition-colors hover:border-strong hover:bg-hover">Corriger</Link>}</li>)}</ul>}</Panel></Page>
}
