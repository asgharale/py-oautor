"""OpenStax exercise 26 uses 519,711,641,328. Also used by migration 0009."""

LESSON_ID = "2WuEiR1X-8H3f-DqjgOgrf33"
PROBLEM_ID = "a53b893whole26"
STEP_ID = PROBLEM_ID + "a"


def correct_place_value(problem):
    if problem.get("id") != PROBLEM_ID:
        return
    for step in problem.get("steps", []):
        if step["id"] == STEP_ID and step.get("stepAnswer") == ["trillions"]:
            step["stepAnswer"] = ["billions"]
        for hint in (step.get("hints") or {}).get("DefaultPathway", []):
            text = hint["text"]
            if step["id"] == STEP_ID:
                text = text.replace("trillions", "billions")
            # The original worked examples end in 327 instead of 328.
            text = text.replace(",327", ",328").replace("$$27$$", "$$28$$")
            text = text.replace("20+7", "20+8").replace("tens+7$$ ones", "tens+8$$ ones")
            hint["text"] = text
