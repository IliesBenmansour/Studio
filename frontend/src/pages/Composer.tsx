import { Check, Copy, Trash2 } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api, CAPMAX, drop, FORMAT, LANG, local, mode, NET, qc, refresh, store, useBoot, useGet, type Item, type Media, type Post, type Target } from '../api'
import { useFilters } from '../filters'
import { OnlineFlow, ScheduleFlow, SendFlow, useCopy } from '../Flow'
import { NoMusic, Player, Upload } from '../media'
import { Badge, Button, cx, Field, Loading, Modal, Page, Segments, Select, Thumb, useRun, useUI, Who } from '../ui'

type Draft = { project_id: number | null; media_id: number | null; title: string; caption: string; script: string; format: string; language: string; ai_content: boolean; targets: { account_id: number; caption: string | null }[] }
const LOCKED = ['scheduled', 'sending', 'uncertain', 'published']
const toDraft = (p: Post): Draft => ({ project_id: p.project_id, media_id: p.media_id, title: p.title, caption: p.caption, script: p.script, format: p.format, language: p.language, ai_content: p.ai_content,
  targets: p.targets.map(t => ({ account_id: t.account_id, caption: t.caption })) })

/** Copie de secours gardée à chaque frappe, au cas où la fenêtre se ferme avant l'enregistrement. */
const spare = (id: number | null) => `brouillon.${mode}.${id ?? 'new'}`
const readSpare = (id: number | null): Draft | null => { try { return JSON.parse(store.get(spare(id)) || 'null') } catch { return null } }

