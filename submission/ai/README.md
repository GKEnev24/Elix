# Изкуственият интелект в Elix / AI in Elix

Как работи анализът, какви са ограниченията му и как пази учениците. / How the analysis works, its limits, and how it keeps students safe.

Files in this folder:

- `README.md`: this overview.
- `AI_EVALUATION.md`: the evaluation report, produced by `python scripts/ai_evaluation.py` (fake model client) and `python scripts/ai_evaluation.py --live` (real model).

The model's licence and terms are in `submission/licences/MODEL.md`.

## 1. Model and where it runs

- **Model:** Gemma 3, 4B (`gemma3:4b`) by Google, run by **Ollama** on the same computer as Elix (`http://localhost:11434`).
- **Privacy:** entry text, mood notes and chat messages are sent only to that local server. Nothing goes to an outside AI service, and the AI code never writes entry text to logs or error messages.
- **Consent:** the AI features run only after the student turns on AI consent in Settings. Turning it off also deletes the stored AI results.
- **Not shipped:** the model is not part of the source code; it is downloaded with `ollama pull gemma3:4b`.
- **Memory:** by default the model is unloaded after each request to free memory (`ELIX_AI_KEEP_ALIVE=0`). `ELIX_AI_KEEP_ALIVE=30m` keeps it loaded for faster answers.

## 2. What the AI does

| Feature | What happens | Model? |
|---|---|---|
| **Analysis** | Finds 1–4 emotions (intensity 1–5) from a fixed list of 14, 1–3 triggers from a fixed list, stress factors, topics, a 2–3 sentence reflection and 2–3 small suggestions. The mood score (−2 to +2) is computed in code from the emotions, never by the model. | yes |
| **Correcting the analysis** | The student can accept or change the emotions; their corrections become personal hints for later analyses (at most 3, only their own). | – |
| **Assistant chat** | A reflection partner: it asks what happened, repeats the student's own words, logs feelings with ratings (e.g. "stress 4/5") and asks whether the numbers fit. | yes |
| **Weekly / monthly summary, recommendations** | Counted in code from the entries, put into words by the model; stored and reused until the data changes. | yes |
| **Insights** ("on days with under 7 hours of sleep…") | Numbers come from the database queries and are inserted by code; the model may only reword around them. | optional |
| **Experiments** (e.g. a short walk after school) | Picked from a fixed, pre-written list that fits the student's patterns. | no |
| **Quick check-in suggestions** | Emotions suggested from words in the note. | no |
| **Crisis check** | Keyword check in Bulgarian and English on every analysed text, mood note and chat message. Each user can add warning phrases (always shown as a crisis) and safe phrases (cut out of the text before the check, so a joke like "ме бие на шах" does not show the help lines; every other crisis phrase in the same text is still found). A safe phrase that is only a crisis phrase, such as "ме бие", is refused. | no |

Pages never wait for the model. They show stored results, or a placeholder while the result is prepared in the background.

## 3. Safety

- **Crisis.**
  - The keyword check runs before and independently of the model. It covers wanting to die, suicide, self-harm, and someone hurting the student.
  - If it fires, or the model flags a crisis and a second, focused check confirms it, the student sees a calm support card instead of tips: "you are not alone", talk to an adult you trust, child helpline **116 111** (free, 24/7), emergency **112**.
  - The support text is fixed, never written by the model.
  - Anger, crying, breakups, fights and bad grades are treated as ordinary feelings, not as a crisis.
- **No diagnosis.**
  - Questions such as "Do I have depression?" always get the same fixed answer: Elix is a mood-tracking tool and only a specialist, such as the school psychologist or a doctor, can tell.
  - Clinical words (depression, disorder, trauma, symptom, therapy…) are blocked in chat answers; an answer containing one is rewritten.
- **Possible interpretation.**
  - Every AI result is labelled "Възможно тълкуване / Possible interpretation – a guess, not a diagnosis", and the student can correct it.
  - Every page footer says Elix is a tool for self-observation, not a psychologist.
- **Honest numbers.**
  - Insights and experiment results always state how many days they are based on, say that things "go together" rather than that one causes the other, and say "not enough data yet" below 4 days per group.
  - Numbers are inserted by code, never written by the model.
- **Robustness.**
  - Every model answer is validated against a schema; unknown emotion or trigger keys are dropped.
  - An invalid answer is retried once.
  - If the model is down or busy, the entry is still saved (and can be re-analysed later), and the other features show fixed texts. A request never crashes because of the model.
- **Load.** Only one model call runs at a time. Others wait up to 20 seconds and then get a "busy, try again" message in the student's language. The web routes also have per-user rate limits.
- **Input size.** Entries are shortened to 1000 characters for the model (start and end kept) and chat messages to 1000 characters. The crisis check always reads the full text.

## 4. Limits

- The model is small (about 4 billion parameters). Its reading of feelings is sometimes generic, it can miss subtext, and its Bulgarian occasionally assumes a male writer.
- The second crisis check errs on the side of caution: a breakup with crying is sometimes flagged and shows the support card instead of tips.
- The first answer after the model was unloaded takes about 20 seconds; later ones 3–6 seconds on a mid-range gaming GPU (8 GB).
- Some feelings have no key of their own (shame and guilt are recorded as "disappointment"); the student's own word is still used in the text.
- The AI never makes decisions about a student and is not a substitute for a trusted adult or a specialist.
