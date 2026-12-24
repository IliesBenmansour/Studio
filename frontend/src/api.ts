import { keepPreviousData, QueryClient, useQuery } from '@tanstack/react-query'

export type Network = 'tiktok' | 'instagram' | 'youtube'
export type Status = 'draft' | 'ready' | 'scheduled' | 'sending' | 'uncertain' | 'published'
export type Slot = { dow: number; time: string }
export type Project = { id: number; name: string }
export type Account = { id: number; project_id: number; network: Network; handle: string; language: string; formats: string[]; slots: Slot[]
  last_try: string | null; last_ok: string | null; error: string | null; action: string | null; key_present: boolean | null; key_name: string | null; upload_ready: boolean; videos: number }
export type Boot = { mode: string; timezone: string; projects: Project[]; accounts: Account[]; posting_enabled: boolean; tiktok_tested: boolean
  tiktok_blocked_until: string | null; tasks: number; problems: number; red: number; has_ffmpeg: boolean }
export type Item = { id: number; post_id: number; account_id: number; status: Status; scheduled_at: string | null; needs_reschedule: number; url: string | null
  caption: string; title: string; format: string; language: string; media_id: number | null; ai_content: number; network: Network; handle: string
  project_id: number; thumb: string | null; kind: string | null; no_music: number | null }
export type Task = Item & { task: 'check' | 'date' | 'move' | 'schedule' }
export type Problem = { severity: 'red' | 'amber'; title: string; why: string; fix: string; link: string | null; kind?: string; target_id?: number; until?: string; since?: string }
export type Media = { id: number; project_id: number | null; kind: 'video' | 'slideshow'; format: string; language: string; title: string; files: string[]
  duration: number | null; width: number | null; height: number | null; thumb: string | null; no_music: boolean; state: 'ok' | 'missing' | 'unconfirmed' | 'changed'; uses?: number }
export type Target = { id: number; account_id: number; caption: string | null; status: Status; scheduled_at: string | null; needs_reschedule: number
  url: string | null; network: Network; handle: string; send_error: string | null }
export type Post = { id: number; project_id: number | null; media_id: number | null; title: string; caption: string; script: string; format: string; language: string
  ai_content: boolean; media: Media | null; targets: Target[] }
export type Totals = { posts: number; views: number | null; views_missing: number; likes: number | null; likes_missing: number; gain: number | null
  gain_missing: number; exact: boolean; followers: number | null; followers_missing: number }
export type Day = { day: string; gain: number | null; partial: boolean }
export type RemotePost = { id: number; title: string; url: string | null; published_at: string | null; format: string | null; network: Network; handle: string
  views: number | null; likes: number | null; comments: number | null; shares: number | null; gain: number | null; exact: boolean; taken_at: string | null }
export type StatAccount = Totals & { id: number; network: Network; handle: string; followers_at: string | null; followers_gain: number | null; followers_exact: boolean }
export type Stats = { totals: Totals; accounts: StatAccount[]; posts: RemotePost[]; daily: Day[]; unknown_format: number; since: string | null }

export const NET: Record<Network, string> = { tiktok: 'TikTok', instagram: 'Instagram', youtube: 'YouTube' }
export const FORMAT: Record<string, string> = { slideshow: 'Diaporama', ai_video: 'Vidéo IA', filmed: 'Vidéo filmée', gameplay: 'Gameplay' }
export const LANG: Record<string, string> = { fr: 'Français', en: 'Anglais', es: 'Espagnol', de: 'Allemand', it: 'Italien', pt: 'Portugais', ar: 'Arabe' }
export const DAYS = ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche']
export const CAPMAX: Record<Network, number> = { tiktok: 2200, instagram: 2200, youtube: 5000 }

export const store = {
  get: (k: string) => { try { return localStorage.getItem('studio.' + k) } catch { return null } },
  set: (k: string, v: string) => { try { localStorage.setItem('studio.' + k, v) } catch { /* stockage indisponible */ } },
}
export const drop = (k: string) => { try { localStorage.removeItem('studio.' + k) } catch { /* stockage indisponible */ } }
export const mode = store.get('mode') === 'demo' ? 'demo' : 'real'
export const setMode = (m: 'demo' | 'real') => { store.set('mode', m); store.set('filters', '{}'); location.href = '/' }
export const fileUrl = (f: string) => `/api/files/${f}?mode=${mode}`

export async function api<T = unknown>(path: string, method = 'GET', body?: unknown, opt: RequestInit = {}): Promise<T> {
  const raw = body instanceof Blob
  let r: Response
  try {
    r = await fetch('/api' + path, { method, ...opt, headers: { 'X-Studio-Mode': mode, ...(body !== undefined && !raw ? { 'Content-Type': 'application/json' } : {}) },
      body: body === undefined ? undefined : raw ? body : JSON.stringify(body) })
  } catch { throw new Error('Studio ne répond plus. Fermez la fenêtre et rouvrez-la avec le raccourci.') }
  const j = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(typeof j.detail === 'string' ? j.detail : 'Une valeur saisie est invalide.')
  return j as T
}

export const qc = new QueryClient({ defaultOptions: { queries: { refetchInterval: 60_000, retry: 1, placeholderData: keepPreviousData } } })
export const refresh = () => qc.invalidateQueries()
export const useGet = <T,>(path: string) => useQuery({ queryKey: [path], queryFn: () => api<T>(path) })
export const useBoot = () => useGet<Boot>('/bootstrap').data!

let tz = 'Europe/Paris'
export const setTz = (z: string) => { tz = z }
const fmt = (o: Intl.DateTimeFormatOptions) => (s: string) => new Intl.DateTimeFormat('fr-FR', { timeZone: tz, ...o }).format(new Date(s))
export const time = (s: string) => fmt({ hour: '2-digit', minute: '2-digit' })(s)
export const dayTime = (s: string) => `${fmt({ weekday: 'short', day: 'numeric', month: 'short' })(s)} à ${time(s)}`
export const date = (s: string) => fmt({ day: 'numeric', month: 'short', year: 'numeric' })(s)
/** « AAAA-MM-JJTHH:MM » dans le fuseau de Studio, pas celui du navigateur. */
export const local = (s: string | Date) => new Intl.DateTimeFormat('sv-SE', { timeZone: tz, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
  .format(new Date(s)).replace(' ', 'T')
/** Les jours du calendrier sont de simples dates : on les manipule en UTC pour éviter tout décalage. */
export const addDays = (d: string, n: number) => new Date(Date.parse(d + 'T00:00Z') + n * 864e5).toISOString().slice(0, 10)
export const dow = (d: string) => (new Date(d + 'T00:00Z').getUTCDay() + 6) % 7
export const dayLabel = (d: string, o: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat('fr-FR', { timeZone: 'UTC', ...o }).format(new Date(d + 'T00:00Z'))
export const n = (v: number) => new Intl.NumberFormat('fr-FR').format(v)
export const plural = (k: number, one: string, many = one + 's') => `${n(k)} ${k > 1 ? many : one}`
