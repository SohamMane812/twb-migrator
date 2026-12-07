/** Load one dashboard: layout (detail), cards/controls and ChartSpecs, in parallel. */
import { useEffect, useState } from 'react'
import { api, ApiError, isApiError } from '../api/client'
import { buildDashboardModel, type DashboardModel } from './model'

export type DashboardLoad = { status: 'loading' } | { status: 'error'; error: ApiError } | { status: 'ready'; model: DashboardModel }

export function useDashboard(dashboardId: string | null): DashboardLoad {
  const [s, setS] = useState<DashboardLoad>({ status: 'loading' })
  useEffect(() => {
    if (!dashboardId) return
    let live = true
    setS({ status: 'loading' })
    Promise.all([api.getDashboard(dashboardId), api.getCards(dashboardId), api.getChartSpecs(dashboardId)])
      .then(([detail, cards, specs]) => {
        if (live) setS({ status: 'ready', model: buildDashboardModel(detail, cards, specs) })
      })
      .catch((e: unknown) => {
        if (!live) return
        setS({
          status: 'error',
          error: isApiError(e) ? e : new ApiError({ status: 0, code: 'client_error', message: String(e), path: dashboardId }),
        })
      })
    return () => {
      live = false
    }
  }, [dashboardId])
  return s
}
