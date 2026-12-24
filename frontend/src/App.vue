<script setup>
import { onMounted, ref } from 'vue'

const session = ref(null)
const username = ref('')
const password = ref('')
const courses = ref([])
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
    <section v-if="session?.username">
      <h1>Your courses</h1>
      <p v-if="busy" role="status">Loading…</p>
      <button v-else-if="error" @click="run(loadCourses)">Reload courses</button>
      <ul v-else-if="courses.length">
        <li v-for="course in courses" :key="course.slug">
          <h2>{{ course.title }}</h2>
          <p v-if="course.description">{{ course.description }}</p>
        </li>
      </ul>
      <p v-else>You’re not enrolled in any courses yet.</p>
    </section>
  </main>
</template>

<style>
:root { font-family: system-ui, sans-serif; color: #172f2c; background: #f3f6f3; }
body { margin: 0; }
main { max-width: 46rem; margin: auto; padding: 2rem 1rem; }
header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 2rem; }
header a { color: #15574b; font-weight: 700; }
form, section { background: white; padding: 1.5rem; border: 1px solid #d5e0dc; border-radius: .75rem; }
form { max-width: 24rem; display: grid; gap: 1rem; }
h1 { margin: 0; }
label { display: grid; gap: .35rem; }
input, button { font: inherit; padding: .55rem .7rem; border-radius: .35rem; }
input { border: 1px solid #6c837b; }
button { justify-self: start; color: white; background: #15574b; border: 1px solid #15574b; cursor: pointer; }
button:disabled { opacity: .6; cursor: default; }
[role="alert"] { color: #922b24; }
</style>
