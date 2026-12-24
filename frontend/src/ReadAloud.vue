<script setup>
import { nextTick, onBeforeUnmount, ref } from 'vue'

const props = defineProps({
  request: { type: Function, required: true },
  label: { type: String, required: true },
  loading: { type: String, required: true },
  unavailable: { type: String, required: true },
})
const source = ref('')
const player = ref(null)
const busy = ref(false)
const error = ref(false)
let disposed = false

async function listen() {
  busy.value = true
  error.value = false
  try {
    const audio = await props.request()
    if (disposed) return
    source.value = URL.createObjectURL(audio)
    await nextTick()
    await player.value?.play().catch(() => {})
  } catch {
    if (!disposed) error.value = true
  } finally {
    if (!disposed) busy.value = false
  }
}

onBeforeUnmount(() => {
  disposed = true
  if (source.value) URL.revokeObjectURL(source.value)
})
</script>

<template>
  <div class="read-aloud">
    <audio v-if="source" ref="player" :src="source" :aria-label="label" controls></audio>
    <button v-else type="button" :disabled="busy" @click="listen">{{ busy ? loading : label }}</button>
    <p v-if="error" role="alert">{{ unavailable }}</p>
  </div>
</template>

<style scoped>
.read-aloud { margin-block: .4rem; }
audio { max-inline-size: 100%; }
</style>
