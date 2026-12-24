import { FolderUp, Pause, Play } from 'lucide-react'
import { useRef, useState, type ReactNode } from 'react'
import { api, fileUrl, FORMAT, LANG, refresh, useBoot, type Media } from './api'
import { Button, cx, Field, Modal, Select, useRun } from './ui'

export function NoMusic({ m, onChange, disabled }: { m: Media; onChange?: () => Promise<unknown>; disabled?: boolean }) {
  const run = useRun(), [wish, setWish] = useState<boolean | null>(null) // la coche répond tout de suite, puis suit le serveur
  return <label className="flex cursor-pointer items-start gap-2.5"><input type="checkbox" disabled={disabled || m.state === 'missing'} checked={wish ?? m.state === 'ok'} onChange={async e => {
    const v = e.target.checked; setWish(v); await run(async () => { await api(`/media/${m.id}`, 'PATCH', { no_music: v }); await onChange?.() }); await refresh(); setWish(null) }} />
    <span><span className="font-medium">Sans musique</span><span className="block text-[12.5px] text-mut">{m.state === 'missing' ? 'Le fichier est introuvable.' : m.state === 'changed' ? 'Le fichier a changé : vérifiez-le et recochez.'
      : 'Je confirme que ce contenu ne contient aucune musique. La voix off et les bruitages sont permis.'}</span></span></label>
}

export function Player({ m, className }: { m: Media; className?: string }) {
  const v = useRef<HTMLVideoElement>(null), [on, setOn] = useState(false), [i, setI] = useState(0)
  if (m.state === 'missing') return <div className={cx('grid place-items-center bg-hover p-4 text-center text-[13px] text-mut', className)}>Fichier introuvable</div>
  if (m.kind === 'slideshow') return <div className={cx('relative', className)}><img src={fileUrl(m.files[Math.min(i, m.files.length - 1)])} alt={`Image ${i + 1} sur ${m.files.length}`} className="size-full object-cover" />
    {m.files.length > 1 && <div className="absolute inset-x-0 bottom-2 flex justify-center gap-1">{m.files.map((f, k) => <button key={f} type="button" aria-label={`Image ${k + 1}`} onClick={() => setI(k)} className="grid h-5 w-3.5 place-items-center"><span className={cx('size-1.5 rounded-full', k === i ? 'bg-white' : 'bg-white/45')} /></button>)}</div>}</div>
  return <div className={cx('group relative bg-black', className)}><video ref={v} src={fileUrl(m.files[0])} poster={m.thumb ? fileUrl(m.thumb) : undefined} className="size-full object-cover" playsInline onPlay={() => setOn(true)} onPause={() => setOn(false)} onEnded={() => setOn(false)} />
    <button type="button" aria-label={on ? 'Pause' : 'Lire'} onClick={() => on ? v.current!.pause() : v.current!.play()} className={cx('absolute inset-0 m-auto grid size-12 place-items-center rounded-full bg-black/55 text-white transition-opacity', on && 'opacity-0 focus-visible:opacity-100 group-hover:opacity-100')}>
      {on ? <Pause size={18} /> : <Play size={18} className="ml-0.5" />}</button></div>
}

/** Zone d'ajout : un clic ou un glisser-déposer. Les fichiers sont copiés dans le dossier de Studio. */
export function Upload({ onDone, defaults, children, className }: { onDone: (m: Media) => void; defaults?: { project_id?: number | null; format?: string; language?: string }; children?: ReactNode; className?: string }) {
  const input = useRef<HTMLInputElement>(null), [files, setFiles] = useState<File[] | null>(null), [over, setOver] = useState(false)
  const take = (l: FileList | null) => { const f = [...(l ?? [])]; if (f.length) setFiles(f.sort((a, b) => a.name.localeCompare(b.name, 'fr', { numeric: true }))) }
  return <><div onDragOver={e => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)} onDrop={e => { e.preventDefault(); setOver(false); take(e.dataTransfer.files) }}
    className={cx('rounded-[10px] border border-dashed transition-colors', over ? 'border-acc bg-accbg' : 'border-strong', className)}>
    <input ref={input} type="file" multiple hidden accept=".mp4,.mov,.webm,.m4v,.jpg,.jpeg,.png,.webp" onChange={e => { take(e.target.files); e.target.value = '' }} />
    <div className="flex flex-wrap items-center justify-center gap-x-4 gap-y-3 px-5 py-5"><p className="text-mut">Déposez une vidéo, ou plusieurs images pour un diaporama.</p>
      <Button icon={<FolderUp size={15} />} onClick={() => input.current!.click()}>Choisir des fichiers</Button>{children}</div></div>
    {files && <Details files={files} defaults={defaults} onClose={() => setFiles(null)} onDone={m => { setFiles(null); onDone(m) }} />}</>
}

function Details({ files, defaults, onClose, onDone }: { files: File[]; defaults?: { project_id?: number | null; format?: string; language?: string }; onClose: () => void; onDone: (m: Media) => void }) {
  const boot = useBoot(), run = useRun(), video = /\.(mp4|mov|webm|m4v)$/i.test(files[0].name)
  const [title, setTitle] = useState(files[0].name.replace(/\.[^.]+$/, '')), [project, setProject] = useState(String(defaults?.project_id ?? boot.projects[0]?.id ?? ''))
  const [format, setFormat] = useState(video ? (defaults?.format && defaults.format !== 'slideshow' ? defaults.format : 'ai_video') : 'slideshow'), [language, setLanguage] = useState(defaults?.language ?? 'fr'), [step, setStep] = useState(0)
  const save = async () => {
    const ok = await run(async () => {
      const names: string[] = []
      for (const [i, f] of files.entries()) { setStep(i + 1); names.push((await api<{ file: string }>(`/media/upload?name=${encodeURIComponent(f.name)}`, 'POST', f)).file) }
      onDone(await api<Media>('/media', 'POST', { title, project_id: project ? Number(project) : null, kind: video ? 'video' : 'slideshow', format, language, files: names }))
    }, 'Ajouté à la bibliothèque')
    if (ok) refresh(); else setStep(0)
  }
  return <Modal title={video ? 'Ajouter une vidéo' : `Ajouter un diaporama de ${files.length} image${files.length > 1 ? 's' : ''}`} onClose={step ? () => {} : onClose}><div className="space-y-4">
    <Field label="Nom"><input className="field" value={title} maxLength={200} onChange={e => setTitle(e.target.value)} /></Field>
    <Field label="Projet"><Select value={project} onValue={setProject} options={[['', 'Aucun projet'], ...boot.projects.map(p => [String(p.id), p.name] as [string, string])]} /></Field>
    <div className="grid grid-cols-2 gap-3"><Field label="Format"><Select value={format} onValue={setFormat} options={Object.entries(FORMAT).filter(([k]) => video === (k !== 'slideshow'))} /></Field>
      <Field label="Langue"><Select value={language} onValue={setLanguage} options={Object.entries(LANG)} /></Field></div>
    <div className="flex justify-end gap-2 pt-1"><Button disabled={!!step} onClick={onClose}>Annuler</Button><Button kind="main" disabled={!!step} onClick={save}>{step ? (files.length > 1 ? `Copie ${step} sur ${files.length}…` : 'Copie en cours…') : 'Ajouter'}</Button></div></div></Modal>
}
