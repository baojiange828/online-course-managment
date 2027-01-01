import type { Directive, DirectiveBinding } from 'vue'

export interface SpotlightOptions {
  maxTilt?: number
  dark?: boolean
  lift?: number
}

interface SpotlightCleanup {
  onMove: (e: PointerEvent) => void
  onLeave: () => void
  rafId: number | null
}

const cleanupMap = new WeakMap<HTMLElement, SpotlightCleanup>()

const prefersReducedMotion = () =>
  typeof window !== 'undefined' &&
  window.matchMedia &&
  window.matchMedia('(prefers-reduced-motion: reduce)').matches

export const vSpotlight: Directive<HTMLElement, SpotlightOptions | undefined> = {
  mounted(el: HTMLElement, binding: DirectiveBinding<SpotlightOptions | undefined>) {
    const opts = binding.value || {}
    const maxTilt = Math.min(opts.maxTilt ?? 2.8, 4)
    const lift = opts.lift ?? -2
    const cls = opts.dark ? 'fx-spotlight-dark' : 'fx-spotlight'
    el.classList.add(cls)

    const state: SpotlightCleanup = {
      rafId: null,
      onMove(e: PointerEvent) {
        if (e.pointerType === 'touch') return
        const clientX = e.clientX
        const clientY = e.clientY
        if (state.rafId !== null) return

        state.rafId = window.requestAnimationFrame(() => {
          state.rafId = null
          const rect = el.getBoundingClientRect()
          if (rect.width <= 0 || rect.height <= 0) return

          const x = clientX - rect.left
          const y = clientY - rect.top
          const px = Math.max(0, Math.min(1, x / rect.width))
          const py = Math.max(0, Math.min(1, y / rect.height))

          el.style.setProperty('--mx', `${x.toFixed(1)}px`)
          el.style.setProperty('--my', `${y.toFixed(1)}px`)
          el.style.setProperty('--spot-opacity', '1')

          if (!prefersReducedMotion() && maxTilt > 0) {
            const rx = ((0.5 - py) * 2 * maxTilt).toFixed(2)
            const ry = ((px - 0.5) * 2 * maxTilt).toFixed(2)
            el.style.setProperty('--rx', `${rx}deg`)
            el.style.setProperty('--ry', `${ry}deg`)
            el.style.setProperty('--ty', `${lift}px`)
            el.classList.add('is-tilting')
          }
        })
      },
      onLeave() {
        if (state.rafId !== null) {
          window.cancelAnimationFrame(state.rafId)
          state.rafId = null
        }
        el.classList.remove('is-tilting')
        el.style.setProperty('--spot-opacity', '0')
        el.style.setProperty('--rx', '0deg')
        el.style.setProperty('--ry', '0deg')
        el.style.setProperty('--ty', '0px')
      }
    }

    el.addEventListener('pointermove', state.onMove, { passive: true })
    el.addEventListener('pointerleave', state.onLeave, { passive: true })
    cleanupMap.set(el, state)
  },

  beforeUnmount(el: HTMLElement) {
    const state = cleanupMap.get(el)
    if (!state) return
    if (state.rafId !== null) {
      window.cancelAnimationFrame(state.rafId)
    }
    el.removeEventListener('pointermove', state.onMove)
    el.removeEventListener('pointerleave', state.onLeave)
    cleanupMap.delete(el)
  }
}
