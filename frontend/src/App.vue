<script setup>
import { computed, defineAsyncComponent, onMounted, ref, watchEffect } from 'vue'
import { localizeError, messages } from './locales'

const LessonText = defineAsyncComponent(() => import('./LessonText.vue'))
const TutorPanel = defineAsyncComponent(() => import('./TutorPanel.vue'))
const ReadAloud = defineAsyncComponent(() => import('./ReadAloud.vue'))
const locale = ref(localStorage.getItem('pyoautor-language') === 'en' ? 'en' : 'fa')
const t = computed(() => messages[locale.value])
const languageText = (item, key) => (locale.value === 'fa' ? item.translation_fa?.[key] : null) ?? item[key]
const percent = computed(() => new Intl.NumberFormat(locale.value, { style: 'percent' }))
watchEffect(() => {
  document.documentElement.lang = locale.value
  document.documentElement.dir = locale.value === 'fa' ? 'rtl' : 'ltr'
  localStorage.setItem('pyoautor-language', locale.value)
})

const session = ref(null)
const username = ref('')
const password = ref('')
const courses = ref([])
const course = ref(null)
const lessons = ref([])
const lesson = ref(null)
const drafts = ref({})
const results = ref({})
const help = ref({})
const helpDrafts = ref({})
const helpResults = ref({})
const variant = ref(0)
const activeProblem = ref(null)
const browseProblems = ref(false)
const displayedProblems = computed(() => {
  const problems = lesson.value?.problems ?? []
  return browseProblems.value ? problems : problems.filter(problem => problem.id === activeProblem.value)
})
const firstProblem = computed(() => lesson.value?.problems.find(problem => problem.steps.length))
const busy = ref(false)
const error = ref('')

async function api(path, options) {
  const response = await fetch('/api/' + path, options)
  const data = await response.json().catch(() => null)
  if (!response.ok || data === null) {
    throw new Error(localizeError(data?.detail, locale.value))
  }
  return data
}

async function run(action) {
  busy.value = true
  error.value = ''
  try {
    await action()
  } catch (failure) {
    error.value = failure instanceof TypeError ? t.value.serverError : failure.message
  } finally {
    busy.value = false
  }
}

async function loadCourses() {
  courses.value = await api('courses/')
  const link = new URLSearchParams(location.search)
  const selectedCourse = courses.value.find(item => item.slug === link.get('course'))
  if (selectedCourse && link.has('lesson')) {
    await loadCourse(selectedCourse)
    const selectedLesson = lessons.value.find(item => item.source_id === link.get('lesson'))
    if (selectedLesson) await loadLesson(selectedLesson)
  }
}

function initialize() {
  return run(async () => {
    session.value = await api('session/')
    if (session.value.username) await loadCourses()
  })
}

async function updateSession(action, credentials) {
  session.value = await api('session/' + action + '/', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRFToken': session.value.csrfToken,
    },
    body: JSON.stringify(credentials),
  })
}

function signIn() {
  return run(async () => {
    await updateSession('login', { username: username.value, password: password.value })
    password.value = ''
    await loadCourses()
  })
}

function signOut() {
  return run(async () => {
    await updateSession('logout', {})
    courses.value = []
    course.value = null
    lesson.value = null
    drafts.value = {}
    results.value = {}
    help.value = {}
    helpDrafts.value = {}
    helpResults.value = {}
  })
}

function openCourse(selected) {
  return run(() => loadCourse(selected))
}

async function loadCourse(selected) {
  lessons.value = await api(`courses/${encodeURIComponent(selected.slug)}/lessons/`)
  course.value = selected
}

async function loadLesson(selected, number = 0) {
  const slug = encodeURIComponent(course.value.slug)
  const source = encodeURIComponent(selected.source_id)
  lesson.value = await api(`courses/${slug}/lessons/${source}/?variant=${number}`)
  variant.value = number
  activeProblem.value = lesson.value.progress.next_problem_id
  browseProblems.value = false
  drafts.value = {}
  results.value = {}
  help.value = {}
  helpDrafts.value = {}
  helpResults.value = {}
}

function openLesson(selected, number = 0) {
  return run(() => loadLesson(selected, number))
}

