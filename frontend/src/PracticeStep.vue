<script setup>
import { computed, ref } from 'vue'
import { easierQuestion } from './practiceQuestions.js'

const props = defineProps({ problemId: String, locale: String })
const selected = ref(null)
const questions = [
  [[1, 2, 4, 5, 6, 7], 1,
    ['۴۷ را تا نزدیک‌ترین دهگان گرد کنید.', '۴۰', '۵۰', 'اگر یکان ۵ یا بیشتر باشد، دهگان را یک واحد بیشتر کنید.'],
    ['Round 47 to the nearest ten.', '40', '50', 'Round up when the ones digit is at least 5.']],
  [[3, 8, 9], 0,
    ['کدام عدد بر ۲ بخش‌پذیر است؟', '۱۴', '۱۵', 'به رقم یکان نگاه کنید. عدد باید زوج باشد.'],
    ['Which number is divisible by 2?', '14', '15', 'Look for an even last digit.']],
  [[10, 11, 14, 15, 16, 17], 1,
    ['تجزیهٔ ۱۲ به عامل‌های اول کدام است؟', '۳ × ۴', '۲ × ۲ × ۳', '۴ عدد اول نیست. آن را به دو عامل کوچک‌تر بشکنید.'],
    ['Which is the prime factorization of 12?', '3 × 4', '2 × 2 × 3', '4 is composite. Split it into two factors.']],
  [[12, 13, 18, 19, 20, 21], 0,
    ['کوچک‌ترین مضرب مشترک ۲ و ۳ چیست؟', '۶', '۱۲', 'مضرب‌های ۳ را از کوچک به بزرگ بنویسید و اولین عدد زوج را پیدا کنید.'],
    ['What is the least common multiple of 2 and 3?', '6', '12', 'Find the first even multiple of 3.']],
  [[22, 25, 26], 1,
    ['در عدد ۴۷۲، رقم ۷ در کدام جایگاه است؟', 'یکان', 'دهگان', 'از راست ابتدا یکان و سپس دهگان را بشمارید.'],
    ['In 472, what is the place of 7?', 'Ones', 'Tens', 'Count from the right, starting with ones, then tens.']],
  [[23, 27, 28], 0,
    ['عدد ۲۰۵ را چگونه می‌خوانیم؟', 'دویست و پنج', 'دویست و پنجاه', 'رقم دهگان صفر است.'],
    ['How do you read 205?', 'Two hundred five', 'Two hundred fifty', 'The tens digit is zero.']],
  [[24, 29, 30], 1,
    ['«سیصد و هفت» را با رقم بنویسید.', '۳۷۰', '۳۰۷', 'در جایگاه دهگان صفر بگذارید.'],
    ['Write three hundred seven in digits.', '370', '307', 'Put zero in the tens place.']],
]
const fa = computed(() => props.locale === 'fa')
const number = computed(() => Number(/(\d+)$/.exec(props.problemId)?.[1]))
const original = computed(() => /^a53b893whole\d+$/.test(props.problemId)
  ? questions.find(([ids]) => ids.includes(number.value)) : undefined)
const correctIndex = computed(() => original.value?.[1] ?? number.value % 2)
const labels = computed(() => {
  if (original.value) return original.value[fa.value ? 2 : 3]
  const localized = easierQuestion(props.problemId)?.[fa.value ? 1 : 2]
  if (!localized) return undefined
  const [prompt, correct, incorrect, hint] = localized
  return correctIndex.value === 0 ? localized : [prompt, incorrect, correct, hint]
})
const solved = computed(() => selected.value === correctIndex.value)
</script>

<template>
  <aside v-if="labels" class="practice">
    <strong>{{ fa ? 'تمرین ساده‌تر · بدون امتیاز' : 'Simpler practice · ungraded' }}</strong>
    <p>{{ labels[0] }}</p>
    <button v-for="(answer, i) in labels.slice(1, 3)" :key="i" type="button"
      :aria-pressed="selected === i" :disabled="solved" @click="selected = i">{{ answer }}</button>
    <p role="status" v-if="selected !== null">
      {{ solved ? (fa ? 'درست است! حالا سؤال اصلی را دوباره حل کنید.' : 'Correct! Retry the original question.') : labels[3] }}
    </p>
  </aside>
</template>

<style scoped>
.practice { background: var(--surface-soft); border: 1px solid var(--line); padding: 1rem; border-radius: .8rem; margin-block: .8rem; }
button { margin-inline-end: .5rem; }
button[aria-pressed=true] { border: 2px solid var(--ink); }
</style>
