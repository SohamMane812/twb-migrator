/**
 * A dashboard visualization card: title (from the ChartSpec) + body chosen by data state and
 * ChartSpec.kind. Chain: card (component_id) -> worksheet_id -> ChartSpec -> query_id -> API -> renderer.
 */
import type { CSSProperties } from 'react'
import { useEffect, useMemo } from 'react'
import type { ChartSpec } from '../api/schemas'
import { useDashboardContext } from '../dashboard/DashboardContext'
import { defaultParameterValues, specForComponent } from '../dashboard/model'
import type { ZoneRenderProps } from '../registry/types'
import {
  EmptyView,
  ErrorView,
  LoadingView,
  MissingDataView,
  SchemaMismatchView,
  UnresolvedView,
  UnsupportedView,
} from '../states/StatusViews'
import { buildChartModel, ChartBindingError } from './chartModel'
import { rendererFor } from './renderers'
import { resolveSegments } from './text'
import { useCardData } from './useCardData'

export const TITLE_FALLBACK_PT = 10

function titleStyle(spec: ChartSpec): CSSProperties {
  const st = spec.title?.style
  return {
    fontWeight: st?.bold ? 700 : 400,
    fontStyle: st?.italic ? 'italic' : undefined,
    textAlign: st?.align ?? 'left',
    fontSize: `${st?.font_size_pt ?? TITLE_FALLBACK_PT}pt`,
    color: st?.color ?? undefined,
  }
}

function InferenceChip({ spec }: { spec: ChartSpec }) {
  const inf = spec.inference
  const label = inf.resolution === 'explicit' ? `${spec.kind} · stated by Tableau` : inf.resolution === 'inferred' ? `inferred ${spec.kind} · ${inf.confidence}` : 'unresolved'
  return (
    <span className={`chip chip-${inf.resolution}`} title={[...inf.evidence, ...inf.caveats].join('\n')} data-testid="inference-chip">
      {label}
    </span>
  )
}

export function VisualizationCard({ component }: ZoneRenderProps) {
  const { model, reportCard } = useDashboardContext()
  const { card, spec } = specForComponent(model, component)
  const params = useMemo(() => defaultParameterValues(model), [model])
  const runnable = Boolean(card?.query_id && spec && spec.kind !== 'unresolved')
  const data = useCardData(card?.query_id, card?.card_id, runnable)

  useEffect(() => {
    if (!card) return
    const status = 'result' in data ? 200 : 'error' in data ? data.error.status : null
    reportCard(card.card_id, {
      state: spec?.kind === 'unresolved' ? 'unresolved' : data.state,
      httpStatus: status,
      rowCount: 'result' in data ? data.result.row_count : null,
      synthetic: 'result' in data ? data.result.data_provenance.synthetic : null,
      errorCode: 'error' in data ? data.error.code : null,
      renderer: spec ? rendererFor(spec.kind)?.name ?? null : null,
    })
  }, [card, spec, data, reportCard])

  if (!card || !spec) {
    return <UnsupportedView reasons={[card ? 'No ChartSpec for this worksheet.' : 'No query mapping for this visualization.']} />
  }
  const showTitle = component.content?.show_title !== false && spec.title
  const title = showTitle ? resolveSegments(spec.title?.segments, params) : ''

  let body
  if (spec.kind === 'unresolved') body = <UnresolvedView spec={spec} />
  else if (data.state === 'loading' || data.state === 'idle') body = <LoadingView />
  else if (data.state === 'empty') body = <EmptyView />
  else if (data.state === 'missing_data') body = <MissingDataView error={data.error} />
  else if (data.state === 'schema_mismatch') body = <SchemaMismatchView error={data.error} />
  else if (data.state === 'unsupported') {
    const reasons = Array.isArray(data.error.details.reasons) ? (data.error.details.reasons as string[]) : [data.error.message]
    body = <UnsupportedView reasons={reasons} />
  } else if (data.state === 'error') body = <ErrorView error={data.error} />
  else body = <CardBody spec={spec} result={data.result} params={params} label={title || spec.worksheet_name} />

  return (
    <div className="viz-card" data-kind={spec.kind} data-state={spec.kind === 'unresolved' ? 'unresolved' : data.state}>
      {showTitle && (
        <div className="viz-title" style={titleStyle(spec)} title={spec.title?.dynamic ? 'Title depends on a parameter (shown at its default value)' : undefined}>
          {title}
        </div>
      )}
      <div className="viz-body">{body}</div>
      <div className="viz-badges">
        <InferenceChip spec={spec} />
        {'result' in data && data.result.data_provenance.synthetic && <span className="chip chip-synthetic">synthetic data</span>}
      </div>
    </div>
  )
}

function CardBody({ spec, result, params, label }: { spec: ChartSpec; result: Parameters<typeof buildChartModel>[1]; params: Record<string, unknown>; label: string }) {
  const built = useMemo(() => {
    try {
      return { model: buildChartModel(spec, result, params) }
    } catch (e) {
      return { error: e instanceof ChartBindingError ? e : new Error(String(e)) }
    }
  }, [spec, result, params])
  if ('error' in built && built.error) return <ErrorView error={built.error} />
  const renderer = rendererFor(spec.kind)
  if (!renderer || !('model' in built) || !built.model) return <UnsupportedView reasons={[`No renderer for chart kind '${spec.kind}'.`]} />
  return <>{renderer.render({ model: built.model, label })}</>
}
