import { createContext, useContext } from 'react'

export type Filters = { project?: string; format?: string; network?: string; language?: string }
export const FCtx = createContext<{ f: Filters; set: (f: Filters) => void }>(null!)
export const useFilters = () => useContext(FCtx)
export const useQs = () => {
  const { f } = useFilters()
  return new URLSearchParams(Object.entries(f).filter(([, v]) => v) as [string, string][]).toString()
}
