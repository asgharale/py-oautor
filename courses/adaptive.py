from math import prod

from .assessment import original_choice
from .models import Attempt


DEFAULT_PARAMETERS = {
    "probMastery": 0.1, "probTransit": 0.1, "probSlip": 0.1, "probGuess": 0.1,
}


def update_mastery(prior, correct, parameters):
    slip = parameters["probSlip"]
    guess = parameters["probGuess"]
    known = prior * ((1 - slip) if correct else slip)
    unknown = (1 - prior) * (guess if correct else (1 - guess))
    posterior = known / (known + unknown) if known + unknown else prior
    return posterior + (1 - posterior) * parameters["probTransit"]


def lesson_progress(student, lesson):
    problems = {
        problem["id"]: {step["id"]: step for step in problem.get("steps", []) if step.get("stepAnswer")}
        for problem in lesson.problems
    }
    mastery = {}
    observed = set()
    solved = {}
    current = None

    def parameters(skill):
        return DEFAULT_PARAMETERS | lesson.skill_parameters.get(skill, {})

    def probability(skill):
        return mastery.get(skill, parameters(skill)["probMastery"])

    attempts = Attempt.objects.filter(student=student, lesson=lesson).order_by("pk")
    for problem_id, step_id, correct, used_help in attempts.values_list(
        "problem_id", "step_id", "correct", "used_help",
    ):
        step = problems.get(problem_id, {}).get(step_id)
        if step is None:
            continue
        key = (problem_id, step_id)
        if key not in observed:
            for skill in dict.fromkeys(step.get("knowledgeComponents") or []):
                mastery[skill] = update_mastery(probability(skill), correct and not used_help, parameters(skill))
            observed.add(key)
        if correct:
            solved.setdefault(problem_id, set()).add(step_id)
        current = problem_id

    objectives = {skill: probability(skill) for skill in lesson.learning_objectives}
    threshold = next((
        value for value in lesson.learning_objectives.values()
        if type(value) in (float, int) and 0 < value <= 1
    ), 0.95)
    score = sum(objectives.values()) / len(objectives) if objectives else 0
    mastered = bool(objectives) and score >= threshold
    completed = {key for key, steps in solved.items() if steps == problems[key].keys()}
    ranks = {}
    for key, steps in problems.items():
        if key in completed or not steps:
            continue
        skills = [skill for step in steps.values() for skill in step.get("knowledgeComponents") or []]
        rank = prod(map(probability, skills)) if skills else 0
        if rank < threshold:
            ranks[key] = rank
    selected = None
    if not mastered:
        if current and current not in completed:
            selected = current
        elif ranks:
            best = min(ranks.values())
            tied = [key for key, rank in ranks.items() if rank == best]
            selected = tied[original_choice(f"{student.pk}:{lesson.pk}:{len(completed)}", len(tied))]
    return {
        "mastery": objectives,
        "mastery_percent": min(100, int(score / threshold * 100 + 0.5)),
        "status": "mastered" if mastered else "learning" if selected else "exhausted",
        "next_problem_id": selected,
        "solved_steps": {key: sorted(steps) for key, steps in solved.items()},
    }
