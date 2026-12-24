<script setup>
import { computed } from 'vue'
import MarkdownIt from 'markdown-it'
import texmath from 'markdown-it-texmath'
import katex from 'katex'
import DOMPurify from 'dompurify'
import 'katex/dist/katex.min.css'

const props = defineProps({
  text: { type: String, required: true },
  problemId: { type: String, required: true },
})
const markdown = new MarkdownIt({ html: false })
  .use(texmath, { engine: katex, delimiters: 'dollars', katexOptions: { trust: false } })
const html = computed(() => {
  const content = props.text.replaceAll(/##([\w.-]+\.(?:png|jpe?g|gif|webp|svg))##/gi, (_, filename) => {
    const problemId = encodeURIComponent(props.problemId)
    return `![Problem figure](/static/images/figures/oatutor/${problemId}/${encodeURIComponent(filename)})`
  })
  return DOMPurify.sanitize(markdown.render(content))
})
</script>

<template>
  <div class="lesson-text" v-html="html"></div>
</template>