export default function Composer() {
  const { id } = useParams(), [qs] = useSearchParams(), nav = useNavigate(), boot = useBoot(), run = useRun(), { ask } = useUI(), copy = useCopy(), { f } = useFilters()
  const [post, setPost] = useState<Post | null>(null), [d, setD] = useState<Draft | null>(null), [state, setState] = useState<'saved' | 'saving' | 'error' | 'new'>('new'), [error, setError] = useState('')
  const [view, setView] = useState(0), [picker, setPicker] = useState(false), [flow, setFlow] = useState<{ k: 'schedule' | 'online' | 'send'; t: Target } | null>(null)
  const cur = useRef<{ id: number | null; d: Draft | null; dirty: boolean; chain: Promise<void> }>({ id: null, d: null, dirty: false, chain: Promise.resolve() })
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined)

  useEffect(() => { // une création remplace /new par /ID sans recharger l'écran
    if (id !== 'new' && Number(id) === cur.current.id) return
    let alive = true
    clearTimeout(timer.current); cur.current = { id: null, d: null, dirty: false, chain: Promise.resolve() }; setPost(null); setD(null); setError(''); setView(0)
    if (id === 'new') {
      const make = async () => {
        const kept = qs.get('media') ? null : readSpare(null)
        if (kept) { cur.current.d = kept; cur.current.dirty = true; setD(kept); flush().catch(() => {}); return }
        const m = qs.get('media') ? (await api<Media[]>('/media')).find(x => x.id === Number(qs.get('media'))) : undefined
        if (!alive) return
        const pid = m?.project_id ?? (f.project ? Number(f.project) : boot.projects[0]?.id ?? null), accs = boot.accounts.filter(a => a.project_id === pid)
        const x: Draft = { project_id: pid, media_id: m?.id ?? null, title: m?.title ?? '', caption: '', script: '', format: m?.format ?? accs[0]?.formats[0] ?? 'ai_video', language: m?.language ?? accs[0]?.language ?? 'fr', ai_content: (m?.format ?? accs[0]?.formats[0]) === 'ai_video', targets: accs.map(a => ({ account_id: a.id, caption: null })) }
        cur.current.d = x; setD(x); setState('new'); if (m) { cur.current.dirty = true; flush() }
      }
      make().catch(e => setError((e as Error).message))
    } else api<Post>(`/posts/${id}`).then(p => { if (alive) { cur.current = { id: p.id, d: toDraft(p), dirty: false, chain: Promise.resolve() }; setPost(p); setD(toDraft(p)); setState('saved')
      const kept = readSpare(p.id); if (kept) { cur.current.d = kept; cur.current.dirty = true; setD(kept); flush().catch(() => {}) } } }).catch(e => alive && setError(e.message))
    return () => { alive = false }
  }, [id]) // eslint-disable-line

  /** Les enregistrements se suivent un par un : le dernier texte tapé gagne toujours. */
  const flush = () => {
    clearTimeout(timer.current); const c = cur.current
    c.chain = c.chain.then(async () => {
      if (!c.dirty || !c.d) return
      c.dirty = false; if (cur.current === c) setState('saving')
      try {
        const made = c.id === null, p = await api<Post>(made ? '/posts' : `/posts/${c.id}`, made ? 'POST' : 'PUT', c.d, { keepalive: JSON.stringify(c.d).length < 15000 })
        if (made && !c.dirty) drop(spare(null))
        else if (made) { drop(spare(null)); store.set(spare(p.id), JSON.stringify(c.d)) }
        else if (!c.dirty) drop(spare(p.id))
        c.id = p.id; if (cur.current === c) { setPost(p); setState(c.dirty ? 'saving' : 'saved'); setError(''); if (made && location.pathname.endsWith('/new')) nav(`/publication/${p.id}`, { replace: true }) }
        qc.invalidateQueries()
      } catch (e) { c.dirty = true; if (cur.current === c) { setState('error'); setError((e as Error).message) } throw e }
    })
    const r = c.chain; c.chain = r.catch(() => {}); return r
  }
  const edit = (x: Partial<Draft>, now?: boolean) => {
    const c = cur.current; c.d = { ...c.d!, ...x }; c.dirty = true; store.set(spare(c.id), JSON.stringify(c.d)); setD(c.d); setState('saving'); clearTimeout(timer.current)
    if (now) flush().catch(() => {}); else timer.current = setTimeout(() => flush().catch(() => {}), 400)
  }
  useEffect(() => {
    const h = () => { flush().catch(() => {}) }
    addEventListener('pagehide', h); return () => { removeEventListener('pagehide', h); h() }
  }, []) // eslint-disable-line
  const reload = async () => { if (cur.current.id) { const p = await api<Post>(`/posts/${cur.current.id}`); setPost(p); refresh() } }
  const sending = !!post?.targets.some(t => t.status === 'sending')
  useEffect(() => { if (!sending) return; const h = setInterval(() => reload().catch(() => {}), 4000); return () => clearInterval(h) }, [sending]) // eslint-disable-line
  const act = (fn: () => Promise<unknown>, ok?: string) => run(async () => { await flush(); await fn(); await reload() }, ok)

  if (!d) return error ? <Loading error={new Error(error)} retry={() => nav('/')} /> : <Loading />
  const accs = d.targets.map(t => boot.accounts.find(a => a.id === t.account_id)!).filter(Boolean), shown = accs[Math.min(view, accs.length - 1)]
  const media = post?.media && post.media.id === d.media_id ? post.media : null, ok = media?.state === 'ok'
  const locked = !!post?.targets.some(t => LOCKED.includes(t.status))
  const cap = (aid: number) => d.targets.find(t => t.account_id === aid)?.caption ?? d.caption
  const setCap = (aid: number, c: string | null) => edit({ targets: d.targets.map(t => t.account_id === aid ? { ...t, caption: c } : t) })
  const item = (t: Target): Item => ({ ...t, post_id: post!.id, caption: cap(t.account_id), title: d.title, format: d.format, language: d.language, media_id: d.media_id, ai_content: Number(d.ai_content), project_id: d.project_id!, thumb: null, kind: null, no_music: 1 })

  return <Page title={d.title || 'Nouvelle publication'} sub={<span aria-live="polite" className={cx(state === 'error' && 'text-bad')}>{{ new: "S'enregistre dès que vous écrivez", saving: 'Enregistrement…', saved: 'Enregistré', error: `Non enregistré : ${error}` }[state]}</span>}
    actions={post && <Button kind="ghost" icon={<Trash2 size={15} />} onClick={async () => { if (await ask({ title: 'Supprimer cette publication ?', body: 'Le texte et les dates seront effacés. Le fichier reste dans la bibliothèque.', yes: 'Supprimer', danger: true }) && await run(() => { cur.current.dirty = false; drop(spare(post.id)); return api(`/posts/${post.id}`, 'DELETE') }, 'Supprimée')) { refresh(); nav('/calendrier') } }}>Supprimer</Button>}>
    <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_280px]"><div className="min-w-0 space-y-8">
      <section><h2 className="mb-2">Vidéo ou diaporama</h2>
        {media ? <div className="rounded-[10px] border border-line bg-panel p-4"><div className="flex items-center gap-3"><Thumb file={media.thumb} className="h-14 w-10" /><div className="min-w-0 flex-1"><p className="truncate font-medium">{media.title}</p><p className="text-[12.5px] text-mut">{FORMAT[media.format]}</p></div>
          {!locked && <Button onClick={() => setPicker(true)}>Changer</Button>}</div><div className="mt-4 border-t border-line pt-4"><NoMusic m={media} onChange={() => reload()} /></div></div>
          : <Upload defaults={d} onDone={m => edit({ media_id: m.id, format: m.format }, true)}><Button kind="ghost" onClick={() => setPicker(true)}>Prendre dans la bibliothèque</Button></Upload>}</section>

      <section className="space-y-4"><Field label="Titre" hint={d.targets.some(t => boot.accounts.find(a => a.id === t.account_id)?.network === 'youtube') ? `Affiché sur YouTube, 100 caractères maximum (${d.title.length}).` : 'Pour vous repérer dans Studio.'}><input className="field" maxLength={200} value={d.title} onChange={e => edit({ title: e.target.value })} placeholder="Et si…" /></Field>
        <Field label="Légende commune"><textarea className="field min-h-28 resize-y" value={d.caption} maxLength={5000} onChange={e => edit({ caption: e.target.value })} placeholder="Le texte qui accompagne la vidéo, avec vos hashtags" /></Field>
        <details className="group" open={!!d.script && !d.media_id}><summary className="cursor-pointer text-[13px] font-medium text-mut hover:text-ink">Texte de la voix off et notes</summary><textarea aria-label="Texte de la voix off" className="field mt-2 min-h-56 resize-y" value={d.script} maxLength={20000} onChange={e => edit({ script: e.target.value })} /></details></section>

      <section><h2>Comptes</h2><p className="mb-3 text-mut">Choisissez où publier. Chaque compte peut avoir sa propre légende.</p>
        <ul className="divide-y divide-line rounded-[10px] border border-line bg-panel">{boot.accounts.map(a => { const x = d.targets.find(t => t.account_id === a.id), t = post?.targets.find(y => y.account_id === a.id), fixed = !!t && LOCKED.includes(t.status), over = cap(a.id).length > CAPMAX[a.network]
          return <li key={a.id} className="p-4"><div className="flex items-center gap-3"><label className="flex min-w-0 flex-1 cursor-pointer items-center gap-2.5"><input type="checkbox" className="mt-0!" checked={!!x} disabled={fixed} onChange={e => { edit({ targets: e.target.checked ? [...d.targets, { account_id: a.id, caption: null }] : d.targets.filter(y => y.account_id !== a.id) }, true); if (e.target.checked) setView(d.targets.length) }} /><Who a={a} /></label>{t && x && <Badge s={t.status} />}</div>
            {x && <div className="mt-3 space-y-3 sm:pl-[26px]">
              {x.caption !== null ? <div><textarea aria-label={`Légende pour ${NET[a.network]}`} className="field min-h-24 resize-y" disabled={fixed} value={x.caption} maxLength={5000} onChange={e => setCap(a.id, e.target.value)} />
                <div className="mt-1 flex justify-between text-[12.5px] text-mut"><button type="button" disabled={fixed} className="hover:text-ink" onClick={() => setCap(a.id, null)}>Revenir à la légende commune</button><span className={cx('num', over && 'text-bad')}>{x.caption.length} / {CAPMAX[a.network]}</span></div></div>
                : (!fixed || over) && <div className="flex items-center gap-4 text-[13px]">{!fixed && <button type="button" className="text-acc hover:underline" onClick={() => setCap(a.id, d.caption)}>Personnaliser la légende</button>}{over && <span className="text-bad">Légende trop longue pour {NET[a.network]}</span>}</div>}
              {t && <When t={t} ok={ok} act={act} hasMedia={!!media} />}
              {t?.send_error && <p className="text-[13px] text-bad">{t.send_error}</p>}
              {t && <div className="flex flex-wrap gap-2">
                {t.status === 'draft' && <Button kind="main" disabled={!ok || over} title={!ok ? 'Cochez d\'abord « Sans musique »' : undefined} icon={<Check size={14} />} onClick={() => act(() => api(`/targets/${t.id}/status`, 'POST', { status: 'ready' }), 'Prête')}>Marquer comme prête</Button>}
                {t.status === 'ready' && t.scheduled_at && new Date(t.scheduled_at) > new Date() && <Button kind="main" onClick={() => flush().then(() => setFlow({ k: 'schedule', t }), () => {})}>Programmer sur {NET[a.network]}</Button>}
                {t.status === 'ready' && boot.posting_enabled && a.upload_ready && <Button onClick={() => flush().then(() => setFlow({ k: 'send', t }), () => {})}>{a.network === 'youtube' ? 'Envoyer automatiquement' : 'Publier automatiquement'}</Button>}
                {(t.status === 'scheduled' || t.status === 'ready') && <Button onClick={() => setFlow({ k: 'online', t })}>C'est en ligne</Button>}
                {(t.status === 'ready' || t.status === 'scheduled') && <Button kind="ghost" onClick={async () => { if (t.status === 'ready' || await ask({ title: 'Repasser en brouillon ?', yes: 'Repasser en brouillon', body: `Studio ne peut pas annuler la programmation sur ${NET[a.network]}. Annulez-la d'abord là-bas.` })) act(() => api(`/targets/${t.id}/status`, 'POST', { status: 'draft' })) }}>Repasser en brouillon</Button>}</div>}</div>}</li> })}
          {boot.accounts.length === 0 && <li className="p-5 text-mut">Ajoutez d'abord un compte dans les réglages.</li>}</ul></section>

      <section className="grid gap-4 sm:grid-cols-3"><Field label="Projet"><Select value={String(d.project_id ?? '')} onValue={v => edit({ project_id: v ? Number(v) : null }, true)} options={[['', 'Aucun projet'], ...boot.projects.map(p => [String(p.id), p.name] as [string, string])]} /></Field>
        <Field label="Format"><Select value={d.format} onValue={v => edit({ format: v }, true)} options={Object.entries(FORMAT)} /></Field><Field label="Langue"><Select value={d.language} onValue={v => edit({ language: v }, true)} options={Object.entries(LANG)} /></Field>
        <label className="flex cursor-pointer items-start gap-2.5 sm:col-span-3"><input type="checkbox" checked={d.ai_content} onChange={e => edit({ ai_content: e.target.checked }, true)} /><span>Contenu créé avec l'IA<span className="block text-[12.5px] text-mut">Studio vous rappellera de le signaler sur le réseau.</span></span></label></section>
    </div>

    <aside className="lg:sticky lg:top-6 lg:self-start" aria-label="Aperçu sur téléphone">{accs.length > 1 && <div className="mb-3 flex justify-center">{accs.length <= 3 && new Set(accs.map(a => a.network)).size === accs.length
      ? <Segments label="Aperçu du compte" value={String(shown.id)} onValue={v => setView(accs.findIndex(a => a.id === Number(v)))} options={accs.map(a => [String(a.id), NET[a.network]])} />
      : <Select label="Aperçu du compte" value={String(shown.id)} onValue={v => setView(accs.findIndex(a => a.id === Number(v)))} options={accs.map(a => [String(a.id), `${NET[a.network]} @${a.handle}`])} />}</div>}
      <div className="mx-auto w-[260px] overflow-hidden rounded-[30px] border-[6px] border-strong bg-black"><div className="relative aspect-[9/18] text-white">
        {media ? <Player m={media} className="absolute! inset-0" /> : <div className="absolute inset-0 grid place-items-center bg-[#1b1c1e] px-8 text-center text-[13px] text-white/60">Votre vidéo s'affichera ici</div>}
        <div className="pointer-events-none absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/80 to-transparent px-3.5 pb-5 pt-14"><p className="text-[13px] font-semibold">@{shown?.handle ?? 'compte'}</p>
          {shown?.network === 'youtube' && <p className="mt-0.5 line-clamp-2 text-[13px]">{d.title}</p>}{shown?.network !== 'youtube' && <p className="mt-0.5 line-clamp-4 whitespace-pre-wrap break-words text-[12.5px] leading-snug text-white/90">{shown ? cap(shown.id) : d.caption}</p>}</div></div></div>
      <p className="mt-3 text-center text-[12.5px] text-mut">Aperçu approximatif</p>{shown && <div className="mt-2 flex justify-center"><Button kind="ghost" icon={<Copy size={14} />} onClick={() => copy(cap(shown.id))}>Copier la légende</Button></div>}</aside></div>
    {picker && <Picker onClose={() => setPicker(false)} onPick={m => { setPicker(false); edit({ media_id: m.id, format: m.format }, true) }} />}
    {flow?.k === 'send' && <SendFlow id={flow.t.id} onClose={() => { setFlow(null); reload() }} />}
    {flow?.k === 'schedule' && <ScheduleFlow t={item(flow.t)} onClose={() => { setFlow(null); reload() }} />}{flow?.k === 'online' && <OnlineFlow t={flow.t} onClose={() => { setFlow(null); reload() }} />}
  </Page>
}

function When({ t, ok, act, hasMedia }: { t: Target; ok: boolean; hasMedia: boolean; act: (f: () => Promise<unknown>, ok?: string) => Promise<boolean> }) {
  const at = t.scheduled_at ? local(t.scheduled_at) : '', [v, setV] = useState(at), { ask, toast } = useUI()
  useEffect(() => setV(at), [at])
  const save = async (w: string) => {
    if (t.status === 'scheduled' && !await ask({ title: `Déjà programmée sur ${NET[t.network]}`, yes: 'Changer la date', body: `Vous devrez aussi changer la date sur ${NET[t.network]}. Studio vous le rappellera.` })) return setV(at)
    if (!await act(() => api(`/targets/${t.id}/plan`, 'POST', { local: w }), 'Date enregistrée')) setV(at)
  }
  const slot = async () => { try { const s = (await api<{ local: string | null }>(`/accounts/${t.account_id}/next-slot`)).local; if (s) save(s); else toast('Aucun créneau libre. Ajoutez des horaires à ce compte dans les réglages.', true) } catch (e) { toast((e as Error).message, true) } }
  if (['published', 'sending', 'uncertain'].includes(t.status)) return null
  return <div><div className="flex flex-wrap items-center gap-2"><input type="datetime-local" aria-label={`Date et heure pour ${NET[t.network]}`} className="field h-8 w-auto! py-0! text-[13px]" disabled={!ok} value={v} onChange={e => setV(e.target.value)} />
    {v && v !== at ? <Button onClick={() => save(v)}>Enregistrer la date</Button> : <Button disabled={!ok} onClick={slot}>Prochain créneau libre</Button>}</div>
    {!ok && <p className="mt-1.5 text-[12.5px] text-mut">{hasMedia ? 'Cochez « Sans musique » pour choisir une date.' : 'Ajoutez une vidéo pour choisir une date.'}</p>}
    {!!t.needs_reschedule && <p className="mt-1.5 text-[12.5px] text-warn">À changer aussi sur {NET[t.network]}.</p>}</div>
}

function Picker({ onClose, onPick }: { onClose: () => void; onPick: (m: Media) => void }) {
  const q = useGet<Media[]>('/media')
  return <Modal title="Prendre dans la bibliothèque" wide onClose={onClose}>{q.data?.length === 0 && <p className="py-6 text-center text-mut">La bibliothèque est vide.</p>}
    <ul className="grid grid-cols-3 gap-3 sm:grid-cols-5">{q.data?.map(m => <li key={m.id}><button type="button" className="group w-full text-left" onClick={() => onPick(m)}><Thumb file={m.thumb} className="aspect-[9/14] w-full transition-opacity group-hover:opacity-80" /><span className="mt-1.5 line-clamp-2 text-[12.5px] leading-snug">{m.title}</span></button></li>)}</ul></Modal>
}
