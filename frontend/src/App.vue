<script setup>
import { computed, defineAsyncComponent, onMounted, ref } from 'vue'

const LessonText = defineAsyncComponent(() => import('./LessonText.vue'))

const session = ref(null)
const username = ref('')
const password = ref('')
const courses = ref([])
const course = ref(null)
const lessons = ref([])
const lesson = ref(null)
const drafts = ref({})
const results = ref({})
const variant = ref(0)
const activeProblem = ref(null)
const browseProblems = ref(false)
const displayedProblems = computed(() => {
  const problems = lesson.value?.problems ?? []
  return browseProblems.value ? problems : problems.filter(problem => problem.id === activeProblem.value)
})
const busy = ref(false)
const error = ref('')

async function api(path, options) {
  const response = await fetch('/api/' + path, options)
  const data = await response.json().catch(() => null)
  if (!response.ok || data === null) {
    throw new Error(data?.detail || 'The server could not complete your request.')
  }
  return data
}

async function run(action) {
  busy.value = true
  error.value = ''
  try {
    await action()
  } catch (failure) {
    error.value = failure.message
  } finally {
    busy.value = false
  }
}

async function loadCourses() {
  courses.value = await api('courses/')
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
  })
}

function openCourse(selected) {
  return run(async () => {
    lessons.value = await api(`courses/${encodeURIComponent(selected.slug)}/lessons/`)
    course.value = selected
  })
}

