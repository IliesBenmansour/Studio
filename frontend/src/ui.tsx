import { X } from 'lucide-react'
import { createContext, useContext, useEffect, useRef, useState, type ReactNode, type ButtonHTMLAttributes, type SelectHTMLAttributes } from 'react'
import { fileUrl, n, NET, type Network, type Status } from './api'

export const cx = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(' ')

type BP = ButtonHTMLAttributes<HTMLButtonElement> & { kind?: 'main' | 'plain' | 'ghost' | 'danger'; icon?: ReactNode }
export function Button({ kind = 'plain', icon, className, children, ...p }: BP) {
  return <button type="button" {...p} className={cx('inline-flex h-8 shrink-0 items-center justify-center gap-1.5 whitespace-nowrap rounded-[7px] text-[13px] font-medium transition-colors duration-100 active:translate-y-px disabled:opacity-45',
    children ? 'px-3' : 'w-8',
    kind === 'main' && 'bg-ink text-bg hover:opacity-90', kind === 'plain' && 'border border-line bg-panel hover:border-strong hover:bg-hover',
    kind === 'ghost' && 'text-mut hover:bg-hover hover:text-ink', kind === 'danger' && 'border border-line text-bad hover:bg-hover', className)}>{icon}{children}</button>
}

export function Select({ value, onValue, options, label, className, ...p }: Omit<SelectHTMLAttributes<HTMLSelectElement>, 'onChange'> &
  { value: string; onValue: (v: string) => void; options: [string, string][]; label?: string }) {
  return <select {...p} aria-label={label} value={value} onChange={e => onValue(e.target.value)} className={cx('field h-9 py-0!', className)}>
    {options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
}

export const Field = ({ label, hint, children }: { label: string; hint?: ReactNode; children: ReactNode }) =>
  <label className="block"><span className="mb-1.5 block text-[13px] font-medium">{label}</span>{children}
    {hint && <span className="mt-1.5 block text-[12.5px] text-mut">{hint}</span>}</label>

export function Segments<T extends string>({ value, onValue, options, label }: { value: T; onValue: (v: T) => void; options: [T, string][]; label: string }) {
  return <div role="group" aria-label={label} className="inline-flex rounded-lg border border-line bg-panel p-0.5">
    {options.map(([v, l]) => <button key={v} type="button" aria-pressed={v === value} onClick={() => onValue(v)}
      className={cx('h-7 rounded-md px-3 text-[13px] transition-colors', v === value ? 'bg-hover font-medium text-ink' : 'text-mut hover:text-ink')}>{l}</button>)}</div>
}

export const Page = ({ title, sub, actions, children }: { title: string; sub?: ReactNode; actions?: ReactNode; children: ReactNode }) =>
  <div className="page mx-auto w-full max-w-[1180px] px-8 pb-16 pt-7">
    <header className="mb-6 flex flex-wrap items-center justify-between gap-x-4 gap-y-3"><div><h1>{title}</h1>{sub && <p className="mt-0.5 text-mut">{sub}</p>}</div>
      <div className="flex flex-wrap items-center gap-2">{actions}</div></header>{children}</div>

export const Section = ({ title, right, children, className }: { title: string; right?: ReactNode; children: ReactNode; className?: string }) =>
  <section className={className}><div className="mb-2 flex min-h-8 items-center justify-between gap-3"><h2>{title}</h2>{right}</div>{children}</section>

export const Panel = ({ children, className }: { children: ReactNode; className?: string }) =>
  <div className={cx('rounded-[10px] border border-line bg-panel', className)}>{children}</div>

export const Empty = ({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) =>
  <div className="px-6 py-8 text-center"><p className="font-medium">{title}</p>{children && <p className="mx-auto mt-1 max-w-md text-mut">{children}</p>}
    {action && <div className="mt-4 flex justify-center">{action}</div>}</div>

export const Loading = ({ error, retry }: { error?: Error | null; retry?: () => void }) => error
  ? <Page title="Studio"><Panel><Empty title="Impossible de charger cette page" action={retry && <Button onClick={() => retry()}>Réessayer</Button>}>{error.message}</Empty></Panel></Page>
  : <div className="mx-auto w-full max-w-[1180px] px-8 pt-8" aria-label="Chargement"><div className="skeleton h-7 w-48" /><div className="skeleton mt-8 h-24" /><div className="skeleton mt-5 h-64" /></div>

const ST: Record<Status, [string, string]> = { draft: ['Brouillon', 'border-[1.5px] border-mut'], ready: ['Prêt', 'bg-warn'], scheduled: ['Programmé', 'bg-ok'],
  sending: ['Envoi en cours', 'bg-warn'], uncertain: ['À vérifier', 'bg-bad'], published: ['En ligne', 'bg-ok'] }
export const Dot = ({ s }: { s: Status }) => <span title={ST[s][0]} className={cx('inline-block size-2 shrink-0 rounded-full', ST[s][1])} />
export const Badge = ({ s }: { s: Status }) => <span className="inline-flex items-center gap-1.5 whitespace-nowrap text-[12.5px] text-mut"><Dot s={s} />{ST[s][0]}</span>
export const Who = ({ a }: { a: { network: Network; handle: string } }) => <span className="truncate">{NET[a.network]} <span className="text-mut">@{a.handle}</span></span>

export const Thumb = ({ file, className }: { file: string | null; className?: string }) => file
  ? <img src={fileUrl(file)} alt="" className={cx('shrink-0 rounded-[5px] object-cover', className)} />
  : <span className={cx('block shrink-0 rounded-[5px] border border-dashed border-strong', className)} />

export const Value = ({ v, exact = true, sign }: { v: number | null; exact?: boolean; sign?: boolean }) => v === null
  ? <span className="text-mut" title="Pas assez de relevés">–</span>
  : <span className="num whitespace-nowrap">{!exact && <span className="mr-1 text-[12px] font-normal tracking-normal text-mut">au moins</span>}{sign && v > 0 ? '+' : ''}{n(v)}</span>

export function Modal({ title, onClose, children, wide }: { title: string; onClose: () => void; children: ReactNode; wide?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => { const d = ref.current!; d.showModal(); return () => d.close() }, [])
  return <dialog ref={ref} onCancel={e => { e.preventDefault(); onClose() }} onMouseDown={e => e.target === ref.current && onClose()} aria-label={title}
    className={cx('pop m-auto max-h-[88vh] w-[calc(100vw-32px)] overflow-auto rounded-xl border border-line bg-panel p-0 text-ink shadow-2xl backdrop:bg-black/50', wide ? 'max-w-2xl' : 'max-w-md')}>
    <div className="flex items-center justify-between gap-3 px-5 pt-4"><h2 className="text-[15px]!">{title}</h2>
      <Button kind="ghost" aria-label="Fermer" icon={<X size={16} />} onClick={onClose} /></div><div className="px-5 pb-5 pt-2">{children}</div></dialog>
}

type Ask = { title: string; body: ReactNode; yes: string; danger?: boolean }
const Ctx = createContext<{ toast: (m: string, bad?: boolean) => void; ask: (a: Ask) => Promise<boolean> }>(null!)
export const useUI = () => useContext(Ctx)
/** Lance une action et affiche l'erreur du serveur telle quelle. Renvoie true si elle a réussi. */
export function useRun() {
  const { toast } = useUI()
  return async (f: () => Promise<unknown>, ok?: string) => { try { await f(); if (ok) toast(ok); return true } catch (e) { toast((e as Error).message, true); return false } }
}
export function UIProvider({ children }: { children: ReactNode }) {
  const [t, setT] = useState<{ m: string; bad?: boolean; k: number } | null>(null)
  const [q, setQ] = useState<(Ask & { done: (b: boolean) => void }) | null>(null)
  useEffect(() => { if (!t) return; const h = setTimeout(() => setT(null), t.bad ? 8000 : 3500); return () => clearTimeout(h) }, [t])
  const close = (b: boolean) => { q?.done(b); setQ(null) }
  return <Ctx.Provider value={{ toast: (m, bad) => setT({ m, bad, k: Date.now() }), ask: a => new Promise(done => setQ({ ...a, done })) }}>{children}
    {q && <Modal title={q.title} onClose={() => close(false)}><div className="text-mut">{q.body}</div><div className="mt-5 flex justify-end gap-2">
      <Button onClick={() => close(false)}>Annuler</Button><Button kind={q.danger ? 'danger' : 'main'} onClick={() => close(true)}>{q.yes}</Button></div></Modal>}
    <div aria-live="polite" className="pointer-events-none fixed inset-x-0 bottom-6 z-50 flex justify-center px-4">{t && <div key={t.k} className="pop pointer-events-auto flex max-w-lg items-start gap-2.5 rounded-lg border border-line bg-panel px-4 py-2.5 shadow-xl">
      <span className={cx('mt-1.5 size-2 shrink-0 rounded-full', t.bad ? 'bg-bad' : 'bg-ok')} />{t.m}</div>}</div></Ctx.Provider>
}

export const itemTitle = (i: { title: string }) => i.title || 'Sans titre'
