/**
 * Per-dashboard context: the loaded model, the selected zone (for the inspector) and each card's
 * latest data status (reported by VisualizationCard, shown by the inspector).
 */
import { createContext, useContext } from 'react'
import type { DashboardModel } from './model'

export interface CardStatus {
  state: string
  httpStatus: number | null
  rowCount: number | null
  synthetic: boolean | null
  errorCode: string | null
  renderer: string | null
}

export interface DashboardContextValue {
  model: DashboardModel
  selectedId: string | null
  select: (componentId: string | null) => void
  cardStatus: Record<string, CardStatus>
  reportCard: (cardId: string, status: CardStatus) => void
  showOutlines: boolean
}

export const DashboardContext = createContext<DashboardContextValue | null>(null)

export function useDashboardContext(): DashboardContextValue {
  const v = useContext(DashboardContext)
  if (!v) throw new Error('useDashboardContext must be used inside <DashboardContext.Provider>')
  return v
}
