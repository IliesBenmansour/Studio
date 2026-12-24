import { ArrowUpRight, Plus, X } from 'lucide-react'
import { useRef, useState, type ReactNode } from 'react'
import { api, DAYS, dayTime, FORMAT, LANG, mode, NET, plural, refresh, setMode, useBoot, type Account, type Network, type Slot } from '../api'
import { Button, Empty, Field, Modal, Page, Panel, Section, Select, useRun, useUI, Who } from '../ui'

type GuideKey = 'youtube' | 'instagram' | 'send'

export default function Settings() {
  const b = useBoot(), run = useRun(), { ask } = useUI(), [edit, setEdit] = useState<Account | 'new' | null>(null), [manual, setManual] = useState<Account | null>(null), [guide, setGuide] = useState<GuideKey | null>(null), [name, setName] = useState(''), [busy, setBusy] = useState(0)
  const read = async (a: Account) => {
    if (a.network === 'tiktok' && !await ask({ title: `Lire @${a.handle} sur TikTok ?`, yes: 'Lire maintenant', body: "Une seule demande, sans connexion, sur les chiffres publics. C'est le seul passage du jour pour ce compte. Si TikTok refuse, Studio attend 24 heures." })) return
    setBusy(a.id); await run(() => api(`/accounts/${a.id}/sync`, 'POST'), 'Chiffres enregistrés'); setBusy(0); refresh()
  }
  return <Page title="Réglages"><div className="space-y-10">
    <Section title="Comptes" right={<Button icon={<Plus size={14} />} disabled={!b.projects.length} onClick={() => setEdit('new')}>Ajouter un compte</Button>}><Panel>{b.accounts.length === 0 ? <Empty title="Aucun compte">Ajoutez vos comptes pour préparer vos publications et suivre vos chiffres.</Empty>
      : <ul className="divide-y divide-line">{b.accounts.map(a => <li key={a.id} className="flex flex-wrap items-center gap-x-4 gap-y-3 px-5 py-4"><div className="min-w-60 flex-1"><p className="font-medium"><Who a={a} /></p>
        <p className="mt-0.5 text-[13px] text-mut">{b.projects.find(p => p.id === a.project_id)?.name} · {LANG[a.language]} · {a.slots.length ? plural(a.slots.length, 'horaire') + ' par semaine' : 'sans horaires'}</p><Source a={a} tested={b.tiktok_tested} /></div>
        <div className="flex flex-wrap gap-2">{a.key_present === false ? <Button onClick={() => setGuide(a.network as 'youtube')}>Connecter les chiffres</Button> : <Button disabled={!!busy || mode === 'demo' || (a.network === 'tiktok' && !!b.tiktok_blocked_until)} onClick={() => read(a)}>{busy === a.id ? 'Lecture…' : a.network === 'tiktok' && !b.tiktok_tested ? 'Tester la lecture' : 'Lire maintenant'}</Button>}
          <Button onClick={() => setManual(a)}>Taper les chiffres</Button><Button onClick={() => setEdit(a)}>Modifier</Button></div></li>)}</ul>}</Panel></Section>

    <Section title="Projets"><Panel><ul className="divide-y divide-line">{b.projects.map(p => <li key={p.id} className="flex items-center justify-between gap-3 px-5 py-2"><input aria-label="Nom du projet" defaultValue={p.name} key={p.name} maxLength={60} className="field border-transparent! bg-transparent! px-0! hover:border-transparent! focus:border-transparent!" onBlur={async e => { const v = e.target.value.trim(); if (v && v !== p.name && await run(() => api(`/projects/${p.id}`, 'PUT', { name: v }), 'Projet renommé')) refresh(); else e.target.value = p.name }} />
      <Button kind="ghost" onClick={async () => { if (await ask({ title: 'Supprimer ce projet ?', body: `« ${p.name} » doit être vide pour être supprimé.`, yes: 'Supprimer', danger: true }) && await run(() => api(`/projects/${p.id}`, 'DELETE'))) refresh() }}>Supprimer</Button></li>)}</ul>
      <form className="flex gap-2 border-t border-line px-5 py-3" onSubmit={async e => { e.preventDefault(); if (name.trim() && await run(() => api('/projects', 'POST', { name }), 'Projet ajouté')) { setName(''); refresh() } }}><input className="field h-8" value={name} maxLength={60} onChange={e => setName(e.target.value)} placeholder="Nouveau projet" aria-label="Nouveau projet" /><Button type="submit" disabled={!name.trim()}>Ajouter</Button></form></Panel></Section>

    <Section title="Préférences"><Panel className="divide-y divide-line">
      <Row title="Fuseau horaire" text="Toutes les dates de Studio sont affichées dans ce fuseau."><Select label="Fuseau horaire" className="w-56!" value={b.timezone} onValue={async v => { if (await run(() => api('/settings', 'PUT', { timezone: v }), 'Fuseau enregistré')) refresh() }} options={Intl.supportedValuesOf('timeZone').concat(Intl.supportedValuesOf('timeZone').includes(b.timezone) ? [] : [b.timezone]).map(z => [z, z.replaceAll('_', ' ')])} /></Row>
      <Row title="Clés API" text="Elles restent dans le fichier .env de ce dossier. Studio ne les affiche jamais."><Button disabled={mode === 'demo'} onClick={() => run(() => api('/open-env', 'POST'), 'Le fichier .env s\'ouvre dans le Bloc-notes')}>Ouvrir le fichier</Button><Button kind="ghost" onClick={() => setGuide('youtube')}>Guide YouTube</Button><Button kind="ghost" onClick={() => setGuide('instagram')}>Guide Instagram</Button></Row>
      <Row title="Envoi automatique" text={b.posting_enabled ? 'Activé pour YouTube et les Reels Instagram. Chaque envoi demande encore votre confirmation.' : "Coupé. Vous programmez à la main, et Studio prépare tout."}>
        {b.posting_enabled && b.accounts.filter(a => a.network === 'youtube').map(a => <Button key={a.id} kind="ghost" onClick={() => run(() => api(`/accounts/${a.id}/youtube-connect`, 'POST'), 'Google s\'ouvre dans votre navigateur')}>{a.upload_ready ? 'Reconnecter' : 'Connecter'} @{a.handle}</Button>)}
        <Button kind="ghost" onClick={() => setGuide('send')}>Guide</Button>
        <Button disabled={mode === 'demo'} onClick={async () => { const on = !b.posting_enabled
          if (on && !await ask({ title: "Activer l'envoi automatique ?", yes: 'Activer', body: 'Studio pourra envoyer de vraies vidéos sur YouTube et Instagram. Rien ne part sans votre clic et une dernière confirmation.' })) return
          if (await run(() => api('/posting', 'POST', { enabled: on, confirm: true }), on ? 'Envoi automatique activé' : 'Envoi automatique coupé')) refresh() }}>{b.posting_enabled ? 'Couper' : 'Activer'}</Button></Row>
      <Row title="Mode démo" text="Des données fictives dans une base séparée. Vos vraies données ne bougent pas."><Button onClick={() => setMode(mode === 'demo' ? 'real' : 'demo')}>{mode === 'demo' ? 'Quitter la démo' : 'Ouvrir la démo'}</Button></Row></Panel></Section></div>
    {edit && <AccountForm a={edit === 'new' ? null : edit} onClose={() => setEdit(null)} />}{manual && <Manual a={manual} onClose={() => setManual(null)} />}{guide && <Guide k={guide} onClose={() => setGuide(null)} />}</Page>
}