function submitAnswer(problem, step) {
  return run(async () => {
    const slug = encodeURIComponent(course.value.slug)
    const source = encodeURIComponent(lesson.value.source_id)
    const result = await api(`courses/${slug}/lessons/${source}/attempts/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': session.value.csrfToken },
      body: JSON.stringify({
        request_id: crypto.randomUUID(),
        variant_token: problem.variant_token,
        step_id: step.id,
        answer: drafts.value[step.id],
      }),
    })
    results.value[step.id] = result
    lesson.value.progress = result.progress
  })
}

function requestHelp(problem, step, action, hint) {
  return run(async () => {
    const slug = encodeURIComponent(course.value.slug)
    const source = encodeURIComponent(lesson.value.source_id)
    const response = await api(`courses/${slug}/lessons/${source}/help/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': session.value.csrfToken },
      body: JSON.stringify({
        action, step_id: step.id, variant_token: problem.variant_token,
        hint_id: hint?.id, answer: action === 'answer' ? helpDrafts.value[hint.id] : undefined,
      }),
    })
    help.value[step.id] = response.hints
    if (action === 'answer') helpResults.value[hint.id] = response.correct
  })
}

function requestTutor(problem, step, action, message) {
  const slug = encodeURIComponent(course.value.slug)
  const source = encodeURIComponent(lesson.value.source_id)
  return api(`courses/${slug}/lessons/${source}/tutor/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': session.value.csrfToken },
    body: JSON.stringify({
      action, message, step_id: step.id, variant_token: problem.variant_token,
      request_id: action === 'history' ? undefined : crypto.randomUUID(),
    }),
  })
}

async function requestSpeech(problem, step, part, hintId) {
  const slug = encodeURIComponent(course.value.slug)
  const source = encodeURIComponent(lesson.value.source_id)
  const response = await fetch(`/api/courses/${slug}/lessons/${source}/speech/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': session.value.csrfToken },
    body: JSON.stringify({ variant_token: problem.variant_token, step_id: step.id, part, hint_id: hintId }),
  })
  if (!response.ok || !response.headers.get('Content-Type')?.startsWith('audio/wav')) {
    throw new Error(t.value.speechUnavailable)
  }
  return response.blob()
}

onMounted(initialize)
</script>

