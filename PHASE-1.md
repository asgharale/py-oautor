# OATutor reference baseline

The original checkout is at `D:\PROJ\OATutor\OATutor` (revision `66a4ed6d49`). The pinned curriculum revision is `08f78290f61aac08b008d8b3d9445b1d8ae3f188`.

## Verified tutoring behavior

The numbers below were produced by running the original JavaScript BKT implementation with initial mastery, transit, slip, and guess all set to 0.1. Compare mastery after each attempt in the Python port.

| Attempts in order | Mastery after each attempt |
| --- | --- |
| Correct, correct, correct | 0.55, 0.925, 0.9919642857142857 |
| Incorrect, correct | 0.11097560975609756, 0.5761627906976745 |
| Correct, incorrect, correct | 0.55, 0.20760869565217394, 0.731985294117647 |

The original default selection heuristic was exercised against four synthetic problems. A had mastery 0.15, B had 0.35, C had 0.95, and D had no mastery value. It selected A with none completed, B with A completed, and returned no item with both A and B completed. The default cutoff is 0.95 inclusive. In ties, the original uses random selection among equally ranked eligible items.

## Reference lesson capture

Use **OpenStax: Elementary Algebra, Lesson 1.1 — Introduction to Whole Numbers** for curriculum import and behavior comparisons. Its ID is `2WuEiR1X-8H3f-DqjgOgrf33` and the generated pool contains 30 problems explicitly assigned to it.

- Reference problem `a53b893whole1`, step `a53b893whole1a`, asks students to round 23,658 to the nearest hundred. The original grader accepted `23700` and rejected `23600`.
- The first authored hint is `a53b893whole1a-h1` (Locate). The first scaffold, `a53b893whole1a-h2` (Value), depends on that hint. The original grader accepted `6` and rejected `5` for the scaffold.
- The main step maps to `use_place_value_with_whole_numbers` in the separate skill model. Its default BKT parameters are all 0.1. Feeding an incorrect observation and then a correct observation directly into BKT gives 0.11097560975609756 and 0.5761627906976745.
- A ranking replay from default mastery found six tied initial candidates, with IDs ending in `whole22`, `whole25`, `whole26`, `whole3`, `whole8`, and `whole9`. In a controlled replay that sets the reference skill to 0.5761627906976745, marks the reference problem complete, and leaves other skills at their defaults, the tied candidates are `whole3`, `whole8`, and `whole9`. This is a ranking replay, independent of the browser session's attempt and help handling.

## Local verification

The original OATutor ran on port 3001. An ignored local Firebase configuration with a demo project ID and no API key let the app start without real Firebase credentials. The existing BKT unit test and four reference grading assertions passed.

### Browser walkthrough

1. Opened Lesson 1.1 and observed 11% lesson mastery on the first problem, **Finding Place Values**.
2. Opened the authored hints. The panel showed that using hints would award no mastery credit. Opening Hint 1 unlocked Hint 2, and opening Hint 2 unlocked Hint 3.
3. For digit 7 in 63,407,218, submitted **ten thousands** and saw “Incorrect Answer!” and a red X. Submitted **thousands** and saw “Correct Answer!”, a green checkmark, and the next step open. The displayed mastery stayed at 11% through that step.
4. Answered the remaining digits 0, 1, 6, and 3 with **ten thousands**, **tens**, **ten millions**, and **millions**. The display updated to 27%, 40%, and 42% and stayed at 42% after the final answer. **Next Problem** became enabled after all five steps had a checkmark.
5. Clicked **Next Problem** and reached **Divisibility Tests**, which asked whether 5,625 was divisible by several numbers. This was the next problem observed in this session. Selection among ties can vary.
6. Opened the rounding problem in the debug view and confirmed that opening **Locate** unlocked the **Value** scaffold and displayed a math input. Scaffold grading was verified through the original grader. Browser automation did not successfully enter the scaffold answer in MathLive.

Windows rejected four curriculum files whose paths contain a pipe character. The dev server used a working copy extracted from the pinned revision with those four files skipped. They affect problems `a89b247ds100-su19-final-Q6` and `aaac80bvis12`, outside the reference lesson. Git did not complete the submodule checkout, so its reported HEAD can differ from the extracted working files.
