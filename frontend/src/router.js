import { createRouter, createWebHistory } from 'vue-router'
import App from './App.vue'

// Keep existing lesson and Canvas links at the root URL.
export const router = createRouter({
  history: createWebHistory(),
  routes: [{ path: '/', name: 'learn', component: App }],
  scrollBehavior(to, from, savedPosition) {
    if (to.hash === '#main-content') return { el: '#main-content' }
    return savedPosition ?? { top: 0 }
  },
})
