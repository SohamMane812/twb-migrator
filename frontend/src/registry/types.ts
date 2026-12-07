import type { ComponentType } from 'react'
import type { LayoutComponent } from '../api/schemas'

export interface ZoneRenderProps {
  component: LayoutComponent
}

export interface RegistryEntry {
  /** Name shown in the inspector (traceability: which React component drew the zone). */
  name: string
  /** Normalized component types (Phase 2 `component_type`) this entry renders. */
  types: string[]
  Component: ComponentType<ZoneRenderProps>
  /** Containers draw nothing themselves; the layout renderer places their children. */
  container?: boolean
}
