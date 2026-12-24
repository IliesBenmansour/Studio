import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, FORMAT, LANG, plural, refresh, useGet, type Media } from '../api'
import { useFilters, useQs } from '../filters'
import { NoMusic, Player, Upload } from '../media'
import { Button, Empty, Loading, Modal, Page, Panel, Thumb, useRun, useUI } from '../ui'

const length = (s: number) => `${Math.floor(s / 60)}:${String(Math.round(s) % 60).padStart(2, '0')}`

export default function Library() {
  const q = useGet<Media[]>('/media?' + useQs()), { f } = useFilters(), [open, setOpen] = useState<number | null>(null)
  if (!q.data) return <Loading error={q.error} retry={q.refetch} />
  const m = q.data.find(x => x.id === open), filtered = Object.values(f).some(Boolean)
  return <Page title="Bibliothèque" sub={q.data.length ? plural(q.data.length, 'élément') : undefined}>
    <Upload onDone={x => setOpen(x.id)} className="mb-7" />
    {q.data.length === 0 ? <Panel><Empty title={filtered ? 'Rien pour ce filtre' : 'Votre bibliothèque est vide'}>{filtered ? 'Changez ou effacez les filtres en haut de la page.' : 'Ajoutez votre première vidéo ci-dessus. Studio en garde une copie dans son dossier.'}</Empty></Panel>
      : <ul className="grid grid-cols-[repeat(auto-fill,minmax(150px,1fr))] gap-x-4 gap-y-6">{q.data.map(x => <li key={x.id}><button type="button" onClick={() => setOpen(x.id)} className="group block w-full rounded-lg text-left">
        <span className="relative block overflow-hidden rounded-lg"><Thumb file={x.state === 'missing' ? null : x.thumb} className="aspect-[9/14] w-full rounded-lg! transition-transform duration-200 group-hover:scale-[1.02]" />
          <span className="num absolute bottom-1.5 right-1.5 rounded bg-black/65 px-1.5 py-px text-[11.5px] text-white">{x.kind === 'slideshow' ? plural(x.files.length, 'image') : x.duration ? length(x.duration) : 'vidéo'}</span></span>
        <span className="mt-2 block truncate font-medium">{x.title}</span><span className="block truncate text-[12.5px] text-mut">{FORMAT[x.format]} · {x.uses ? plural(x.uses, 'publication') : 'pas utilisé'}</span>
        {x.state !== 'ok' && <span className={`mt-0.5 flex items-center gap-1.5 text-[12.5px] ${x.state === 'missing' ? 'text-bad' : 'text-warn'}`}><span className="size-1.5 rounded-full bg-current" />{x.state === 'missing' ? 'Fichier introuvable' : 'À confirmer'}</span>}</button></li>)}</ul>}
    {m && <Detail m={m} onClose={() => setOpen(null)} />}</Page>
}

function Detail({ m, onClose }: { m: Media; onClose: () => void }) {
  const run = useRun(), { ask } = useUI(), nav = useNavigate(), [title, setTitle] = useState(m.title)
  return <Modal title="Détail" wide onClose={onClose}><div className="grid gap-6 sm:grid-cols-[230px_1fr]"><Player m={m} className="aspect-[9/16] overflow-hidden rounded-lg" />
    <div className="flex flex-col"><input className="field font-medium" aria-label="Nom" value={title} maxLength={200} onChange={e => setTitle(e.target.value)} onBlur={async () => { if (title !== m.title && await run(() => api(`/media/${m.id}`, 'PATCH', { title }))) refresh() }} />
      <dl className="mt-4 grid grid-cols-[90px_1fr] gap-y-1.5 text-[13px]"><dt className="text-mut">Format</dt><dd>{FORMAT[m.format]}</dd><dt className="text-mut">Langue</dt><dd>{LANG[m.language]}</dd>
        {m.width && <><dt className="text-mut">Taille</dt><dd className="num">{m.width} × {m.height}</dd></>}{m.duration && <><dt className="text-mut">Durée</dt><dd className="num">{length(m.duration)}</dd></>}</dl>
      <div className="mt-5 border-t border-line pt-5"><NoMusic m={m} /></div>
      <div className="mt-auto flex justify-between gap-2 pt-6"><Button kind="danger" disabled={!!m.uses} title={m.uses ? 'Utilisé par une publication' : undefined} onClick={async () => {
        if (await ask({ title: 'Supprimer ce fichier ?', body: `« ${m.title} » sera effacé de la bibliothèque de Studio. Votre fichier d'origine n'est pas touché. Cette action est définitive.`, yes: 'Supprimer', danger: true }) && await run(() => api(`/media/${m.id}`, 'DELETE'), 'Supprimé')) { onClose(); refresh() } }}>Supprimer</Button>
        <Button kind="main" onClick={() => nav(`/publication/new?media=${m.id}`)}>Créer une publication</Button></div></div></div></Modal>
}
