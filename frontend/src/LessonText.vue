<script setup>
import { computed, defineAsyncComponent, onErrorCaptured, ref } from 'vue'

const props = defineProps({
  text: { type: String, required: true },
  problemId: { type: String, required: true },
})
const rich = computed(() => /[$*_`#<>\[\]~!\\]|^[-+>]|^\d+[.)]\s/m.test(props.text))
const failed = ref(false)
const RichLessonText = defineAsyncComponent(() => import('./RichLessonText.vue'))
onErrorCaptured(() => { failed.value = true; return false })
</script>

<template>
  <div class="lesson-text" dir="auto">
    <Suspense v-if="rich && !failed">
      <RichLessonText :text="text" :problem-id="problemId" />
      <template #fallback><span class="plain-text">{{ text }}</span></template>
    </Suspense>
    <span v-else class="plain-text">{{ text }}</span>
  </div>
</template>