const Row = ({ title, text, children }: { title: string; text: ReactNode; children: ReactNode }) => <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 px-5 py-4"><div className="min-w-60 flex-1"><p className="font-medium">{title}</p><p className="mt-0.5 max-w-[60ch] text-[13px] text-mut">{text}</p></div><div className="flex flex-wrap items-center gap-2">{children}</div></div>

const Source = ({ a, tested }: { a: Account; tested: boolean }) => <p className="mt-1 flex items-start gap-2 text-[13px]"><span className={`mt-[6px] size-1.5 shrink-0 rounded-full ${a.error ? 'bg-warn' : a.last_ok ? 'bg-ok' : 'border border-mut'}`} />
  <span>{a.error ? a.error : a.last_ok ? (a.videos ? `Chiffres lus ${dayTime(a.last_ok)}` : `Compte lu ${dayTime(a.last_ok)}, aucune vidéo publiée`) : a.network === 'tiktok' && !tested ? 'Lecture automatique pas encore testée' : 'Aucun chiffre lu pour le moment'}</span></p>

function AccountForm({ a, onClose }: { a: Account | null; onClose: () => void }) {
  const b = useBoot(), run = useRun(), { ask } = useUI(), [network, setNetwork] = useState<Network>(a?.network ?? 'tiktok'), [handle, setHandle] = useState(a?.handle ?? ''), [project, setProject] = useState(String(a?.project_id ?? b.projects[0].id)), [language, setLanguage] = useState(a?.language ?? 'fr')
  const [formats, setFormats] = useState<string[]>(a?.formats ?? []), [slots, setSlots] = useState<Slot[]>(a?.slots ?? []), [mine, setMine] = useState(!!a), [dow, setDow] = useState('1'), [at, setAt] = useState('18:00')
  const save = async () => { if (await run(() => api(a ? `/accounts/${a.id}` : '/accounts', a ? 'PUT' : 'POST', { project_id: Number(project), network, handle: handle.trim(), language, formats, slots, mine }), 'Compte enregistré')) { refresh(); onClose() } }
  return <Modal title={a ? 'Modifier le compte' : 'Ajouter un compte'} onClose={onClose}><div className="space-y-4">
    <div className="grid grid-cols-2 gap-3"><Field label="Réseau"><Select disabled={!!a} value={network} onValue={v => setNetwork(v as Network)} options={Object.entries(NET)} /></Field><Field label="Identifiant"><input className="field h-9" value={handle} onChange={e => setHandle(e.target.value)} placeholder="@moncompte" /></Field>
      <Field label="Projet"><Select value={project} onValue={setProject} options={b.projects.map(p => [String(p.id), p.name])} /></Field><Field label="Langue"><Select value={language} onValue={setLanguage} options={Object.entries(LANG)} /></Field></div>
    <fieldset><legend className="mb-2 text-[13px] font-medium">Ce compte publie</legend><div className="grid grid-cols-2 gap-2">{Object.entries(FORMAT).map(([k, l]) => <label key={k} className="flex items-center gap-2"><input type="checkbox" className="mt-0!" checked={formats.includes(k)} onChange={e => setFormats(e.target.checked ? [...formats, k] : formats.filter(x => x !== k))} />{l}</label>)}</div></fieldset>
    <fieldset><legend className="mb-2 text-[13px] font-medium">Horaires habituels</legend>{slots.length > 0 && <ul className="mb-2 flex flex-wrap gap-1.5">{[...slots].sort((x, y) => x.dow - y.dow || x.time.localeCompare(y.time)).map(s => <li key={s.dow + s.time} className="num flex items-center gap-1 rounded-md bg-hover py-1 pl-2.5 pr-1 text-[13px]">{DAYS[s.dow]} {s.time}<button type="button" aria-label={`Retirer ${DAYS[s.dow]} ${s.time}`} className="grid size-5 place-items-center rounded text-mut hover:text-ink" onClick={() => setSlots(slots.filter(x => x !== s))}><X size={13} /></button></li>)}</ul>}
      <div className="flex gap-2"><Select label="Jour" value={dow} onValue={setDow} options={DAYS.map((x, i) => [String(i), x])} /><input type="time" aria-label="Heure" className="field h-9 w-32!" value={at} onChange={e => setAt(e.target.value)} /><Button className="h-9!" onClick={() => { if (at && !slots.some(s => s.dow === Number(dow) && s.time === at)) setSlots([...slots, { dow: Number(dow), time: at }]) }}>Ajouter</Button></div></fieldset>
    {!a && <label className="flex items-start gap-2.5"><input type="checkbox" checked={mine} onChange={e => setMine(e.target.checked)} /><span>Ce compte est à moi<span className="block text-[12.5px] text-mut">Studio ne lit que vos propres comptes.</span></span></label>}
    <div className="flex justify-between gap-2 pt-1">{a ? <Button kind="danger" onClick={async () => { if (await ask({ title: 'Supprimer ce compte de Studio ?', body: `Tous les relevés de @${a.handle} seront effacés de Studio, définitivement. Le compte ${NET[a.network]} n'est pas touché.`, yes: 'Supprimer', danger: true }) && await run(() => api(`/accounts/${a.id}`, 'DELETE'), 'Compte supprimé')) { refresh(); onClose() } }}>Supprimer</Button> : <span />}
      <span className="flex gap-2"><Button onClick={onClose}>Annuler</Button><Button kind="main" disabled={!mine || handle.trim().length < 2} onClick={save}>Enregistrer</Button></span></div></div></Modal>
}

