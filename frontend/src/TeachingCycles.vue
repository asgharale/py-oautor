<script setup>
import { onMounted, ref } from 'vue'
import LessonText from './LessonText.vue'

const props = defineProps({ slug: String, csrf: String })
const cycles = ref([])
const selected = ref(null)
const state = ref(null)
const answer = ref('')
const hint = ref('')
const feedback = ref(null)
const busy = ref(false)
const error = ref('')
const endpoint = () => `/api/courses/${encodeURIComponent(props.slug)}/teaching/`
const labels = {
  pre: 'پیش‌آزمون', practice: 'تمرین شخصی', post: 'پس‌آزمون',
  waiting: 'هنوز پیش‌آزمون آغاز نشده است.', finished: 'چرخه به پایان رسید.',
}
const date = new Intl.DateTimeFormat('fa-IR', { timeZone: 'Asia/Tehran', dateStyle: 'medium', timeStyle: 'short' })
const number = value => value.toLocaleString('fa-IR')

async function request(path, data) {
  const response = await fetch(endpoint() + path, data ? {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': props.csrf },
    body: JSON.stringify(data),
  } : undefined)
  if (!response.ok) throw new Error('درخواست انجام نشد. دوباره تلاش کنید یا سؤال را تازه کنید.')
  return response.json()
}

async function run(operation) {
  busy.value = true
  error.value = ''
  try {
    await operation()
  } catch {
    error.value = 'درخواست انجام نشد. دوباره تلاش کنید یا سؤال را تازه کنید.'
  } finally {
    busy.value = false
  }
}

function open(cycle) {
  return run(async () => {
    const data = await request(`${cycle.id}/`)
    selected.value = cycle
    changeQuestion(data)
  })
}

function changeQuestion(data) {
  state.value = data
  answer.value = ''
  hint.value = ''
  feedback.value = null
}

function submit() {
  return run(async () => {
    const data = await request(`${selected.value.id}/`, {
      action: 'answer', question: state.value.question.id, answer: answer.value,
    })
    if (data.feedback) feedback.value = data
    else changeQuestion(data)
  })
}

function showHint() {
  return run(async () => {
    const result = await request(`${selected.value.id}/`, { action: 'hint', question: state.value.question.id })
    hint.value = result.hint
  })
}

onMounted(async () => {
  await run(async () => { cycles.value = await request('') })
  const active = cycles.value.filter(cycle => !['waiting', 'finished'].includes(cycle.phase))
  if (active.length === 1) await open(active[0])
})
</script>

<template>
  <div v-if="cycles.length || error" class="teaching-cycles" lang="fa" dir="rtl">
    <h2>آزمون و تمرین کلاس</h2>
    <p v-if="error" role="alert">{{ error }}</p>
    <template v-if="!selected">
      <button v-for="cycle in cycles" :key="cycle.id" :disabled="busy" @click="open(cycle)">
        {{ cycle.title }} · {{ labels[cycle.phase] }}
      </button>
    </template>
    <template v-else>
      <button v-if="cycles.length > 1" type="button" :disabled="busy" @click="selected = null">همهٔ آزمون‌ها</button>
      <h3>{{ selected.title }}</h3>
      <p role="status">{{ labels[state.phase] }}</p>
      <div v-if="state.diagnosis.length && !feedback" class="diagnosis">
        <h4>نتیجهٔ پیش‌آزمون شما</h4>
        <div v-for="row in state.diagnosis" :key="row.name" class="skill">
          <strong>{{ row.name }}</strong>
          <span :class="{ weak: row.status === 'نیاز به تمرین' }">{{ row.status }}</span>
          <span v-if="row.answered">{{ number(row.right) }} پاسخ درست از {{ number(row.answered) }}</span>
        </div>
      </div>
      <p v-if="state.phase === 'practice' && !feedback">تمرین امروز · {{ number(state.daily_done) }} از حداکثر {{ number(state.daily_limit) }} سؤال</p>
      <p v-if="state.total !== null">پاسخ‌های ثبت‌شده: {{ state.completed.toLocaleString('fa-IR') }} از {{ state.total.toLocaleString('fa-IR') }}</p>
      <div v-if="state.question">
        <p class="target">{{ state.phase === 'practice' ? 'مهارت امروز' : 'مهارت' }} · {{ state.question.skill }}</p>
        <LessonText :text="state.question.text" problem-id="" />
        <template v-if="feedback">
          <p role="status">{{ feedback.feedback.correct ? 'درست است.' : 'پاسخ درست:' }}</p>
          <LessonText v-if="!feedback.feedback.correct" :text="feedback.feedback.answer" problem-id="" />
          <button type="button" @click="changeQuestion(feedback)">{{ feedback.question ? 'تمرین بعدی' : 'دیدن نتیجهٔ امروز' }}</button>
        </template>
        <template v-else>
          <form @submit.prevent="submit">
            <label>پاسخ <input v-model="answer" dir="auto" maxlength="200" autocomplete="off" required></label>
            <button type="submit" :disabled="busy || !answer.trim()">ثبت پاسخ</button>
          </form>
          <button v-if="state.hint_available && !hint" type="button" :disabled="busy" @click="showHint">راهنما</button>
          <LessonText v-if="hint" :text="hint" problem-id="" />
        </template>
      </div>
      <p v-else-if="state.daily_complete">تمرین‌های امروز را تمام کردید.</p>
      <p v-else-if="state.phase === 'practice'">فعلاً تمرین تازه‌ای برای مهارت‌های هدف باقی نمانده است.</p>
      <p v-else-if="state.phase === 'pre' || state.phase === 'post'">آزمون ثبت شد.</p>
      <p v-if="state.next_at">مرحلهٔ بعد · {{ date.format(new Date(state.next_at)) }} به وقت تهران</p>
      <button v-if="!state.question || error" type="button" :disabled="busy || !!feedback" @click="open(selected)">به‌روزرسانی</button>
    </template>
  </div>
</template>

<style scoped>
.teaching-cycles { padding: 1.15rem; background: var(--surface); border: 1px solid var(--line); border-radius: 1rem; }
.teaching-cycles h2 { margin: 0 0 .75rem; }
.teaching-cycles button { margin: .35rem 0 .35rem .5rem; }
.teaching-cycles input { max-width: 24rem; }
.diagnosis { margin-block: 1rem; padding: 1rem; background: var(--surface-soft); border-radius: .8rem; }
.diagnosis h4 { margin: 0 0 .45rem; }
.skill { display: flex; flex-wrap: wrap; gap: .35rem 1rem; align-items: center; padding-block: .4rem; }
.skill span:last-child { margin-inline-start: auto; }
.weak { color: var(--danger); font-weight: bold; }
.target { color: var(--ink); font-weight: bold; }
</style>
