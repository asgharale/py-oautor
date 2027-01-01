"""Reusable grade-ten sequence bank. The order within each skill is intentional."""

import csv
import io
from fractions import Fraction

from .teaching import CSV_FIELDS, CSV_PHASE_ALIASES, DAILY_LIMIT


def sequence_csv():
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(CSV_FIELDS)
    phases = {code: label for label, code in CSV_PHASE_ALIASES.items()}
    digits = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")

    def add(skill, question, key, hint):
        writer.writerow([phases[phase], skill, question.translate(digits), key,
                         hint if phase == "practice" else "", "ریاضی"])

    for phase, indices in (("pre", [0, 1]), ("practice", range(2, 2 + 7 * DAILY_LIMIT)), ("post", [23, 24])):
        for i in indices:
            a = 2 * i + 3
            step = 2 + i % 6
            decreasing = i % 2 if phase == "practice" else i in (1, 24)
            first, last = a, a + 2 * step
            if decreasing:
                first, last = last, first
            if phase == "practice" and i % 3 == 1:
                add("اختلاف مشترک", f"در یک دنبالهٔ حسابی، جملهٔ اول {first} و جملهٔ سوم {last} است. اختلاف مشترک را پیدا کنید.",
                    (last - first) // 2, "از جملهٔ اول تا سوم دو گام داریم. تغییر کل را بر ۲ تقسیم کنید.")
            else:
                add("اختلاف مشترک", f"اختلاف مشترک دنبالهٔ حسابی {first}، {a + step}، {last} چند است؟",
                    (last - first) // 2, "از جملهٔ دوم، جملهٔ اول را کم کنید. به علامت جواب دقت کنید.")

            start = 3 * i + 4
            if phase == "practice" and i % 3 == 0:
                add("واسطهٔ حسابی", f"بین {start} و {start + 3 * step} دو واسطهٔ حسابی قرار می‌دهیم. واسطهٔ کوچک‌تر چند است؟",
                    start + step, "فاصلهٔ دو سر را بر ۳ تقسیم کنید. یک گام به عدد کوچک‌تر اضافه کنید.")
            elif phase == "practice" and i % 3 == 1:
                add("واسطهٔ حسابی", f"واسطهٔ حسابی بین {start} و عددی دیگر، {start + step} است. عدد دیگر چیست؟",
                    start + 2 * step, "دو برابر واسطه برابر مجموع دو عدد است.")
            else:
                add("واسطهٔ حسابی", f"واسطهٔ حسابی بین {start} و {start + 2 * step} چند است؟",
                    start + step, "دو سر دنباله را با هم جمع کنید و حاصل را بر ۲ تقسیم کنید.")

            r = 2 + i % 4
            first, middle, last = a, a * r, a * r * r
            if decreasing:
                first, last = last, first
            add("نسبت مشترک", f"نسبت مشترک دنبالهٔ هندسی {first}، {middle}، {last} چند است؟",
                Fraction(middle, first), "جملهٔ دوم را بر جملهٔ اول تقسیم کنید. برای نوشتن کسر از / استفاده کنید.")
    return output.getvalue().encode("utf-8-sig")
