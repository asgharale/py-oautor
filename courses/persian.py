"""Persian display text for OpenStax Elementary Algebra, Chapter 1."""

import json
import re
from pathlib import Path


LESSON = "2WuEiR1X-8H3f-DqjgOgrf33"
ALGEBRA = "17CoNZBN-iKJD-YpdZ9bs8xo"
DECIMALS = "2Xyy7QpH-lOvA-py5OcezvGU"
INTEGER_SUMS = "6siD7ik3-0lAc-rwdanLYlXa"
INTEGER_PRODUCTS = "2GoS6HmE-dEVW-1vxKBbwCK9"
FRACTIONS = "1H29tWbh-5NKz-yBTpVu0TnO"
FRACTION_SUMS = "477PXYL8-p1dP-Hcos0AA2IN"
REAL_NUMBERS = "18WoUnXv-sWJg-uBf30vAPT6"
PROPERTIES = "1p2KB2qL-6C8L-C2Wa7vlKRR"
MEASUREMENT = "1XTZ1dsX-ho0Z-eeXIxkRnTO"
LESSONS = {
    "5nxOGZ9h-2yZb-KSTsotxakA": {"title": "درس ۲٫۵", "topics": "حل معادله با کسر و اعشار"},
    "1PJcREVf-IC8G-zCXoxW6LcS": {"title": "درس ۲٫۶", "topics": "حل فرمول برای متغیر مشخص"},
    "7la5GIVi-ErPo-K60rOgYsp0": {"title": "درس ۲٫۷", "topics": "حل نامعادلهٔ خطی"},
    "6jPCR6HX-7RuW-YGHxAzCYho": {"title": "درس ۲٫۱", "topics": "حل معادله با جمع و تفریق دو طرف"},
    "1s7ctXbB-uX8a-sDviinLAZR": {"title": "درس ۲٫۲", "topics": "حل معادله با ضرب و تقسیم دو طرف"},
    "0roMaen1-dCkD-WT1x97oJZy": {"title": "درس ۲٫۳", "topics": "معادله با متغیر و عدد ثابت در دو طرف"},
    "2CMAzg8P-w62Z-aW0CCTJBfy": {"title": "درس ۲٫۴", "topics": "روش کلی حل معادلهٔ خطی"},
    LESSON: {"title": "درس ۱٫۱", "topics": "آشنایی با اعداد طبیعی"},
    ALGEBRA: {"title": "درس ۱٫۲", "topics": "زبان جبر"},
    INTEGER_SUMS: {"title": "درس ۱٫۳", "topics": "جمع و تفریق اعداد صحیح"},
    INTEGER_PRODUCTS: {"title": "درس ۱٫۴", "topics": "ضرب و تقسیم اعداد صحیح"},
    FRACTIONS: {"title": "درس ۱٫۵", "topics": "درک و ساده‌سازی کسرها"},
    FRACTION_SUMS: {"title": "درس ۱٫۶", "topics": "جمع و تفریق کسرها"},
    DECIMALS: {"title": "درس ۱٫۷", "topics": "اعداد اعشاری"},
    REAL_NUMBERS: {"title": "درس ۱٫۸", "topics": "اعداد حقیقی"},
    PROPERTIES: {"title": "درس ۱٫۹", "topics": "ویژگی‌های اعداد حقیقی"},
    MEASUREMENT: {"title": "درس ۱٫۱۰", "topics": "دستگاه‌های اندازه‌گیری"},
}
INTRO = {
    "5nxOGZ9h-2yZb-KSTsotxakA": "با ضرب دو طرف در کوچک‌ترین مخرج مشترک یا توانی از ۱۰، معادله‌های کسری و اعشاری را ساده می‌کنیم.",
    "1PJcREVf-IC8G-zCXoxW6LcS": "متغیر خواسته‌شده را در فرمول تنها می‌گذاریم و فرمول‌ها را در مسئله‌های مسافت، مساحت و سود ساده به کار می‌بریم.",
    "7la5GIVi-ErPo-K60rOgYsp0": "نامعادله‌ها را حل می‌کنیم، تغییر جهت علامت را هنگام ضرب یا تقسیم بر عدد منفی بررسی می‌کنیم و جواب را به صورت بازه می‌نویسیم.",
    "6jPCR6HX-7RuW-YGHxAzCYho": "با افزودن یا کم‌کردن مقدار یکسان از هر دو طرف، معادله را حل می‌کنیم و جواب را با جایگذاری بررسی می‌کنیم.",
    "1s7ctXbB-uX8a-sDviinLAZR": "از ضرب و تقسیم دو طرف برای تنها گذاشتن متغیر استفاده می‌کنیم و مسئله‌های ساده را به معادله تبدیل می‌کنیم.",
    "0roMaen1-dCkD-WT1x97oJZy": "جمله‌های متغیر را در یک طرف و عددهای ثابت را در طرف دیگر جمع می‌کنیم.",
    "2CMAzg8P-w62Z-aW0CCTJBfy": "پرانتزها را باز می‌کنیم، جمله‌های هم‌نوع را ساده می‌کنیم و معادله را به صورت شرطی، همانی یا تناقض تشخیص می‌دهیم.",
    INTEGER_SUMS: "در این درس با محور اعداد، قرینه و قدر مطلق آشنا می‌شویم و جمع و تفریق اعداد صحیح را تمرین می‌کنیم.",
    INTEGER_PRODUCTS: "علامت حاصل ضرب و تقسیم اعداد صحیح را مشخص می‌کنیم و عبارت‌های چندمرحله‌ای را حل می‌کنیم.",
    FRACTIONS: "صورت و مخرج کسر را بررسی می‌کنیم و ساده‌سازی، ضرب و تقسیم کسرها را یاد می‌گیریم.",
    FRACTION_SUMS: "در این درس با یافتن مخرج مشترک، جمع و تفریق کسرها را تمرین می‌کنیم.",
    REAL_NUMBERS: "در این درس جذر، اعداد گویا و گنگ و مقایسهٔ اعداد حقیقی را بررسی می‌کنیم.",
    PROPERTIES: "در این درس از خاصیت جابه‌جایی، شرکت‌پذیری و توزیع‌پذیری برای ساده کردن عبارت‌ها استفاده می‌کنیم.",
    MEASUREMENT: "در این درس واحدهای طول، زمان، جرم، حجم و دما را به یکدیگر تبدیل می‌کنیم.",
    LESSON: "در درس آشنایی با اعداد طبیعی، ارزش مکانی رقم‌ها، گرد کردن، بخش‌پذیری، تجزیه به عامل‌های اول و کوچک‌ترین مضرب مشترک را تمرین می‌کنیم.",
    ALGEBRA: "در درس زبان جبر، جایگذاری متغیرها، تشخیص ضریب و جمله‌های متشابه، ترتیب عملیات و تفاوت عبارت و معادله را تمرین می‌کنیم.",
    DECIMALS: "در این درس خواندن و نوشتن اعداد اعشاری، گرد کردن، جمع و ضرب، و تبدیل درصد به عدد اعشاری و برعکس را تمرین می‌کنیم.",
}
TRANSLATIONS = json.loads(Path(__file__).with_name("lesson_fa.json").read_text(encoding="utf-8"))
TRANSLATIONS.update(json.loads(Path(__file__).with_name("chapter_one_fa.json").read_text(encoding="utf-8")))
TRANSLATIONS.update(json.loads(Path(__file__).with_name("chapter_two_fa.json").read_text(encoding="utf-8")))
TRANSLATIONS.update(json.loads(Path(__file__).with_name("chapter_two_batch_two_fa.json").read_text(encoding="utf-8")))
PREFIX = "a53b893whole"
DIGITS = str.maketrans("0123456789,", "۰۱۲۳۴۵۶۷۸۹٬")
CHOICES = {
    "yes": "بله", "no": "خیر", "tenth": "دهم", "hundredths": "صدم",
    "thousandths": "هزارم", "$$ten-thousandths$$": "ده‌هزارم",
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


DIVISIBILITY_RULES = {
    "2": "اگر رقم یکان ۰، ۲، ۴، ۶ یا ۸ باشد، عدد بر ۲ بخش‌پذیر است.",
    "3": "اگر مجموع رقم‌ها بر ۳ بخش‌پذیر باشد، خود عدد هم بر ۳ بخش‌پذیر است.",
    "5": "اگر رقم یکان ۰ یا ۵ باشد، عدد بر ۵ بخش‌پذیر است.",
    "6": "عدد زمانی بر ۶ بخش‌پذیر است که هم بر ۲ و هم بر ۳ بخش‌پذیر باشد.",
    "10": "اگر رقم یکان ۰ باشد، عدد بر ۱۰ بخش‌پذیر است.",
}
STATIC_HELP = {
    "Prime Number Factors": ("عامل اول", "اگر یک عامل عدد اول باشد، دیگر به عامل‌های بزرگ‌تر از یک تجزیه نمی‌شود و عامل اول عدد به شمار می‌آید."),
    "Proceeding With a Factor that is Not Prime": ("ادامهٔ تجزیه", "هر عاملی را که اول نیست به دو عامل دیگر تجزیه کنید."),
    "Final Step": ("گام پایانی", "عدد مرکب را به صورت حاصل‌ضرب همهٔ عامل‌های اول بنویسید."),
    "Finding the Least Common Multiple By Comparing the Lists": (
        "مقایسهٔ فهرست مضرب‌ها", "کوچک‌ترین عددی که در هر دو فهرست دیده می‌شود، کوچک‌ترین مضرب مشترک است.",
    ),
    "Commas": ("جداکننده‌های عدد", "هر ویرگول در صورت نوشتاری مرز یک گروه از رقم‌ها را نشان می‌دهد. رقم‌های هر گروه را جداگانه بنویسید."),
    "Sum": ("مجموع رقم‌ها", "مجموع رقم‌های عدد چقدر است؟"),
    "Question": ("بخش‌پذیری هم‌زمان", "آیا عدد هم بر ۲ و هم بر ۳ بخش‌پذیر است؟"),
}
FIGURE_HELP = {
    "Writing Each Number as a Product of Primes": ("تجزیهٔ هر عدد به عامل‌های اول", "اول"),
    "Listing the Primes of Each Number": ("فهرست عامل‌های اول هر عدد", "دوم"),
    "Bringing Down the Number From Each Column": ("برداشتن عدد از هر ستون", "سوم"),
    "Multiplying the Factors": ("ضرب عامل‌ها", "چهارم"),
}


def lesson_labels(lesson):
    labels = LESSONS.get(lesson.source_id, {})
    return {
        "title": lesson.persian_title or labels.get("title", lesson.title),
        "topics": lesson.persian_topics or labels.get("topics", lesson.topics),
    }


def display_help(hint):
    if hint.get("edited_text"):
        return hint.get("title", "راهنمایی"), hint["text"]
    if entry := TRANSLATIONS.get(hint["id"]):
        return entry["title"], entry["text"]
    hint_id, title, source = hint["id"], hint.get("title", ""), hint.get("text", "")
    if hint_id in HELP:
        return HELP[hint_id]
    if title in STATIC_HELP:
        return STATIC_HELP[title]
    plain = source.replace("$$", "")
    numbers = re.findall(r"\d+(?:,\d{3})*", plain)
    localized = [number.translate(DIGITS) for number in numbers]
    place_match = re.search(r"\b(ten thousands?|thousands|hundreds)\b", plain)
    if title in ("Locate", "Value", "Next Value", "Rule") and place_match:
        place = {
            "hundreds": "صدگان", "thousands": "هزارگان",
            "ten thousand": "ده‌هزارگان", "ten thousands": "ده‌هزارگان",
        }[place_match[1]]
        if title == "Locate":
            return "ارزش مکانی", f"رقم {place} را در عدد پیدا کنید."
        if title == "Value":
            return "رقم مورد نظر", f"در جایگاه {place} چه رقمی قرار دارد؟"
        if title == "Next Value":
            return "رقم بعدی", f"به رقم سمت راست {place} نگاه کنید."
        return "قاعدهٔ گرد کردن", (
            f"اگر رقم سمت راست {place}، ۵ یا بیشتر باشد، یک واحد به رقم {place} اضافه کنید. "
            f"اگر کمتر از ۵ باشد، رقم {place} را همان‌طور نگه دارید. "
            f"در هر دو حالت، رقم‌های سمت راست {place} را صفر کنید."
        )
    if title == "Rule":
        divisor = re.search(r"divisible by (\d+)", plain)
        if divisor and divisor[1] in DIVISIBILITY_RULES:
            return "قاعدهٔ بخش‌پذیری", DIVISIBILITY_RULES[divisor[1]]
    if title == "Divisibility" and len(localized) == 2:
        return "بررسی بخش‌پذیری", f"با توجه به راهنمایی بالا، آیا {localized[0]} بر {localized[1]} بخش‌پذیر است؟"
    if title in ("Verifying if a Factor is Prime", "Finding Two Factors Whose Product is the Given Number"):
        if re.match(r"Is \d+ prime", plain) and localized:
            return "بررسی اول بودن عامل", f"آیا {localized[0]} عدد اول است؟"
        if plain.startswith("Are both ") and len(localized) == 2:
            return "بررسی اول بودن عامل‌ها", f"آیا هر دو عدد {localized[0]} و {localized[1]} اول هستند؟"
        if len(localized) >= 3 and plain.startswith("Are "):
            return "یافتن دو عامل", f"آیا {localized[0]} و {localized[1]} عامل‌های {localized[2]} هستند؟"
        if plain.startswith("The first step"):
            return "یافتن دو عامل", "در گام اول، دو عامل پیدا کنید که حاصل‌ضربشان برابر عدد داده‌شده باشد."
    if title.startswith("Listing Multiples of ") and len(localized) >= 2:
        return "فهرست کردن مضرب‌ها", f"ابتدا مضرب‌های {localized[0]} و {localized[1]} را بنویسید."
    if title.startswith("Multiples of ") and len(localized) >= 2:
        values = "، ".join(localized[1:])
        return "مضرب‌ها", f"مضرب‌های {localized[0]} عبارت‌اند از {values} و به همین ترتیب."
    if title == "Smallest Number on Both Lists" and localized:
        return "کوچک‌ترین عدد مشترک", f"{localized[0]} کوچک‌ترین عددی است که در هر دو فهرست دیده می‌شود."
    if title in FIGURE_HELP:
        figure = re.search(r"##figure[1-4]\.gif##", source)
        if figure:
            label, ordinal = FIGURE_HELP[title]
            note = " مثال شکل عددهای متفاوتی دارد. در تمرین از عددهای خود سؤال استفاده کنید." if "different numbers" in source else ""
            return label, f"برای گام {ordinal} به شکل نگاه کنید.{note}\n\n{figure[0]}"
    if title == "Carrying" and len(localized) > 1:
        result = f" عدد حاصل {localized[-1]} است." if "," in numbers[-1] else ""
        return "انتقال رقم", f"با افزودن ۱ به ۹، عدد ۱۰ به‌دست می‌آید. ۹ را با صفر جایگزین کنید و ۱ را به جایگاه سمت چپ منتقل کنید.{result}"
    if title == "Answer":
        equations = re.findall(r"\$\$([^$]*\\times[^$]*)\$\$", source)
        if equations:
            return "پاسخ", "تجزیه به عامل‌های اول به صورت زیر است.\n\n$$" + equations[0] + "$$"
    if title == "Focusing on the Digits" and localized:
        detail = f" برای بررسی رقم {localized[0]}، جایگاه‌های بزرگ‌تر را کنار بگذارید." if len(localized) > 1 else ""
        return "تمرکز بر رقم‌ها", f"بخش {localized[-1]} را در نظر بگیرید.{detail}"
    if title == "Thinking" and localized:
        place = re.search(r"in the ([a-z ]+) place", plain)
        if place and place[1] in CHOICES:
            return "ارزش مکانی", f"رقم {localized[0]} در جایگاه {CHOICES[place[1]]} قرار دارد."
    if title == "Rewriting the Number" and localized:
        if "can be rewritten as" in plain:
            expression = "".join(plain.split("can be rewritten as", 1)[1].strip().rstrip(".").split())
            if re.fullmatch(r"[\d,+]+", expression):
                return "صورت گستردهٔ عدد", (
                    f"عدد {localized[0]} را به این صورت می‌نویسیم.\n\n"
                    + "$$" + expression.replace(",", r"{,}") + "$$"
                )
        units = CHOICES | {
            "trillion": "تریلیون", "billion": "میلیارد", "million": "میلیون", "thousand": "هزار",
            "hundred": "صدگان", "ten": "دهگان",
        }
        parts = re.findall(r"(\d+)\s*([a-z ]*)", plain.split("becomes", 1)[-1])
        if plain.startswith(("This is the same thing as", "There needs to be three digits")) and all(
            not unit.strip() or unit.strip() in units for _, unit in parts
        ):
            terms = [f"{number.translate(DIGITS)} {units.get(unit.strip(), '')}".strip() for number, unit in parts]
            return "بازنویسی عدد", "عدد از این بخش‌ها تشکیل می‌شود: " + "، ".join(terms) + "."
    return None


def display_problem(problem):
    if problem.get("edited_text"):
        return problem.get("title", ""), problem.get("body", "")
    if entry := TRANSLATIONS.get(problem["id"]):
        return entry["title"], entry["body"]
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
    if entry := TRANSLATIONS.get(step["id"]):
        title = step.get("stepTitle", "") if step.get("edited_text") else entry["title"]
        labels = (step.get("choices") or []) if step.get("edited_choices") else entry["choices"]
        return title, labels
    match = re.fullmatch(PREFIX + r"(\d+)([a-z])", step["id"])
    title = step.get("stepTitle", "")
    labels = [display_choice(choice) for choice in step.get("choices") or []]
    if not match:
        return title, labels
    number, index = int(match[1]), ord(match[2]) - ord("a")
    if number in WORDS and not step.get("edited_choices"):
        labels = WORDS[number]
    if step.get("edited_text"):
        return title, labels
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
        title = title.translate(DIGITS)
    elif number in TO_DIGITS:
        title = TO_DIGITS[number]
    return title, labels


def display_choice(choice):
    return CHOICES.get(choice, choice.translate(DIGITS) if re.fullmatch(r"[\d,]+", choice) else choice)
