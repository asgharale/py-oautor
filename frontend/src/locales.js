export const messages = {
  en: {
    skip: 'Skip to main content',
    signIn: 'Sign in', signOut: 'Sign out', username: 'Username', password: 'Password',
    connecting: 'Connecting…', loading: 'Loading…', retry: 'Retry',
    courses: 'Your courses', reloadCourses: 'Reload courses', noCourses: 'You’re not enrolled in any courses yet.',
    allCourses: 'All courses', noLessons: 'No lessons are available yet.', allLessons: 'All lessons',
    mastery: 'Lesson mastery', mastered: 'Lesson mastered.', exhausted: 'No more adaptive problems are available.',
    noProblems: 'No problems are available in this lesson yet.', variant: 'Try another variant',
    browse: 'Browse all problems', adaptive: 'Return to adaptive practice', next: 'Next problem',
    choose: 'Choose an answer', answer: 'Answer', submit: 'Submit',
    correct: 'Correct', incorrect: 'Incorrect. Try again.', solved: 'Previously solved',
    hints: 'Hints', hideHints: 'Hide hints', hint: 'Hint', scaffold: 'Guided step',
    helpCredit: 'Opening a hint before your first answer removes mastery credit for that step.',
    aiTutor: 'Persian AI tutor', closeTutor: 'Close AI tutor', aiHint: 'AI hint',
    aiQuestion: 'Ask about this step', aiSend: 'Send', aiWorking: 'The tutor is responding…', you: 'You:',
    aiPrivacy: 'Messages are saved in your tutor history and sent to the AI provider. Avoid personal information. AI help before your first answer affects mastery credit.',
    aiUnavailable: 'AI tutor is unavailable. You can still use the authored hints.',
    aiLimit: 'The AI tutor has reached its hourly request limit.', aiPending: 'The tutor is already answering.',
    listenIntro: 'Listen to the Persian lesson introduction', listenPrompt: 'Listen to the Persian question',
    listenHint: 'Listen to the Persian hint', loadingSpeech: 'Preparing audio…', speechUnavailable: 'The Persian audio could not be loaded.',
    figure: 'Problem figure', serverError: 'The server could not complete your request.',
    invalidCredentials: 'Invalid username or password.', missingCredentials: 'Enter a username and password.',
  },
  fa: {
    skip: 'رفتن به محتوای اصلی',
    signIn: 'ورود', signOut: 'خروج', username: 'نام کاربری', password: 'رمز عبور',
    connecting: 'در حال اتصال…', loading: 'در حال بارگذاری…', retry: 'تلاش دوباره',
    courses: 'دوره‌های من', reloadCourses: 'بارگذاری دوبارهٔ دوره‌ها', noCourses: 'هنوز در هیچ دوره‌ای ثبت‌نام نکرده‌اید.',
    allCourses: 'همهٔ دوره‌ها', noLessons: 'هنوز درسی برای این دوره در دسترس نیست.', allLessons: 'همهٔ درس‌ها',
    mastery: 'تسلط بر درس', mastered: 'به تسلط لازم در این درس رسیدید.', exhausted: 'تمرین تطبیقی دیگری در دسترس نیست.',
    noProblems: 'هنوز تمرینی برای این درس در دسترس نیست.', variant: 'تمرین با مقادیر تازه',
    browse: 'مشاهدهٔ همهٔ تمرین‌ها', adaptive: 'بازگشت به تمرین تطبیقی', next: 'تمرین بعدی',
    choose: 'یک پاسخ انتخاب کنید', answer: 'پاسخ', submit: 'ثبت پاسخ',
    correct: 'درست است', incorrect: 'نادرست است. دوباره تلاش کنید.', solved: 'قبلاً حل شده است',
    hints: 'راهنمایی‌ها', hideHints: 'پنهان کردن راهنمایی‌ها', hint: 'راهنمایی', scaffold: 'گام راهنما',
    helpCredit: 'اگر پیش از نخستین پاسخ راهنمایی را باز کنید، برای آن گام امتیاز تسلط نمی‌گیرید.',
    aiTutor: 'معلم فارسی هوش مصنوعی', closeTutor: 'بستن گفت‌وگو با معلم', aiHint: 'راهنمایی هوش مصنوعی',
    aiQuestion: 'دربارهٔ این گام بپرسید', aiSend: 'ارسال', aiWorking: 'معلم در حال پاسخ دادن است…', you: 'شما:',
    aiPrivacy: 'پیام‌ها در تاریخچهٔ گفت‌وگوی شما ذخیره و به ارائه‌دهندهٔ هوش مصنوعی ارسال می‌شوند. اطلاعات شخصی وارد نکنید. دریافت راهنمایی پیش از نخستین پاسخ بر امتیاز تسلط اثر می‌گذارد.',
    aiUnavailable: 'معلم هوش مصنوعی در دسترس نیست. همچنان می‌توانید از راهنمایی‌های درس استفاده کنید.',
    aiLimit: 'به سقف درخواست ساعتی معلم هوش مصنوعی رسیده‌اید.', aiPending: 'معلم هنوز در حال پاسخ دادن است.',
    listenIntro: 'شنیدن مقدمهٔ درس', listenPrompt: 'شنیدن صورت سؤال',
    listenHint: 'شنیدن راهنمایی', loadingSpeech: 'در حال آماده‌سازی صدا…', speechUnavailable: 'پخش صدای فارسی در دسترس نبود.',
    figure: 'تصویر تمرین', serverError: 'در انجام درخواست مشکلی پیش آمد.',
    invalidCredentials: 'نام کاربری یا رمز عبور نادرست است.', missingCredentials: 'نام کاربری و رمز عبور را وارد کنید.',
  },
}

export function localizeError(detail, locale) {
  const providerErrors = {
    'AI tutor is unavailable.': 'aiUnavailable',
    'AI tutor request limit reached.': 'aiLimit',
    'The tutor is already answering.': 'aiPending',
  }
  if (Object.hasOwn(providerErrors, detail)) return messages[locale][providerErrors[detail]]
  const key = Object.keys(messages.en).find(item => messages.en[item] === detail)
  return messages[locale][key ?? 'serverError']
}
