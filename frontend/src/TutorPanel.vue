<script setup>
import { ref } from 'vue'
import LessonText from './LessonText.vue'

const props = defineProps({
  problemId: { type: String, required: true },
  labels: { type: Object, required: true },
  request: { type: Function, required: true },
})
const expanded = ref(false)
const turns = ref([])
const draft = ref('')
const error = ref('')
const busy = ref(false)

async function send(action) {
  busy.value = true
  error.value = ''
  try {
    const response = await props.request(action, action === 'chat' ? draft.value.trim() : undefined)
    turns.value = response.turns
    if (action === 'chat') draft.value = ''
  } catch (failure) {
    error.value = failure instanceof TypeError ? props.labels.serverError : failure.message
  } finally {
    busy.value = false
  }
}

function toggle() {
  expanded.value = !expanded.value
  if (expanded.value) send('history')
}
</script>

<template>
  <div class="tutor-panel">
    <button type="button" class="tool-circle chat-launch" :disabled="busy" :aria-expanded="expanded"
      :aria-label="expanded ? labels.closeTutor : labels.aiTutor" :title="labels.aiTutor" @click="toggle">
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M12 3v3M5 6h14a2 2 0 0 1 2 2v10H10l-5 4v-4H3V8a2 2 0 0 1 2-2Z"/>
        <path d="M8 11v2m8-2v2"/>
      </svg>
    </button>
    <div class="help-card" v-if="expanded" @keydown.esc="expanded = false">
      <button type="button" @click="expanded = false">{{ labels.closeTutor }}</button>
      <h3>{{ labels.aiTutor }}</h3>
      <p>{{ labels.aiPrivacy }}</p>
      <div role="log" :aria-label="labels.aiTutor">
        <div v-for="(turn, index) in turns" :key="index">
          <p v-if="turn.message" dir="auto"><strong>{{ labels.you }} </strong>{{ turn.message }}</p>
          <p><strong>{{ turn.kind === 'hint' ? labels.aiHint : labels.aiTutor }}</strong></p>
          <LessonText :text="turn.reply" :problem-id="problemId" />
        </div>
      </div>
      <p v-if="busy" role="status">{{ labels.aiWorking }}</p>
      <p v-if="error" role="alert">{{ error }}</p>
      <button type="button" :disabled="busy" @click="send('hint')">{{ labels.aiHint }}</button>
      <form @submit.prevent="send('chat')">
        <label>{{ labels.aiQuestion }} <textarea v-model="draft" dir="auto" maxlength="1000" rows="3"></textarea></label>
        <button type="submit" :disabled="busy || !draft.trim()">{{ labels.aiSend }}</button>
      </form>
    </div>
  </div>
</template>

<style scoped>
.tutor-panel { margin-block: 0 1.25rem; }
textarea { font: inherit; max-inline-size: 100%; }
</style>
