<template>
  <span>{{ formattedDisplay }}</span>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'

const props = withDefaults(
  defineProps<{
    value?: number | null
    decimals?: number
    duration?: number
    suffix?: string
    fallback?: string
  }>(),
  {
    value: 0,
    decimals: 0,
    duration: 720,
    suffix: '',
    fallback: '-'
  }
)

const displayVal = ref<number>(0)
let rafId: number | null = null

const prefersReducedMotion = () =>
  typeof window !== 'undefined' &&
  window.matchMedia &&
  window.matchMedia('(prefers-reduced-motion: reduce)').matches

function animateTo(target: number) {
  if (rafId !== null) {
    window.cancelAnimationFrame(rafId)
    rafId = null
  }
  if (prefersReducedMotion() || props.duration <= 0) {
    displayVal.value = target
    return
  }

  const startVal = displayVal.value
  const diff = target - startVal
  if (Math.abs(diff) < 1e-6) {
    displayVal.value = target
    return
  }

  const startTime = performance.now()
  const duration = props.duration

  const tick = (now: number) => {
    const elapsed = now - startTime
    const t = Math.min(1, elapsed / duration)
    // Smooth ease-out-expo curve
    const eased = t === 1 ? 1 : 1 - Math.pow(2, -10 * t)
    displayVal.value = startVal + diff * eased
    if (t < 1) {
      rafId = window.requestAnimationFrame(tick)
    } else {
      displayVal.value = target
      rafId = null
    }
  }
  rafId = window.requestAnimationFrame(tick)
}

watch(
  () => props.value,
  (val) => {
    if (val === null || val === undefined || Number.isNaN(Number(val))) {
      return
    }
    animateTo(Number(val))
  },
  { immediate: true }
)

const formattedDisplay = computed(() => {
  if (props.value === null || props.value === undefined || Number.isNaN(Number(props.value))) {
    return props.fallback
  }
  const num = props.decimals > 0
    ? displayVal.value.toFixed(props.decimals)
    : String(Math.round(displayVal.value))
  return `${num}${props.suffix}`
})

onBeforeUnmount(() => {
  if (rafId !== null) {
    window.cancelAnimationFrame(rafId)
  }
})
</script>
