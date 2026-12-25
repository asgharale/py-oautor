import json
import re
from uuid import uuid4

from django import forms

from . import ai, persian
from .assessment import normalize
from .models import Course


class QuestionForm(forms.Form):
    title = forms.CharField(label="عنوان تمرین", max_length=200)
    body = forms.CharField(label="متن مشترک تمرین", required=False, max_length=1200, widget=forms.Textarea(attrs={"rows": 2}))
    prompt = forms.CharField(label="صورت سؤال", max_length=1200, widget=forms.Textarea(attrs={"rows": 3}))
    choices = forms.CharField(label="گزینه‌ها", required=False, max_length=1000,
                              help_text="هر گزینه در یک خط. برای سؤال تشریحی خالی بگذارید.",
                              widget=forms.Textarea(attrs={"rows": 3}))
    answers = forms.CharField(label="پاسخ‌های پذیرفتنی", max_length=800,
                              help_text="هر پاسخ حداکثر ۲۰۰ نویسه و در یک خط. در سؤال گزینه‌ای باید به یکی از گزینه‌ها اشاره کند.",
                              widget=forms.Textarea(attrs={"rows": 2}))
    grading = forms.ChoiceField(label="روش تصحیح", choices=(("arithmetic", "ریاضی و عبارت‌های هم‌ارز"), ("string", "تطبیق پاسخ")))
    hints = forms.CharField(label="راهنمایی‌ها", required=False, max_length=2100,
                            help_text="هر راهنمایی در یک خط. راهنمایی‌ها به ترتیب نمایش داده می‌شوند.",
                            widget=forms.Textarea(attrs={"rows": 3}))
    skills = forms.CharField(label="مهارت‌ها", required=False, max_length=500,
                             help_text="هر مهارت در یک خط. اگر خالی باشد، موضوع درس به عنوان مهارت ثبت می‌شود.",
                             widget=forms.Textarea(attrs={"rows": 2}))
    version = forms.CharField(required=False, widget=forms.HiddenInput)

    def clean(self):
        data = super().clean()
        for key, limit, length in (("choices", 8, 200), ("answers", 8, 200), ("hints", 12, 700), ("skills", 10, 100)):
            values = [value.strip() for value in data.get(key, "").splitlines() if value.strip()]
            if len(values) > limit or any(len(value) > length for value in values):
                self.add_error(key, f"حداکثر {limit} خط با حداکثر {length} نویسه در هر خط.")
            else:
                data[key] = values
        choices, answers = data.get("choices"), data.get("answers")
        if choices and answers:
            if len(choices) < 2 or len({normalize(c) for c in choices}) != len(choices):
                self.add_error("choices", "حداقل دو گزینهٔ متفاوت وارد کنید.")
            elif not set(answers) <= set(choices):
                self.add_error("answers", "متن پاسخ باید دقیقاً با متن گزینهٔ درست یکسان باشد.")
        return data


class GenerationForm(forms.Form):
    topic = forms.CharField(label="پایه و موضوع", max_length=300, widget=forms.TextInput(attrs={"placeholder": "ریاضی دهم، دنبالهٔ حسابی"}))
    count = forms.IntegerField(label="تعداد سؤال", min_value=1, max_value=8, initial=3)


class LessonBatchForm(GenerationForm):
    course = forms.ModelChoiceField(label="دوره", queryset=Course.objects.order_by("title"))
    lessons = forms.IntegerField(label="تعداد درس", min_value=1, max_value=4, initial=1)
    count = forms.IntegerField(label="تعداد سؤال در هر درس", min_value=1, max_value=8, initial=3)
    field_order = ("course", "topic", "lessons", "count")

    def clean(self):
        data = super().clean()
        if data.get("lessons", 0) * data.get("count", 0) > 12:
            self.add_error("count", "مجموع سؤال‌ها در یک درخواست حداکثر ۱۲ است.")
        return data


def generate_json(topic, counts, structure, budget):
    prompt = (
        "برای معلم ریاضی ایران تمرین فارسی بنویس. فقط یک آرایهٔ JSON معتبر بده. "
        + structure +
        "هر شیء دقیقاً این فیلدهای متنی را دارد: title, prompt, answers, hints, skills, explanation. "
        "برای هر سؤال، answers یک پاسخ دقیق، hints یک یا دو راهنمایی کوتاه بدون جواب، و skills نام مهارت است. "
        "راهنمایی‌ها با سطر جدید جدا شوند. explanation راه‌حل یک‌جمله‌ای معلم است. "
        "فرمول‌های نمایشی را در $ قرار بده و پاسخ را بدون واحد و با نماد ساده بنویس. "
        "سؤال‌ها کوتاه، متنوع و دارای یک جواب قطعی باشند."
    )
    result = ai.complete([
        {"role": "system", "content": prompt},
        {"role": "user", "content": json.dumps({"topic": topic, **counts}, ensure_ascii=False)},
    ], max_tokens=budget, timeout=23)
    result = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", result, flags=re.IGNORECASE)
    try:
        return json.loads(result)
    except ValueError as error:
        raise ai.ProviderUnavailable from error


