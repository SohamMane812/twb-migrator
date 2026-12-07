/** Zones without data: containers, spacers, legends, images, web pages, unsupported kinds. */
import type { ZoneRenderProps } from '../registry/types'

export function ContainerZone() {
  return null // children are placed by the layout renderer
}

export function SpacerZone() {
  return null // a blank area; its background (if any) comes from the zone style
}

export function LegendZone({ component }: ZoneRenderProps) {
  const field = component.content?.control_field?.instance ?? 'a field'
  return (
    <div className="placeholder" data-placeholder="legend">
      <div className="placeholder-title">{component.content?.legend_kind ?? 'Legend'} legend</div>
      <div className="placeholder-text">Encodes {field}. Legend rendering is not implemented in Phase 5.</div>
    </div>
  )
}

export function ImageZone({ component }: ZoneRenderProps) {
  const file = component.content?.image?.['image-file-url']
  return (
    <div className="placeholder" data-placeholder="image">
      <div className="placeholder-title">Image</div>
      <div className="placeholder-text">{file ? <code>{file}</code> : 'No file name stored'} — images are not embedded in a .twb.</div>
    </div>
  )
}

export function WebZone({ component }: ZoneRenderProps) {
  const url = component.content?.url
  return (
    <div className="placeholder" data-placeholder="web">
      <div className="placeholder-title">Web page</div>
      <div className="placeholder-text">{url ? <code>{url}</code> : 'No URL stored'} — not embedded (preview).</div>
    </div>
  )
}

export function UnsupportedZone({ component }: ZoneRenderProps) {
  return (
    <div className="placeholder placeholder-unsupported" data-placeholder="unsupported">
      <div className="placeholder-title">Unsupported zone</div>
      <div className="placeholder-text">
        Tableau kind <code>{component.tableau_kind}</code> ({component.component_type}){component.label ? ` · ${component.label}` : ''}
      </div>
    </div>
  )
}
