/**
 * Vitest setup: jsdom lacks ResizeObserver; this stub records instances so tests can trigger
 * resize callbacks deterministically.
 */
import { cleanup } from '@testing-library/react'
import { afterEach } from 'vitest'

type ROCallback = (entries: unknown[], observer: unknown) => void

export class TestResizeObserver {
  static instances: TestResizeObserver[] = []
  readonly callback: ROCallback
  readonly targets: Element[] = []
  constructor(cb: ROCallback) {
    this.callback = cb
    TestResizeObserver.instances.push(this)
  }
  observe(el: Element) {
    this.targets.push(el)
  }
  unobserve() {}
  disconnect() {
    this.targets.length = 0
  }
  trigger() {
    this.callback([], this)
  }
}

;(globalThis as unknown as { ResizeObserver: unknown }).ResizeObserver = TestResizeObserver

afterEach(() => {
  cleanup()
  TestResizeObserver.instances = []
})