def validate_drafts(drafts, count):
    required = {"title", "prompt", "answers", "hints", "skills", "explanation"}
    if not isinstance(drafts, list) or len(drafts) != count:
        raise ai.ProviderUnavailable
    for item in drafts:
        if not isinstance(item, dict) or set(item) != required or not all(isinstance(v, str) and v.strip() for v in item.values()):
            raise ai.ProviderUnavailable
        item.update(body="", choices="", grading="arithmetic")
        if len(item["explanation"]) > 2000 or not QuestionForm(item).is_valid():
            raise ai.ProviderUnavailable
    return drafts


def generate_questions(topic, count):
    drafts = generate_json(topic, {"count": count}, "هر عضو آرایه یک سؤال است. ", 400 * count)
    return validate_drafts(drafts, count)


def generate_lessons(topic, lessons, count):
    batch = generate_json(topic, {"lessons": lessons, "questions_per_lesson": count},
                          "هر عضو آرایه یک درس با کلیدهای title و questions است. "
                          "عنوان‌ها متفاوت باشند و questions آرایه‌ای از اشیای سؤال است. برای سؤال، ",
                          min(4800, 400 * count * lessons + 60 * lessons))
    if not isinstance(batch, list) or len(batch) != lessons:
        raise ai.ProviderUnavailable
    titles = set()
    for entry in batch:
        if (not isinstance(entry, dict) or set(entry) != {"title", "questions"}
                or not isinstance(entry["title"], str) or not 1 <= len(entry["title"].strip()) <= 200):
            raise ai.ProviderUnavailable
        title = entry["title"].strip()
        if title in titles:
            raise ai.ProviderUnavailable
        titles.add(title)
        entry["title"] = title
        entry["questions"] = validate_drafts(entry["questions"], count)
    return batch


def initial_question(problem, step):
    options = step.get("choices") or []
    title, body = persian.display_problem(problem)
    prompt, _ = persian.display_step(step)
    hints = step.get("hints", {}).get("DefaultPathway", [])
    return {
        "title": title or "تمرین", "body": body, "prompt": prompt or step.get("stepBody", ""),
        "choices": "\n".join(options), "answers": "\n".join(step.get("stepAnswer") or []),
        "grading": "string" if options or step.get("answerType") == "string" else "arithmetic",
        "hints": "\n".join((persian.display_help(h) or ("", h.get("text", "")))[1].replace("\n", " ")
                           for h in hints if h.get("type") != "scaffold"),
        "skills": "\n".join(step.get("knowledgeComponents") or []),
    }


def remove_unused_skills(lesson, candidates):
    used = {skill for problem in lesson.problems for step in problem.get("steps", [])
            for skill in step.get("knowledgeComponents") or []}
    for skill in set(candidates) - used:
        lesson.learning_objectives.pop(skill, None)


def edit_question(lesson, problem, step, form):
    data = form.cleaned_data
    changed = set(form.changed_data)
    if problem is None:
        identifier = "q-" + uuid4().hex
        step = {"id": identifier + "-1"}
        problem = {"id": identifier, "steps": [step]}
        lesson.problems.append(problem)
        changed = set(data)
    initial_path = step.get("hints", {}).get("DefaultPathway", [])
    if "hints" in changed and any(h.get("type") == "scaffold" for h in initial_path):
        plain = [h for h in initial_path if h.get("type") != "scaffold"]
        if len(plain) != len(data["hints"]):
            form.add_error("hints", "برای تمرین دارای گام راهنما، متن راهنما را می‌توانید تغییر دهید. تعداد و ترتیب باید حفظ شود.")
            return False
        for hint, value in zip(plain, data["hints"], strict=True):
            hint.update(text=value, edited_text=True)
    elif "hints" in changed:
        pathway = []
        for index, value in enumerate(data["hints"], 1):
            identifier = f"{step['id']}-hint-{index}"
            pathway.append({
                "id": identifier, "type": "hint", "title": "راهنمایی", "text": value,
                "dependencies": [pathway[-1]["id"]] if pathway else [], "edited_text": True,
            })
        step["hints"] = {"DefaultPathway": pathway}
    if changed & {"title", "body"}:
        problem.update(title=data["title"], body=data["body"], edited_text=True)
    if "prompt" in changed:
        step.update(stepTitle=data["prompt"], edited_text=True)
    if "choices" in changed:
        step.update(choices=data["choices"], edited_choices=True)
    if changed & {"answers", "grading", "choices"}:
        step.update(stepAnswer=data["answers"], answerType="string" if data["choices"] else data["grading"],
                    problemType="MultipleChoice" if data["choices"] else "TextBox")
    if "skills" in changed:
        previous_skills = step.get("knowledgeComponents") or []
        step["knowledgeComponents"] = data["skills"] or [(lesson.topics.strip() or lesson.title)[:100]]
        for skill in step["knowledgeComponents"]:
            lesson.learning_objectives.setdefault(skill, .95)
        remove_unused_skills(lesson, previous_skills)
    return True