function openLesson(selected, number = 0) {
  return run(async () => {
    const slug = encodeURIComponent(course.value.slug)
    const source = encodeURIComponent(selected.source_id)
    lesson.value = await api(`courses/${slug}/lessons/${source}/?variant=${number}`)
    variant.value = number
    activeProblem.value = lesson.value.progress.next_problem_id
    browseProblems.value = false
    drafts.value = {}
    results.value = {}
  })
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

onMounted(initialize)
</script>

<template>
  <main>
    <header>
      <a href="/">PyOAutor</a>
      <button v-if="session?.username" :disabled="busy" @click="signOut">Sign out</button>
    </header>
    <p v-if="error" role="alert">{{ error }}</p>
    <p v-if="!session && busy" role="status">Connecting…</p>
    <button v-if="!session && error" @click="initialize">Retry</button>
    <form v-if="session && !session.username" @submit.prevent="signIn">
      <h1>Sign in</h1>
      <label>Username <input v-model="username" autocomplete="username" required></label>
      <label>Password <input v-model="password" type="password" autocomplete="current-password" required></label>
      <button :disabled="busy" type="submit">Sign in</button>
    </form>
    <section v-if="session?.username && !course">
      <h1>Your courses</h1>
      <p v-if="busy" role="status">Loading…</p>
      <ul v-else-if="courses.length">
        <li v-for="course in courses" :key="course.slug">
          <h2><button :disabled="busy" @click="openCourse(course)">{{ course.title }}</button></h2>
          <p v-if="course.description">{{ course.description }}</p>
        </li>
      </ul>
      <button v-else-if="error" @click="run(loadCourses)">Reload courses</button>
      <p v-else>You’re not enrolled in any courses yet.</p>
    </section>
    <section v-else-if="session?.username && !lesson">
      <button :disabled="busy" @click="course = null">All courses</button>
      <h1>{{ course.title }}</h1>
      <p v-if="busy" role="status">Loading…</p>
      <p v-if="!lessons.length && !busy">No lessons are available yet.</p>
      <ul>
        <li v-for="item in lessons" :key="item.source_id">
          <button :disabled="busy" @click="openLesson(item)">{{ item.title }}</button>
          <span v-if="item.topics"> {{ item.topics }}</span>
        </li>
      </ul>
    </section>
    <section v-else-if="session?.username">
      <button :disabled="busy" @click="lesson = null">All lessons</button>
      <h1>{{ lesson.title }}</h1>
      <p v-if="lesson.topics">{{ lesson.topics }}</p>
      <p>Lesson mastery: {{ lesson.progress.mastery_percent }}%</p>
      <progress aria-label="Lesson mastery" :value="lesson.progress.mastery_percent" max="100"></progress>
      <p v-if="lesson.progress.status === 'mastered'" role="status">Lesson mastered.</p>
      <p v-else-if="lesson.progress.status === 'exhausted'" role="status">No more adaptive problems are available.</p>
      <p v-if="!lesson.problems.length">No problems are available in this lesson yet.</p>
      <button
        v-if="lesson.problems.some(problem => problem.has_variants)"
        :disabled="busy || variant >= 1000000"
        @click="openLesson(lesson, variant + 1)"
      >Try another variant</button>
      <button v-if="lesson.problems.length" :disabled="busy" @click="browseProblems = !browseProblems">
        {{ browseProblems ? 'Return to adaptive practice' : 'Browse all problems' }}
      </button>
      <details
        v-for="problem in displayedProblems" :id="'problem-' + problem.id" :key="problem.id"
        :open="!browseProblems"
      >
        <summary>{{ problem.title }}</summary>
        <LessonText v-if="problem.body" :text="problem.body" :problem-id="problem.id" />
        <form
          v-for="step in problem.steps" :key="step.id"
          @input="delete results[step.id]" @submit.prevent="submitAnswer(problem, step)"
        >
          <LessonText :text="step.title" :problem-id="problem.id" />
          <LessonText v-if="step.body" :text="step.body" :problem-id="problem.id" />
          <fieldset v-if="step.choices.length">
            <legend>Choose an answer</legend>
            <label v-for="(choice, index) in step.choices" :key="index" class="choice">
              <input v-model="drafts[step.id]" type="radio" :name="step.id" :value="choice">
              <LessonText :text="choice" :problem-id="problem.id" />
            </label>
          </fieldset>
          <template v-else-if="step.type === 'TextBox'">
            <label>Answer <input v-model="drafts[step.id]" autocomplete="off" maxlength="200"></label>
          </template>
          <button v-if="step.gradable" :disabled="busy || !drafts[step.id]?.trim()" type="submit">Submit</button>
          <p v-if="results[step.id]" role="status">{{ results[step.id].correct ? 'Correct' : 'Incorrect. Try again.' }}</p>
          <p v-else-if="lesson.progress.solved_steps[problem.id]?.includes(step.id)">Previously solved</p>
        </form>
        <p v-if="problem.source || problem.license" class="attribution">
          {{ problem.source }} {{ problem.license }}
        </p>
      </details>
      <button
        v-if="!browseProblems && lesson.progress.next_problem_id && activeProblem !== lesson.progress.next_problem_id"
        :disabled="busy" @click="activeProblem = lesson.progress.next_problem_id"
      >Next problem</button>
    </section>
  </main>
</template>

<style>
:root { font-family: system-ui, sans-serif; color: #172f2c; background: #f3f6f3; }
body { margin: 0; }
main { max-width: 46rem; margin: auto; padding: 2rem 1rem; }
header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 2rem; }
header a { color: #15574b; font-weight: 700; }
main > form, section { background: white; padding: 1.5rem; border: 1px solid #d5e0dc; border-radius: .75rem; }
main > form { max-width: 24rem; display: grid; gap: 1rem; }
h1 { margin: 0; }
label { display: grid; gap: .35rem; }
input, button { font: inherit; padding: .55rem .7rem; border-radius: .35rem; }
input { border: 1px solid #6c837b; }
button { justify-self: start; color: white; background: #15574b; border: 1px solid #15574b; cursor: pointer; }
button:disabled { opacity: .6; cursor: default; }
[role="alert"] { color: #922b24; }
details { border-top: 1px solid #d5e0dc; padding: .8rem 0; }
summary { cursor: pointer; font-weight: 600; }
.lesson-text img { max-width: 100%; }
.attribution { font-size: .85rem; overflow-wrap: anywhere; }
.choice { display: flex; align-items: baseline; gap: .5rem; }
.choice p { margin: .25rem 0; }
details form { display: grid; gap: .5rem; margin-bottom: 1rem; }
details form > p { margin: 0; }
</style>
