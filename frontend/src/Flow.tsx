import { ArrowUpRight, Check, Copy } from 'lucide-react'
import { useState } from 'react'
import { api, dayTime, NET, refresh, type Item, type Task } from './api'
import { Button, itemTitle, Modal, useRun, useUI } from './ui'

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
    <ul className="space-y-2">{reminders.map(r => <li key={r} className="flex gap-2.5"><Check size={15} className="mt-[3px] shrink-0 text-mut" />{r}</li>)}</ul>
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