<template>
  <a class="skip-link" href="#main-content">{{ t.skip }}</a>
  <main id="main-content" tabindex="-1">
    <header>
      <a href="/">PyOAutor</a>
      <div class="header-actions">
        <button type="button" :lang="locale === 'fa' ? 'en' : 'fa'" @click="locale = locale === 'fa' ? 'en' : 'fa'">
          {{ locale === 'fa' ? 'English' : 'فارسی' }}
        </button>
        <button v-if="session?.username" :disabled="busy" @click="signOut">{{ t.signOut }}</button>
      </div>
    </header>
    <p v-if="error" role="alert">{{ error }}</p>
    <p v-if="!session && busy" role="status">{{ t.connecting }}</p>
    <button v-if="!session && error" @click="initialize">{{ t.retry }}</button>
    <form v-if="session && !session.username" @submit.prevent="signIn">
      <h1>{{ t.signIn }}</h1>
      <label>{{ t.username }} <input v-model="username" autocomplete="username" dir="auto" required></label>
      <label>{{ t.password }} <input v-model="password" type="password" autocomplete="current-password" dir="auto" required></label>
      <button :disabled="busy" type="submit">{{ t.signIn }}</button>
    </form>
    <section v-if="session?.username && !course">
      <h1>{{ t.courses }}</h1>
      <p v-if="busy" role="status">{{ t.loading }}</p>
      <ul v-else-if="courses.length">
        <li v-for="course in courses" :key="course.slug">
          <h2><button dir="auto" :disabled="busy" @click="openCourse(course)">{{ locale === 'fa' && course.title_fa ? course.title_fa : course.title }}</button></h2>
          <p v-if="course.description" dir="auto">{{ course.description }}</p>
        </li>
      </ul>
      <button v-else-if="error" @click="run(loadCourses)">{{ t.reloadCourses }}</button>
      <p v-else>{{ t.noCourses }}</p>
    </section>
    <section v-else-if="session?.username && !lesson">
      <button :disabled="busy" @click="course = null">{{ t.allCourses }}</button>
      <h1 dir="auto">{{ locale === 'fa' && course.title_fa ? course.title_fa : course.title }}</h1>
      <p v-if="busy" role="status">{{ t.loading }}</p>
      <p v-if="!lessons.length && !busy">{{ t.noLessons }}</p>
      <ul>
        <li v-for="item in lessons" :key="item.source_id">
          <button dir="auto" :disabled="busy" @click="openLesson(item)">{{ languageText(item, 'title') }}</button>
          <bdi v-if="item.topics"> {{ languageText(item, 'topics') }}</bdi>
        </li>
      </ul>
    </section>
    <section v-else-if="session?.username">
      <button :disabled="busy" @click="lesson = null">{{ t.allLessons }}</button>
      <h1 dir="auto">{{ languageText(lesson, 'title') }}</h1>
      <p v-if="lesson.topics" dir="auto">{{ languageText(lesson, 'topics') }}</p>
      <ReadAloud
        v-if="lesson.speech_available && firstProblem" :key="lesson.source_id"
        :label="t.listenIntro" :loading="t.loadingSpeech" :unavailable="t.speechUnavailable"
        :request="() => requestSpeech(firstProblem, firstProblem.steps[0], 'intro')"
      />
      <p aria-live="polite">{{ t.mastery }}: {{ percent.format(lesson.progress.mastery_percent / 100) }}</p>
      <progress :aria-label="t.mastery" :value="lesson.progress.mastery_percent" max="100"></progress>
      <p v-if="lesson.progress.status === 'mastered'" role="status">{{ t.mastered }}</p>
      <p v-else-if="lesson.progress.status === 'exhausted'" role="status">{{ t.exhausted }}</p>
      <p v-if="!lesson.problems.length">{{ t.noProblems }}</p>
      <p v-if="lesson.problems.length && !lesson.ai_available">{{ t.aiUnavailable }}</p>
      <button
        v-if="lesson.problems.some(problem => problem.has_variants)"
        :disabled="busy || variant >= 1000000"
        @click="openLesson(lesson, variant + 1)"
      >{{ t.variant }}</button>
      <button v-if="lesson.problems.length" :disabled="busy" @click="browseProblems = !browseProblems">
        {{ browseProblems ? t.adaptive : t.browse }}
      </button>
      <details
        v-for="problem in displayedProblems" :id="'problem-' + problem.id" :key="problem.id"
        :open="!browseProblems"
      >
        <summary><bdi>{{ languageText(problem, 'title') }}</bdi></summary>
        <LessonText v-if="problem.body" :text="languageText(problem, 'body')" :problem-id="problem.id" />
        <article v-for="step in problem.steps" :key="step.id">
        <form
          @input="delete results[step.id]" @submit.prevent="submitAnswer(problem, step)"
        >
          <LessonText :id="'prompt-' + step.id" :text="languageText(step, 'title')" :problem-id="problem.id" />
          <LessonText v-if="step.body" :text="step.body" :problem-id="problem.id" />
          <ReadAloud
            v-if="lesson.speech_available" :key="step.id + ':' + variant"
            :label="t.listenPrompt" :loading="t.loadingSpeech" :unavailable="t.speechUnavailable"
            :request="() => requestSpeech(problem, step, 'prompt')"
          />
          <fieldset v-if="step.choices.length">
            <legend :aria-describedby="'prompt-' + step.id">{{ t.choose }}</legend>
            <label v-for="(choice, index) in step.choices" :key="index" class="choice">
              <input v-model="drafts[step.id]" type="radio" :name="step.id" :value="choice">
              <LessonText :text="languageText(step, 'choices')?.[index] ?? choice" :problem-id="problem.id" />
            </label>
          </fieldset>
          <template v-else-if="step.type === 'TextBox'">
            <label>{{ t.answer }} <input v-model="drafts[step.id]" :aria-describedby="'prompt-' + step.id" dir="auto" autocomplete="off" maxlength="200"></label>
          </template>
          <button v-if="step.gradable" :disabled="busy || !drafts[step.id]?.trim()" type="submit">{{ t.submit }}</button>
          <p v-if="results[step.id]" role="status">{{ results[step.id].correct ? t.correct : t.incorrect }}</p>
          <p v-else-if="lesson.progress.solved_steps[problem.id]?.includes(step.id)">{{ t.solved }}</p>
        </form>
        <div v-if="step.has_help" class="step-help">
          <button
            type="button" :disabled="busy" :aria-expanded="Boolean(help[step.id])"
            @click="help[step.id] ? delete help[step.id] : requestHelp(problem, step, 'list')"
          >{{ help[step.id] ? t.hideHints : t.hints }}</button>
          <template v-if="help[step.id]">
            <p>{{ t.helpCredit }}</p>
            <div v-for="(item, index) in help[step.id]" :key="item.id">
              <button
                v-if="!item.opened" type="button" :disabled="busy || !item.available"
                @click="requestHelp(problem, step, 'open', item)"
              >{{ item.type === 'scaffold' ? t.scaffold : t.hint }} {{ (index + 1).toLocaleString(locale) }}</button>
              <template v-else>
                <h3 dir="auto">{{ languageText(item, 'title') }}</h3>
                <LessonText :id="'hint-prompt-' + item.id" :text="languageText(item, 'text')" :problem-id="problem.id" />
                <ReadAloud
                  v-if="lesson.speech_available && item.translation_fa?.text"
                  :label="t.listenHint" :loading="t.loadingSpeech" :unavailable="t.speechUnavailable"
                  :request="() => requestSpeech(problem, step, 'hint', item.id)"
                />
                <form v-if="item.type === 'scaffold' && !item.completed" @submit.prevent="requestHelp(problem, step, 'answer', item)">
                  <fieldset v-if="item.choices.length">
                    <legend>{{ t.choose }}</legend>
                    <label v-for="(choice, choiceIndex) in item.choices" :key="choiceIndex" class="choice">
                      <input v-model="helpDrafts[item.id]" type="radio" :name="item.id" :value="choice">
                      <LessonText :text="languageText(item, 'choices')?.[choiceIndex] ?? choice" :problem-id="problem.id" />
                    </label>
                  </fieldset>
                  <label v-else>{{ t.answer }} <input v-model="helpDrafts[item.id]" :aria-describedby="'hint-prompt-' + item.id" dir="auto" maxlength="200"></label>
                  <button type="submit" :disabled="busy || !helpDrafts[item.id]?.trim()">{{ t.submit }}</button>
                </form>
                <p v-if="item.type === 'scaffold' && item.completed" role="status">{{ t.correct }}</p>
                <p v-else-if="helpResults[item.id] === false" role="status">{{ t.incorrect }}</p>
              </template>
            </div>
          </template>
        </div>
        <TutorPanel
          v-if="lesson.ai_available && step.gradable" :key="step.id + ':' + variant"
          :problem-id="problem.id" :labels="t"
          :request="(action, message) => requestTutor(problem, step, action, message)"
        />
        </article>
        <p v-if="problem.source || problem.license" class="attribution" dir="ltr">
          {{ problem.source }} {{ problem.license }}
        </p>
      </details>
      <button
        v-if="!browseProblems && lesson.progress.next_problem_id && activeProblem !== lesson.progress.next_problem_id"
        :disabled="busy" @click="activeProblem = lesson.progress.next_problem_id"
      >{{ t.next }}</button>
    </section>
  </main>
