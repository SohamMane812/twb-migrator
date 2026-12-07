import { describe, expect, it } from 'vitest'
import { registerZoneComponent, registeredTypes, resolveZoneComponent, UNSUPPORTED_ENTRY } from './componentRegistry'

describe('component registry', () => {
  it.each([
    ['visualization', 'VisualizationCard'],
    ['text', 'TextZone'],
    ['title', 'TextZone'],
    ['filter_control', 'FilterControlZone'],
    ['highlight_control', 'FilterControlZone'],
    ['parameter_control', 'ParameterControlZone'],
    ['container', 'ContainerZone'],
    ['spacer', 'SpacerZone'],
    ['legend', 'LegendZone'],
    ['image', 'ImageZone'],
    ['web', 'WebZone'],
  ])('maps %s to %s', (type, name) => {
    expect(resolveZoneComponent(type).name).toBe(name)
  })

  it('uses the visible unsupported placeholder for unknown types', () => {
    expect(resolveZoneComponent('mystery-widget')).toBe(UNSUPPORTED_ENTRY)
  })

  it('marks only containers as containers', () => {
    expect(resolveZoneComponent('container').container).toBe(true)
    expect(resolveZoneComponent('visualization').container).toBeFalsy()
  })

  it('lets new types be registered without touching layout code', () => {
    registerZoneComponent({ name: 'Custom', types: ['custom_kind'], Component: () => null })
    expect(resolveZoneComponent('custom_kind').name).toBe('Custom')
    expect(registeredTypes()).toContain('custom_kind')
  })
})