function Manual({ a, onClose }: { a: Account; onClose: () => void }) {
  const run = useRun(), file = useRef<HTMLInputElement>(null), [v, setV] = useState({ followers: '', url: '', title: '', views: '', likes: '', comments: '' }), num = (s: string) => s === '' ? null : Number(s)
  const input = (k: keyof typeof v, label: string, type = 'number') => <Field label={label}><input className="field" type={type} min={0} step={1} value={v[k]} onChange={e => setV({ ...v, [k]: e.target.value })} /></Field>
  const save = async () => { if (await run(() => api(`/accounts/${a.id}/manual`, 'POST', { followers: num(v.followers), url: v.url || null, title: v.title, views: num(v.views), likes: num(v.likes), comments: num(v.comments) }), 'Chiffres enregistrés')) { refresh(); onClose() } }
  return <Modal title={`Chiffres de @${a.handle}`} onClose={onClose}><div className="space-y-4"><p className="text-mut">Tapez les nombres exacts affichés par {NET[a.network]}. Une case vide reste inconnue, elle ne compte pas pour zéro.</p>{input('followers', 'Abonnés')}
    <div className="border-t border-line pt-4">{input('url', "Lien d'une publication", 'url')}</div>{input('title', 'Titre', 'text')}<div className="grid grid-cols-3 gap-3">{input('views', 'Vues')}{input('likes', "J'aime")}{input('comments', 'Commentaires')}</div>
    <div className="flex justify-between gap-2 pt-1">{a.network === 'tiktok' ? <><input ref={file} type="file" hidden accept=".csv,.xlsx" onChange={async e => { const f = e.target.files?.[0]; e.target.value = ''; if (f && await run(() => api(`/accounts/${a.id}/import?name=${encodeURIComponent(f.name)}`, 'POST', f), 'Export importé')) { refresh(); onClose() } }} /><Button onClick={() => file.current!.click()}>Importer un export TikTok Studio</Button></> : <span />}<Button kind="main" onClick={save}>Enregistrer</Button></div></div></Modal>
}

