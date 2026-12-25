<script setup>
import { computed, defineAsyncComponent, nextTick, onMounted, ref, watch, watchEffect } from 'vue'
import { localizeError, messages } from './locales'

import PracticeStep from './PracticeStep.vue'
import LessonText from './LessonText.vue'
const TutorPanel = defineAsyncComponent(() => import('./TutorPanel.vue'))
import ReadAloud from './ReadAloud.vue'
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
const browseHelpProblem = ref(null)
const selectedHelpStep = ref(null)
const openTool = ref(null)
const helpProblem = computed(() => displayedProblems.value.find(problem =>
  problem.id === (browseProblems.value ? browseHelpProblem.value : activeProblem.value)))
const helpStep = computed(() => {
  const problem = helpProblem.value
  if (!problem) return null
  const supported = problem.steps.filter(step => step.has_help || (step.gradable && lesson.value.ai_available))
  const solved = lesson.value.progress.solved_steps[problem.id] ?? []
  return supported.find(step => step.id === selectedHelpStep.value)
    ?? supported.find(step => !solved.includes(step.id))
    ?? supported[0] ?? null
})
const helpContextKey = computed(() => helpStep.value && JSON.stringify([
  lesson.value.source_id, helpProblem.value.id, helpStep.value.id, variant.value,
]))
watch(helpContextKey, () => { openTool.value = null })

function selectHelpStep(problem, step) {
  if (browseProblems.value) browseHelpProblem.value = problem.id
  selectedHelpStep.value = step.id
}

function onProblemToggle(problem, event) {
  if (!browseProblems.value) return
  if (event.currentTarget.open) {
    browseHelpProblem.value = problem.id
    if (!problem.steps.some(step => step.id === selectedHelpStep.value)) selectedHelpStep.value = null
  } else if (browseHelpProblem.value === problem.id) {
    browseHelpProblem.value = null
  }
}

function toggleBrowse() {
  browseHelpProblem.value = null
  selectedHelpStep.value = null
  browseProblems.value = !browseProblems.value
}

function closeTool() {
  const selector = openTool.value === 'guide' ? '.hint-launch' : '.chat-launch'
  openTool.value = null
  nextTick(() => document.querySelector(selector)?.focus())
}

function toggleGuide() {
  if (openTool.value === 'guide') closeTool()
  else {
    openTool.value = 'guide'
    requestHelp(helpProblem.value, helpStep.value, 'start')
  }
}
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
  browseHelpProblem.value = null
  selectedHelpStep.value = null
  openTool.value = null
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
      request_id: ['history', 'starter'].includes(action) ? undefined : crypto.randomUUID(),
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

function attribution(value) {
  const match = /^(https?:\/\/[^\s<>]+)\s*(?:<([^<>]+)>)?$/i.exec(value.trim())
  return match ? { url: match[1], label: match[2] || match[1] } : { label: value }
}

onMounted(initialize)
</script>

