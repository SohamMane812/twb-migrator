/**
 * Filter and parameter controls - PREVIEW ONLY in Phase 5.
 *
 * They show the control's label, Tableau display mode and the default values the backend binds,
 * but every input is disabled and clearly badged: changing values (and cross-filtering) arrives in
 * Phase 6. Domain values for categorical filters come from the data and are not invented here.
 */
import type { RuntimeParameter } from '../api/schemas'
import { useDashboardContext } from '../dashboard/DashboardContext'
import type { ZoneRenderProps } from '../registry/types'

function PreviewBadge() {
  return (
    <span className="chip chip-preview" title="Preview only: controls become interactive in Phase 6">
      preview
    </span>
  )
}

function fmt(v: unknown): string {
  if (v === null || v === undefined || v === '') return '(open)'
  return String(v)
}

export function ParameterControlZone({ component }: ZoneRenderProps) {
  const { model } = useDashboardContext()
  const ctl = model.controlByComponent[component.component_id]
  const p: RuntimeParameter | undefined = ctl?.runtime_parameters[0]
  const label = ctl?.label ?? component.label ?? 'Parameter'
  const mode = component.content?.control_mode ?? 'list'
  return (
    <fieldset className="control" disabled aria-disabled="true" data-mode={mode} title={`Tableau mode: ${mode}`}>
      <legend className="control-label">
        <span className="control-label-text">{label}</span> <PreviewBadge />
      </legend>
      {!p && <div className="control-note">No runtime parameter is mapped to this control.</div>}
      {p && p.allowed_values && p.allowed_values.length > 0 && (
        <ul className="control-options">
          {p.allowed_values.map((v) => (
            <li key={String(v)}>
              <label>
                <input type="radio" readOnly checked={v === p.default} name={`p-${component.component_id}`} /> {String(v)}
              </label>
            </li>
          ))}
        </ul>
      )}
      {p && (!p.allowed_values || p.allowed_values.length === 0) && (
        <div className="control-note">
          Default: <strong>{fmt(p.default)}</strong> ({p.sql_type})
        </div>
      )}
    </fieldset>
  )
}

export function FilterControlZone({ component }: ZoneRenderProps) {
  const { model } = useDashboardContext()
  const ctl = model.controlByComponent[component.component_id]
  const label = ctl?.label ?? component.label ?? 'Filter'
  const mode = component.content?.control_mode ?? 'default'
  const params = ctl?.runtime_parameters ?? []
  const all = params.find((p) => p.kind === 'filter_all')
  const values = params.find((p) => p.kind === 'filter_values')
  const min = params.find((p) => p.kind === 'range_min')
  const max = params.find((p) => p.kind === 'range_max')
  return (
    <fieldset
      className="control"
      disabled
      aria-disabled="true"
      data-mode={mode}
      title={`Tableau mode: ${mode}. Values come from the data and are not loaded in the preview.`}
    >
      <legend className="control-label">
        <span className="control-label-text">{label}</span> <PreviewBadge />
      </legend>
      {!ctl && <div className="control-note">No filter definition is mapped to this control.</div>}
      {(min || max) && (
        <div className="control-range">
          <input type="text" readOnly aria-label="From" value={fmt(min?.default)} />
          <span className="control-range-sep">–</span>
          <input type="text" readOnly aria-label="To" value={fmt(max?.default)} />
        </div>
      )}
      {values && (
        <label className="control-all">
          <input type="checkbox" readOnly checked={all?.default === true} /> (All)
          {Array.isArray(values.default) && values.default.length > 0 && (
            <span className="control-note"> · default: {(values.default as unknown[]).map(String).join(', ')}</span>
          )}
        </label>
      )}
    </fieldset>
  )
}