</template>

<style>
:root { font-family: system-ui, sans-serif; color: #172f2c; background: #f3f6f3; }
body { margin: 0; }
main { max-width: 46rem; margin: auto; padding: 2rem 1rem; }
header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 2rem; }
header a { color: #15574b; font-weight: 700; }
.header-actions { display: flex; gap: .5rem; }
main > form, section { background: white; padding: 1.5rem; border: 1px solid #d5e0dc; border-radius: .75rem; }
main > form { max-width: 24rem; display: grid; gap: 1rem; }
h1 { margin: 0; }
label { display: grid; gap: .35rem; }
input, button { font: inherit; padding: .55rem .7rem; border-radius: .35rem; }
input { border: 1px solid #6c837b; }
button { justify-self: start; color: white; background: #15574b; border: 1px solid #15574b; cursor: pointer; }
button:disabled { opacity: .6; cursor: default; }
:focus-visible { outline: 3px solid #185ca8; outline-offset: 3px; }
.skip-link { position: absolute; inset-inline-start: .75rem; inset-block-start: .75rem; z-index: 1; background: white; padding: .5rem; }
.skip-link:not(:focus) { clip-path: inset(50%); }
[role="alert"] { color: #922b24; }
details { border-top: 1px solid #d5e0dc; padding: .8rem 0; }
summary { cursor: pointer; font-weight: 600; }
.lesson-text img { max-width: 100%; }
.attribution { font-size: .85rem; overflow-wrap: anywhere; }
.choice { display: flex; align-items: baseline; gap: .5rem; }
.choice p { margin: .25rem 0; }
details form { display: grid; gap: .5rem; margin-bottom: 1rem; }
details form > p { margin: 0; }
.step-help { margin-block: 0 1.25rem; }
.step-help button { margin-block: .2rem; }
</style>