<template>
  <a class="skip-link" href="#main-content">{{ t.skip }}</a>
  <main id="main-content" tabindex="-1">
    <header>
      <a class="brand" href="/" dir="ltr"><span class="brand-mark" aria-hidden="true">π</span>PyOAutor</a>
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
    <section v-else-if="session?.username" class="lesson">
      <div class="lesson-head">
      <button :disabled="busy" @click="lesson = null">{{ t.allLessons }}</button>
      <p class="lesson-number">{{ languageText(lesson, 'title') }}</p>
      <h1 dir="auto">{{ languageText(lesson, 'topics') || languageText(lesson, 'title') }}</h1>
      <p v-if="lesson.introduction" dir="auto">{{ lesson.introduction }}</p>
      <ReadAloud
        v-if="lesson.speech_available && firstProblem" :key="lesson.source_id"
        :label="t.listenIntro" :loading="t.loadingSpeech" :unavailable="t.speechUnavailable"
        :request="() => requestSpeech(firstProblem, firstProblem.steps[0], 'intro')"
      />
      <p aria-live="polite">{{ t.mastery }}: {{ percent.format(lesson.progress.mastery_percent / 100) }}</p>
      <progress :aria-label="t.mastery" :value="lesson.progress.mastery_percent" max="100"></progress>
      </div>
      <div class="lesson-tools">
      <p v-if="lesson.progress.status === 'mastered'" role="status">{{ t.mastered }}</p>
      <p v-else-if="lesson.progress.status === 'exhausted'" role="status">{{ t.exhausted }}</p>
      <p v-if="!lesson.problems.length">{{ t.noProblems }}</p>
      <button
        v-if="lesson.problems.some(problem => problem.has_variants)"
        :disabled="busy || variant >= 1000000"
        @click="openLesson(lesson, variant + 1)"
      >{{ t.variant }}</button>
      <button v-if="lesson.problems.length" :disabled="busy" @click="toggleBrowse">
        {{ browseProblems ? t.adaptive : t.browse }}
      </button>
      </div>
      <details
        v-for="problem in displayedProblems" :id="'problem-' + problem.id" :key="problem.id"
        :open="!browseProblems"
        @toggle="onProblemToggle(problem, $event)"
      >
        <summary><bdi>{{ languageText(problem, 'title') }}</bdi></summary>
        <LessonText v-if="problem.body" :text="languageText(problem, 'body')" :problem-id="problem.id" />
        <article v-for="(step, stepIndex) in problem.steps" :key="step.id"
          @focusin="selectHelpStep(problem, step)" @click="selectHelpStep(problem, step)">
        <div class="step-main">
        <p class="step-index" dir="auto">{{ locale === 'fa' ? 'گام' : 'Step' }} {{ (stepIndex + 1).toLocaleString(locale) }} / {{ problem.steps.length.toLocaleString(locale) }}</p>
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
        <PracticeStep v-if="results[step.id]?.correct === false"
          :key="step.id" :problem-id="problem.id" :locale="locale" />
        </div>
        </article>
        <footer v-if="problem.source || problem.license" class="attribution">
          <span>{{ locale === 'fa' ? 'منبع تمرین' : 'Source' }}</span>
          <template v-for="entry in [problem.source, problem.license].filter(Boolean).map(attribution)" :key="entry.label">
            <a v-if="entry.url" :href="entry.url" dir="auto">{{ entry.label }}</a>
            <bdi v-else>{{ entry.label }}</bdi>
          </template>
        </footer>
      </details>
        <div v-if="helpStep" :key="helpContextKey" class="floating-tools" @keydown.esc.stop="openTool && closeTool()">
        <p id="help-credit" class="visually-hidden">{{ t.helpCredit }}</p>
        <div v-if="helpStep.has_help" class="step-help">
          <button
            class="tool-circle hint-launch" type="button" :disabled="busy" :aria-expanded="openTool === 'guide'"
            :aria-label="t.hints" :title="t.helpCredit" aria-controls="floating-guide" aria-describedby="help-credit"
            @click="toggleGuide"
          >
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M9 17c0-3-4-4-4-9a7 7 0 0 1 14 0c0 5-4 6-4 9zM10 20h4m-3 3h2"/>
            </svg>
          </button>
          <div id="floating-guide" class="help-card" v-if="openTool === 'guide'">
            <button type="button" @click="closeTool">{{ t.hideHints }}</button>
            <h3>{{ t.hints }}</h3>
            <LessonText :text="languageText(helpStep, 'title')" :problem-id="helpProblem.id" />
            <p>{{ t.helpCredit }}</p>
            <p v-if="busy && !help[helpStep.id]" role="status">{{ t.loading }}</p>
            <button v-if="!busy && !help[helpStep.id]" type="button"
              @click="requestHelp(helpProblem, helpStep, 'start')">{{ t.retry }}</button>
            <div v-for="(item, index) in help[helpStep.id]" :key="item.id">
              <button
                v-if="!item.opened" type="button" :disabled="busy || !item.available"
                @click="requestHelp(helpProblem, helpStep, 'open', item)"
              >{{ item.type === 'scaffold' ? t.scaffold : t.hint }} {{ (index + 1).toLocaleString(locale) }}</button>
              <template v-else>
                <h3 dir="auto">{{ languageText(item, 'title') }}</h3>
                <LessonText :id="'hint-prompt-' + item.id" :text="languageText(item, 'text')" :problem-id="helpProblem.id" />
                <ReadAloud
                  v-if="lesson.speech_available && item.translation_fa?.text"
                  :label="t.listenHint" :loading="t.loadingSpeech" :unavailable="t.speechUnavailable"
                  :request="() => requestSpeech(helpProblem, helpStep, 'hint', item.id)"
                />
                <form v-if="item.type === 'scaffold' && !item.completed" @submit.prevent="requestHelp(helpProblem, helpStep, 'answer', item)">
                  <fieldset v-if="item.choices.length">
                    <legend>{{ t.choose }}</legend>
                    <label v-for="(choice, choiceIndex) in item.choices" :key="choiceIndex" class="choice">
                      <input v-model="helpDrafts[item.id]" type="radio" :name="item.id" :value="choice">
                      <LessonText :text="languageText(item, 'choices')?.[choiceIndex] ?? choice" :problem-id="helpProblem.id" />
                    </label>
                  </fieldset>
                  <label v-else>{{ t.answer }} <input v-model="helpDrafts[item.id]" :aria-describedby="'hint-prompt-' + item.id" dir="auto" maxlength="200"></label>
                  <button type="submit" :disabled="busy || !helpDrafts[item.id]?.trim()">{{ t.submit }}</button>
                </form>
                <p v-if="item.type === 'scaffold' && item.completed" role="status">{{ t.correct }}</p>
                <p v-else-if="helpResults[item.id] === false" role="status">{{ t.incorrect }}</p>
              </template>
            </div>
          </div>
        </div>
        <TutorPanel
          v-if="lesson.ai_available && helpStep.gradable"
          :problem-id="helpProblem.id" :labels="t"
          :prompt="languageText(helpStep, 'title')" :expanded="openTool === 'chat'"
          @toggle="openTool === 'chat' ? closeTool() : openTool = 'chat'"
          :request="(action, message) => requestTutor(helpProblem, helpStep, action, message)"
        />
        </div>
      <button
        v-if="!browseProblems && lesson.progress.next_problem_id && activeProblem !== lesson.progress.next_problem_id"
        :disabled="busy" @click="activeProblem = lesson.progress.next_problem_id"
      >{{ t.next }}</button>
    </section>
  </main>
</template>

<style src="./workspace.css"></style>
