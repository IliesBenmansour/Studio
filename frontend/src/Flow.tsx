import { ArrowUpRight, Copy } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api, dayTime, NET, refresh, type Item, type Network, type Task } from './api'
import { Button, itemTitle, Modal, Select, useRun, useUI } from './ui'

export function useCopy() {
  const { toast } = useUI()
  return async (text: string) => {
    if (!text) return toast("Cette publication n'a pas encore de légende.", true)
    try { await navigator.clipboard.writeText(text); toast('Légende copiée') } catch { toast('La copie a échoué. Sélectionnez le texte et faites Ctrl+C.', true) }
  }
}

/** Programmation à la main : Studio prépare, vous programmez sur le réseau, puis vous confirmez. */
export function ScheduleFlow({ t, onClose }: { t: Item | Task; onClose: () => void }) {
  const run = useRun(), copy = useCopy()
  const [opened, setOpened] = useState(false)
  const net = NET[t.network]
  const reminders = [
    `Retirez toute musique que ${net} ajoute tout seul.`,
    ...(t.ai_content ? [`Activez l'indication « contenu généré par IA » si ${net} la propose.`] : []),
    ...(t.network === 'youtube' ? [`Titre : ${t.title}`] : []),
    `Choisissez la date : ${t.scheduled_at ? dayTime(t.scheduled_at) : 'à définir'}.`,
  ]
  return <Modal title={`${t.needs_reschedule ? 'Changer la date sur' : 'Programmer sur'} ${net}`} onClose={onClose}>
    <p className="text-mut">« {itemTitle(t)} » pour @{t.handle}</p>
    <Button kind={opened ? 'plain' : 'main'} className="mt-4 w-full" icon={opened ? <Copy size={14} /> : <ArrowUpRight size={15} />} onClick={async () => {
      await copy(t.caption); if (await run(() => api(`/targets/${t.id}/open`, 'POST'))) setOpened(true) }}>
      {opened ? 'Copier et ouvrir à nouveau' : `Copier la légende et ouvrir ${net}`}</Button>
    <p className="mt-2 text-[12.5px] text-mut">{net} s'ouvre dans votre navigateur et le fichier s'affiche dans l'Explorateur.</p>
    <h3 className="mb-2 mt-5 text-[13px] font-medium">Avant de valider sur {net}</h3>
    <ol className="space-y-2">{reminders.map((r, i) => <li key={r} className="flex gap-2.5"><span className="num w-3 shrink-0 text-mut">{i + 1}</span>{r}</li>)}</ol>
    <div className="mt-6 flex justify-end gap-2"><Button onClick={onClose}>Plus tard</Button>
      <Button kind={opened ? 'main' : 'plain'} onClick={async () => { if (await run(() => api(`/targets/${t.id}/status`, 'POST', { status: 'scheduled' }), "Noté : c'est programmé")) { refresh(); onClose() } }}>C'est programmé</Button></div>
  </Modal>
}

export function OnlineFlow({ t, onClose }: { t: Pick<Item, 'id' | 'network'>; onClose: () => void }) {
  const run = useRun(), [url, setUrl] = useState('')
  return <Modal title="Cette publication est en ligne ?" onClose={onClose}>
    <p className="text-mut">Vérifiez sur {NET[t.network]}. Avec le lien, Studio relie les vues à cette publication.</p>
    <input className="field mt-4" autoFocus value={url} onChange={e => setUrl(e.target.value)} aria-label="Lien de la publication" placeholder="Lien de la publication (facultatif)" />
    <div className="mt-5 flex justify-end gap-2"><Button onClick={onClose}>Annuler</Button><Button kind="main" onClick={async () => {
      if (await run(() => api(`/targets/${t.id}/status`, 'POST', { status: 'published', url: url.trim() || null }), "Noté : c'est en ligne")) { refresh(); onClose() } }}>Oui, c'est en ligne</Button></div>
  </Modal>
}

type Ready = { nonce: string; network: Network; handle: string; title: string; caption: string; ai: boolean; at: string | null }
/** Dernière confirmation avant un envoi réel. Le serveur revérifie tout et n'accepte cette confirmation qu'une fois. */
export function SendFlow({ id, onClose }: { id: number; onClose: () => void }) {
  const run = useRun(), [r, setR] = useState<Ready | null>(null), [error, setError] = useState(''), [kids, setKids] = useState(''), [busy, setBusy] = useState(false)
  useEffect(() => { api<Ready>(`/targets/${id}/prepare-send`, 'POST').then(setR, e => setError(e.message)) }, [id])
  const now = r?.network === 'instagram'
  return <Modal title={error ? 'Envoi impossible' : now ? 'Publier maintenant ?' : 'Envoyer sur YouTube ?'} onClose={onClose}>
    {error ? <><p>{error}</p><div className="mt-5 flex justify-end"><Button onClick={onClose}>Fermer</Button></div></> : !r ? <div className="skeleton h-40" /> : <>
      <p>{now ? <>Cette vidéo sera <b>publique tout de suite</b> sur Instagram, @{r.handle}. Instagram ne permet pas de la programmer d'ici.</> : <>La vidéo part sur la chaîne @{r.handle}. Elle reste privée, puis devient <b>publique {dayTime(r.at!)}</b>.</>}</p>
      <dl className="mt-4 space-y-3 border-y border-line py-4">{!now && <div><dt className="text-[12.5px] text-mut">Titre</dt><dd>{r.title}</dd></div>}<div><dt className="text-[12.5px] text-mut">Légende</dt><dd className="max-h-32 overflow-auto whitespace-pre-wrap break-words">{r.caption || 'Aucune légende'}</dd></div>
        <div><dt className="text-[12.5px] text-mut">Signalé comme contenu IA</dt><dd>{r.ai ? 'Oui' : 'Non'}</dd></div></dl>
      {!now && <Select label="Conçue pour les enfants" className="mt-4" value={kids} onValue={setKids} options={[['', 'Conçue pour les enfants ? (à choisir)'], ['non', 'Non, pas conçue pour les enfants'], ['oui', 'Oui, conçue pour les enfants']]} />}
      <div className="mt-5 flex justify-end gap-2"><Button onClick={onClose}>Annuler</Button><Button kind="main" disabled={busy || (!now && !kids)} onClick={async () => { setBusy(true)
        await run(() => api(`/targets/${id}/send`, 'POST', { nonce: r.nonce, made_for_kids: kids === 'oui' }), "L'envoi a commencé"); refresh(); onClose() }}>{now ? 'Publier maintenant' : 'Envoyer'}</Button></div></>}</Modal>
}
