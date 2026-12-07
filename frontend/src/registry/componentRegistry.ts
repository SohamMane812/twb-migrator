/**
 * Component registry: Phase 2 `component_type` -> React component. Layout code asks the registry;
 * it never switches on component types itself. Extend with registerZoneComponent().
 */
import { FilterControlZone, ParameterControlZone } from '../components/ControlZones'
import { ContainerZone, ImageZone, LegendZone, SpacerZone, UnsupportedZone, WebZone } from '../components/SimpleZones'
import { TextZone } from '../components/TextZone'
import { VisualizationCard } from '../viz/VisualizationCard'
import type { RegistryEntry } from './types'

const entries: RegistryEntry[] = [
  { name: 'VisualizationCard', types: ['visualization'], Component: VisualizationCard },
  { name: 'TextZone', types: ['text', 'title'], Component: TextZone },
  { name: 'FilterControlZone', types: ['filter_control', 'highlight_control'], Component: FilterControlZone },
  { name: 'ParameterControlZone', types: ['parameter_control'], Component: ParameterControlZone },
  { name: 'ContainerZone', types: ['container'], Component: ContainerZone, container: true },
  { name: 'SpacerZone', types: ['spacer'], Component: SpacerZone },
  { name: 'LegendZone', types: ['legend'], Component: LegendZone },
  { name: 'ImageZone', types: ['image'], Component: ImageZone },
  { name: 'WebZone', types: ['web'], Component: WebZone },
]

export const UNSUPPORTED_ENTRY: RegistryEntry = { name: 'UnsupportedZone', types: [], Component: UnsupportedZone }

export function resolveZoneComponent(componentType: string): RegistryEntry {
  return entries.find((e) => e.types.includes(componentType)) ?? UNSUPPORTED_ENTRY
}

export function registerZoneComponent(entry: RegistryEntry): void {
  entries.unshift(entry) // newest registration wins
}

export function registeredTypes(): string[] {
  return entries.flatMap((e) => e.types)
}
