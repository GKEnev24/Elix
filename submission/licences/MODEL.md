# AI модел и лицензи / AI model and licences

> Това е техническо резюме, а не правен съвет. / This is a technical summary, not legal advice. It was written from the official pages as read on 24 November 2026; the team should check them again before sending the submission, because the terms can change.

## 1. Какво използва Elix / What Elix uses

| Component | Role in Elix | Licence | Official source |
|---|---|---|---|
| **Gemma 3, 4B** (`gemma3:4b`), by Google | The language model behind journal analysis, the assistant chat, summaries and suggestions | **Gemma Terms of Use** (last modified 1 April 2026) and the **Gemma Prohibited Use Policy** (last modified 21 February 2024) | gemma.ai/resources/terms, gemma.ai/resources/prohibited-use (the old ai.google.dev/gemma/terms links redirect there) |
| **Ollama** | Local runtime that loads the model and answers on `http://localhost:11434` | **MIT License**, "Copyright (c) Ollama" | github.com/ollama/ollama/blob/main/LICENSE |

Two other models are installed on the development computer, **`qwen-local`** and **`llama3.2:3b`**. They were used only for comparison during development and are **not part of the product**: Elix's code, configuration and documentation name only `gemma3:4b`. Their licences were not reviewed for this submission.

### How the model is used

- The model runs **locally** on the computer that runs Elix. Entry text goes only to the local Ollama server, never to an outside service.
- The model weights are **not in the repository** and are **not shipped** with Elix. Whoever installs Elix downloads them separately, with Ollama's own command: `ollama pull gemma3:4b`. Ollama itself is also installed separately.
- Elix talks to Ollama over HTTP only. It does not include, modify or fine-tune the model; the prompts and the rules around the answers are Elix's own code.
- Every AI result is shown as a **possible interpretation, not a diagnosis** (see `submission/ai/AI_EVALUATION.md`).

## 2. What matters for a school competition

### Attribution

- **Gemma.** The Notice requirement applies when someone *distributes* Gemma: "All Distributions (other than through a Hosted Service) must be accompanied by a 'Notice' text file". The required text is: *"Gemma is provided under and subject to the Gemma Terms of Use found at gemma.ai/resources/terms"*. Elix does not distribute the weights, but naming the model and its terms is good practice and costs nothing, so the README, this file and the documentation include that sentence.
- **Ollama.** The MIT licence requires the copyright and permission notice "in all copies or substantial portions of the Software". Elix does not include Ollama, so nothing has to be copied. Ollama is still listed among the resources used.

### Use restrictions

- The Gemma Terms require that Gemma is not used against the **Prohibited Use Policy** or applicable law. Google "reserves the right to restrict (remotely or otherwise) usage" of Gemma it believes breaks the terms.
- Parts of the policy that touch this project:
  - no "illegal or unlicensed practice of any vocation or profession including … medical";
  - no "misleading claims of expertise or capability" in sensitive areas such as health;
  - no automated decisions in domains that affect well-being (for example healthcare);
  - no content that "facilitates, promotes, or encourages self harm".
- How Elix stays inside these limits:
  - it is presented as a self-observation tool, not as therapy, and every result is labelled a possible interpretation;
  - it refuses diagnosis questions with a fixed answer;
  - clinical words are blocked in the chat;
  - crisis messages get a fixed support text (116 111, 112) instead of a model answer;
  - the student can correct every analysis;
  - no decision about the student is made automatically.
- If Elix is opened to other people over the internet, the server becomes a service that makes Gemma's output available to them. The Gemma Terms then ask that users are bound by the same use restrictions. Elix's privacy summary therefore links to both the terms (https://gemma.ai/resources/terms) and the Prohibited Use Policy (https://gemma.ai/resources/prohibited-use). Keep those links visible wherever the student turns on the AI features.

### Redistribution

- Redistributing Gemma is allowed on conditions, under section 3.1:
  - pass on the use restrictions;
  - give recipients a copy of the terms;
  - mark any modified files;
  - include the Notice file.
- **Elix does not redistribute the weights**, so these conditions do not apply to the repository or the source archive. They would apply if the team ever packaged the model files with Elix, for example on a USB stick for the jury. Do not do that without adding the Notice file and a copy of the terms.
- Google "claims no rights in Outputs you generate using Gemma"; the outputs are the responsibility of the users and the operator.

### Compatibility with Elix's GNU GPL v3 licence

- Elix's source code is licensed under GPL v3. The Gemma Terms are **not** an open-source licence and are not GPL-compatible, so the model weights could not be shipped *as part of* a GPL-licensed work.
- In Elix the model is a **separate program's data**. The user downloads it with Ollama, and it runs in its own process that Elix reaches over a local HTTP API. Elix's code contains no part of the model, so in our understanding the GPL covers Elix's code and the Gemma Terms cover the model, side by side.
- Ollama's MIT licence is GPL-compatible.
- This reading is common for programs that call a separately installed model over an API, but it is an interpretation, not legal advice.

## 3. What to declare in the licence / resources declaration

| What | Wording to use |
|---|---|
| AI model | Gemma 3 4B (`gemma3:4b`), Google. Used under the Gemma Terms of Use (gemma.ai/resources/terms) and the Gemma Prohibited Use Policy (gemma.ai/resources/prohibited-use). Not included in the source code; downloaded separately with `ollama pull gemma3:4b`. |
| Notice | "Gemma is provided under and subject to the Gemma Terms of Use found at gemma.ai/resources/terms" |
| Runtime | Ollama, MIT License, Copyright (c) Ollama, github.com/ollama/ollama. Installed separately, not included. |
| How the AI is used | Runs locally; no entry text leaves the computer; answers are shown as possible interpretations, never as a diagnosis; crisis messages always get the fixed 116 111 / 112 support text. |
| Models not in the product | `qwen-local` and `llama3.2:3b` were tried during development only and are not used by Elix. |
| Outputs | The analyses, summaries and chat answers are generated at run time and are not part of the submitted code. |
