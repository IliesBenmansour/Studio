import { QueryClientProvider } from '@tanstack/react-query'
import { CalendarDays, ChartNoAxesColumn, Film, HeartPulse, House, Moon, Plus, Settings as Cog, Sun, X } from 'lucide-react'
import { StrictMode, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, NavLink, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import './index.css'
import { FORMAT, LANG, mode, NET, qc, setMode, setTz, store, useGet, type Boot } from './api'
import { FCtx, useFilters, type Filters } from './filters'
import { Button, cx, Loading, Select, UIProvider } from './ui'
import Home from './pages/Home'
import Calendar from './pages/Calendar'
import Stats from './pages/Stats'
import Library from './pages/Library'
import Composer from './pages/Composer'
import Health from './pages/Health'
import Settings from './pages/Settings'

document.documentElement.dataset.theme = store.get('theme') === 'light' ? 'light' : 'dark'

function FilterBar({ boot }: { boot: Boot }) {
  const { f, set } = useFilters()
  const pick = (k: keyof Filters, all: string, opts: [string, string][]) =>
    <Select label={all} value={f[k] || ''} onValue={v => set({ ...f, [k]: v })} options={[['', all], ...opts]}
      className={cx('h-8! w-auto! max-w-44 text-[13px]', f[k] ? 'border-acc! bg-accbg!' : 'text-mut!')} />
  return <div className="flex flex-wrap items-center gap-2">
    {pick('project', 'Tous les projets', boot.projects.map(p => [String(p.id), p.name]))}
    {pick('format', 'Tous les formats', Object.entries(FORMAT))}{pick('network', 'Tous les réseaux', Object.entries(NET))}{pick('language', 'Toutes les langues', Object.entries(LANG))}
    {Object.values(f).some(Boolean) && <Button kind="ghost" icon={<X size={14} />} onClick={() => set({})}>Effacer</Button>}</div>
}

function Shell() {
  const q = useGet<Boot>('/bootstrap'), nav = useNavigate(), loc = useLocation()
  const [theme, setTheme] = useState(document.documentElement.dataset.theme)
  const [f, setF] = useState<Filters>(() => { try { return JSON.parse(store.get('filters') || '{}') } catch { return {} } })
  if (!q.data) return <Loading error={q.error} retry={q.refetch} />
  const b = q.data; setTz(b.timezone)
  const set = (x: Filters) => { setF(x); store.set('filters', JSON.stringify(x)) }
  const flip = () => { const t = theme === 'dark' ? 'light' : 'dark'; document.documentElement.dataset.theme = t; store.set('theme', t); setTheme(t) }
  const links = [['/', 'Accueil', House, b.tasks, ''], ['/calendrier', 'Calendrier', CalendarDays, 0, ''], ['/stats', 'Statistiques', ChartNoAxesColumn, 0, ''],
    ['/bibliotheque', 'Bibliothèque', Film, 0, ''], ['/sante', 'Santé', HeartPulse, b.problems, b.red ? 'bad' : ''], ['/reglages', 'Réglages', Cog, 0, '']] as const
  const filtered = ['/', '/calendrier', '/stats', '/bibliotheque'].includes(loc.pathname)
  return <FCtx.Provider value={{ f, set }}><div className="flex h-full">
    <aside className="flex w-14 shrink-0 flex-col border-r border-line px-2 py-4 lg:w-[212px] lg:px-3">
      <div className="mb-5 flex h-8 items-center gap-2.5 px-1.5 lg:px-2"><img src="/icon.svg" alt="" className="size-6" /><span className="hidden text-[15px] font-semibold tracking-tight lg:block">Studio</span></div>
      <Button kind="main" className="mb-4 w-full px-0!" aria-label="Nouvelle publication" icon={<Plus size={15} />} onClick={() => nav('/publication/new')}><span className="hidden lg:inline">Nouvelle publication</span></Button>
      <nav className="space-y-0.5">{links.map(([to, label, Icon, count, tone]) => <NavLink key={to} to={to} end={to === '/'} title={label}
        className={({ isActive }) => cx('relative flex h-8 items-center gap-2.5 rounded-[7px] px-2.5 text-[13.5px] transition-colors', isActive ? 'bg-hover font-medium text-ink' : 'text-mut hover:bg-hover hover:text-ink')}>
        <Icon size={16} strokeWidth={1.8} className="shrink-0" /><span className="hidden flex-1 lg:block">{label}</span>
        {count > 0 && <span className={cx('num absolute right-0.5 top-0 text-[11px] font-medium lg:static lg:text-[12px]', tone ? 'text-bad' : 'text-warn')}>{count}</span>}</NavLink>)}</nav>
      <Button kind="ghost" className="mt-auto w-full justify-start! px-2.5!" aria-label="Changer de thème" icon={theme === 'dark' ? <Sun size={16} /> : <Moon size={16} />} onClick={flip}><span className="hidden lg:inline">{theme === 'dark' ? 'Thème clair' : 'Thème sombre'}</span></Button>
    </aside>
    <div className="flex min-w-0 flex-1 flex-col">
      {mode === 'demo' && <div className="flex items-center justify-center gap-3 border-b border-line bg-accbg px-4 py-1.5 text-[13px]"><span>Mode démo : toutes les données sont fictives.</span>
        <button className="font-medium text-acc underline-offset-2 hover:underline" onClick={() => setMode('real')}>Revenir à mes données</button></div>}
      {filtered && <div className="border-b border-line px-8 py-2"><FilterBar boot={b} /></div>}
      <main className="min-h-0 flex-1 overflow-auto"><Routes>
        <Route path="/" element={<Home />} /><Route path="/calendrier" element={<Calendar />} /><Route path="/stats" element={<Stats />} />
        <Route path="/bibliotheque" element={<Library />} /><Route path="/publication/:id" element={<Composer />} />
        <Route path="/sante" element={<Health />} /><Route path="/reglages" element={<Settings />} /><Route path="*" element={<Home />} /></Routes></main>
    </div></div></FCtx.Provider>
}

createRoot(document.getElementById('root')!).render(<StrictMode><QueryClientProvider client={qc}><UIProvider><BrowserRouter><Shell /></BrowserRouter></UIProvider></QueryClientProvider></StrictMode>)