function Guide({ k, onClose }: { k: GuideKey; onClose: () => void }) {
  const run = useRun(), b = useBoot(), ig = b.accounts.find(a => a.network === 'instagram')
  const L = ({ u, children }: { u: string; children: ReactNode }) => <button type="button" className="inline-flex items-center gap-0.5 text-acc hover:underline" onClick={() => run(() => api('/open-link', 'POST', { url: u }))}>{children}<ArrowUpRight size={13} /></button>
  const steps: ReactNode[] = k === 'send' ? [
    <><b>YouTube.</b> Dans <L u="https://console.cloud.google.com/auth/clients">Google Cloud, Clients</L>, projet « Studio », créez un client de type <b>Application de bureau</b>. Ajoutez votre adresse comme utilisateur de test si Google le demande.</>,
    <>Copiez l'identifiant et le code secret dans le fichier .env, après <code>YOUTUBE_CLIENT_ID=</code> et <code>YOUTUBE_CLIENT_SECRET=</code>.</>,
    <>Activez l'envoi automatique, puis cliquez sur <b>Connecter</b>. Tant que l'application Google est en mode « Test », il faut se reconnecter tous les 7 jours.</>,
    <><b>Instagram.</b> Seuls les Reels vidéo sont possibles, et ils sont publiés tout de suite. Il faut un compte professionnel relié à une page Facebook et un jeton « Facebook Login » avec le droit de publier.</>,
    <>Ajoutez-le dans le fichier .env, sur une ligne <code className="break-all">{(ig?.key_name ?? 'INSTAGRAM_TOKEN_VOTRE_COMPTE').replace('_TOKEN_', '_UPLOAD_TOKEN_')}=</code>.</>] : k === 'youtube' ? [
    <>Ouvrez <L u="https://console.cloud.google.com/projectcreate">Google Cloud, nouveau projet</L>, connectez-vous, donnez le nom « Studio » et cliquez sur <b>Créer</b>. Aucune carte bancaire n'est nécessaire.</>,
    <>Ouvrez <L u="https://console.cloud.google.com/apis/library/youtube.googleapis.com">YouTube Data API v3</L>, vérifiez que le projet « Studio » est choisi en haut, puis cliquez sur <b>Activer</b>.</>,
    <>Ouvrez <L u="https://console.cloud.google.com/apis/credentials">Identifiants</L>, cliquez sur <b>Créer des identifiants</b>, puis <b>Clé API</b>.</>,
    <>Si Google propose de limiter la clé, choisissez seulement <b>YouTube Data API v3</b>. Copiez la clé.</>,
    <>Ici, cliquez sur <b>Ouvrir le fichier .env</b>. Collez la clé juste après <code>YOUTUBE_API_KEY=</code>, puis enregistrez avec Ctrl+S.</>,
    <>Revenez dans Studio et cliquez sur <b>Lire maintenant</b> à côté de votre compte YouTube.</>] : [
    <>Dans l'application Instagram, passez votre compte en <b>compte professionnel</b> (gratuit) : Réglages, puis Type de compte et outils.</>,
    <>Ouvrez <L u="https://developers.facebook.com/apps/">Meta for Developers</L>, créez un compte développeur gratuit, puis une application avec l'accès <b>Instagram</b>.</>,
    <>Dans le menu de l'application, ouvrez <b>Instagram</b>, puis <b>API setup with Instagram business login</b>.</>,
    <>Ajoutez votre compte, puis cliquez sur <b>Generate token</b> à côté de son nom. Connectez-vous à Instagram sur la page de Meta et copiez le jeton.</>,
    <>Ici, cliquez sur <b>Ouvrir le fichier .env</b>. Ajoutez une ligne <code className="break-all">{ig?.key_name ?? 'INSTAGRAM_TOKEN_VOTRE_COMPTE'}=</code> suivie du jeton, puis enregistrez avec Ctrl+S.</>,
    <>Le jeton dure 60 jours. Studio le prolonge tout seul s'il est ouvert de temps en temps.</>]
  return <Modal title={k === 'send' ? "Préparer l'envoi automatique" : k === 'youtube' ? 'Obtenir la clé YouTube gratuite' : 'Connecter les chiffres Instagram'} wide onClose={onClose}>
    <ol className="space-y-3.5">{steps.map((s, i) => <li key={i} className="flex gap-3"><span className="num w-4 shrink-0 text-right text-mut">{i + 1}</span><span className="[&_code]:rounded [&_code]:bg-hover [&_code]:px-1.5 [&_code]:py-0.5 [&_code]:text-[12.5px]">{s}</span></li>)}</ol>
    <p className="mt-5 text-[13px] text-mut">Les menus de {k === 'youtube' ? 'Google' : k === 'send' ? 'Google et de Meta' : 'Meta'} peuvent changer un peu de nom. Ne collez jamais votre clé dans une conversation.</p>
    <div className="mt-5 flex justify-end gap-2"><Button onClick={onClose}>Fermer</Button><Button kind="main" disabled={mode === 'demo'} onClick={() => run(() => api('/open-env', 'POST'), "Le fichier .env s'ouvre dans le Bloc-notes")}>Ouvrir le fichier .env</Button></div></Modal>
}
