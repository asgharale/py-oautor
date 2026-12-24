"""Persian display text for OpenStax Elementary Algebra, Lesson 1.1."""

import re


LESSON = "2WuEiR1X-8H3f-DqjgOgrf33"
PREFIX = "a53b893whole"
DIGITS = str.maketrans("0123456789,", "۰۱۲۳۴۵۶۷۸۹٬")
CHOICES = {
    "Yes": "بله", "No": "خیر", "ones": "یکان", "tens": "دهگان", "hundreds": "صدگان",
    "hundrend": "صدگان", "thousands": "هزارگان", "ten thousands": "ده‌هزارگان",
    "hundred thousands": "صدهزارگان", "millions": "میلیون", "ten millions": "ده‌میلیون",
    "hundred millions": "صدمیلیون", "billions": "میلیارد", "trillions": "تریلیون",
}
WORDS = {
    23: [
        "هشت تریلیون و صد و شصت‌وپنج میلیارد و چهارصد و سی‌ودو میلیون و نودوهشت هزار و هفتصد و ده",
        "هشت میلیارد و صد و شصت‌وپنج هزار و چهارصد و سی‌ودو صد و نودوهشت",
        "هشت کوینتیلیون و صد و شصت‌وپنج تریلیون و چهارصد و سی‌ودو میلیارد و نودوهشت میلیون و هفتصد و ده",
        "صد و شصت‌وپنج میلیارد و چهارصد و سی‌ودو میلیون و نودوهشت هزار و هفتصد و ده",
    ],
    27: [
        "هشت تریلیون و صد و شصت‌وهفت میلیارد و صد و بیست‌ونه میلیون و ششصد و سه هزار و شصت‌ویک",
        "نه تریلیون و دویست و پنجاه‌وهشت میلیارد و صد و سی‌وهفت میلیون و نهصد و چهار هزار و شصت‌ویک",
        "نه کوینتیلیون و صد و شصت‌وپنج تریلیون و چهارصد و سی‌ودو میلیارد و نودوهشت میلیون و هفتصد و ده",
        "سیصد و شصت‌وپنج میلیارد و چهارصد و سی‌ودو میلیون و نودوهشت هزار و هفتصد و ده",
    ],
    28: [
        "هفت تریلیون و دویست و سی‌وهشت میلیارد و نهصد و شصت‌ونه میلیون و هشتصد و پنج هزار و بیست‌ویک",
        "شش تریلیون و پانصد و بیست‌وهشت میلیارد و سیصد و بیست‌وسه میلیون و پانصد و سه هزار و پنجاه‌وشش",
        "سه کوینتیلیون و دویست و پنجاه‌ونه تریلیون و چهارصد و سی‌وچهار میلیارد و شصت‌ونه میلیون و دویست و پنج",
        "هفده تریلیون و هشتصد و شصت‌وچهار میلیارد و سیصد و بیست‌وپنج میلیون و ششصد و نوزده هزار و چهار",
    ],
}
TO_DIGITS = {
    24: "نه میلیارد و دویست و چهل‌وشش میلیون و هفتادوسه هزار و صد و هشتادونه",
    29: "دو میلیارد و چهارصد و شصت‌وشش میلیون و هفتصد و چهارده هزار و پنجاه‌ویک",
    30: "یازده میلیارد و نهصد و بیست‌ویک میلیون و هشتصد و سی هزار و صد و شش",
}
ROUND = {1: "23,658", 2: "103,978", 4: "17,852", 5: "468,751", 6: "206,981", 7: "784,951"}
DIVISIBLE = {3: "5,625", 8: "4,962", 9: "3,765"}
FACTOR = {10: 48, 11: 252, 14: 80, 15: 60, 16: 126, 17: 294}
MULTIPLES = {12: (15, 20), 13: (12, 18), 18: (9, 12), 19: (18, 24), 20: (9, 12), 21: (18, 24)}
PLACES = {22: "63,407,218", 25: "27,493,615", 26: "519,711,641,328"}
HELP = {
    "a53b893whole1a-h1": ("صدگان", "رقم صدگان عدد را پیدا کنید."),
    "a53b893whole1a-h2": ("رقم صدگان", "در جایگاه صدگان چه رقمی قرار دارد؟"),
    "a53b893whole1a-h3": ("رقم بعدی", "به رقم سمت راست صدگان، یعنی رقم دهگان، نگاه کنید."),
    "a53b893whole1a-h4": (
        "قاعدهٔ گرد کردن",
        "اگر رقم دهگان ۵ یا بیشتر باشد، یک واحد به رقم صدگان اضافه کنید. "
        "اگر کمتر از ۵ باشد، رقم صدگان را همان‌طور نگه دارید. در هر دو حالت، رقم‌های سمت راست صدگان را صفر کنید.",
    ),
}


def display_problem(problem):
    match = re.fullmatch(PREFIX + r"(\d+)", problem["id"])
    if not match:
        return problem.get("title", ""), problem.get("body", "")
    number = int(match[1])
    if number in ROUND:
        return "گرد کردن اعداد طبیعی", ""
    if number in DIVISIBLE:
        return "آزمون‌های بخش‌پذیری", ""
    if number in FACTOR:
        return "تجزیهٔ عدد مرکب به عامل‌های اول", ""
    if number in MULTIPLES:
        method = "نوشتن مضرب‌ها" if number in (12, 18, 19) else "تجزیه به عامل‌های اول"
        return f"کوچک‌ترین مضرب مشترک با روش {method}", f"کوچک‌ترین مضرب مشترک دو عدد را با روش {method} پیدا کنید."
    if number in PLACES:
        return "ارزش مکانی رقم‌ها", f"در عدد {PLACES[number].translate(DIGITS)}، ارزش مکانی هر یک از رقم‌های زیر را تعیین کنید."
    if number in WORDS:
        return "نوشتن عدد با حروف", "عدد زیر را با حروف بنویسید."
    if number in TO_DIGITS:
        return "نوشتن عدد با رقم", "عدد زیر را با رقم بنویسید."
    return problem.get("title", ""), problem.get("body", "")


def display_step(step):
    match = re.fullmatch(PREFIX + r"(\d+)([a-z])", step["id"])
    title = step.get("stepTitle", "")
    labels = [display_choice(choice) for choice in step.get("choices") or []]
    if not match:
        return title, labels
    number, index = int(match[1]), ord(match[2]) - ord("a")
    if number in ROUND:
        place = ("صدگان", "هزارگان", "ده‌هزارگان")[index]
        title = f"عدد {ROUND[number].translate(DIGITS)} را تا نزدیک‌ترین {place} گرد کنید."
    elif number in DIVISIBLE:
        divisor = str((2, 3, 5, 6, 10)[index]).translate(DIGITS)
        title = f"آیا {DIVISIBLE[number].translate(DIGITS)} بر {divisor} بخش‌پذیر است؟"
    elif number in FACTOR:
        title = f"عدد {str(FACTOR[number]).translate(DIGITS)} را به عامل‌های اول تجزیه کنید."
    elif number in MULTIPLES:
        left, right = (str(value).translate(DIGITS) for value in MULTIPLES[number])
        title = f"{left} و {right}"
    elif number in WORDS:
        title, labels = title.translate(DIGITS), WORDS[number]
    elif number in TO_DIGITS:
        title = TO_DIGITS[number]
    return title, labels


def display_choice(choice):
    return CHOICES.get(choice, choice.translate(DIGITS) if re.fullmatch(r"[\d,]+", choice) else choice)
