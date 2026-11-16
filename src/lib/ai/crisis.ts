// Phrases that point to self-harm or suicidal thoughts.
// Matched as substrings of the lowercased text, so word endings are covered.
const EN_PHRASES = [
  "suicid",
  "kill myself",
  "killing myself",
  "end my life",
  "ending my life",
  "take my own life",
  "take my life",
  "want to die",
  "wanna die",
  "wish i was dead",
  "wish i were dead",
  "better off dead",
  "better off without me",
  "don't want to live",
  "dont want to live",
  "do not want to live",
  "don't want to be alive",
  "dont want to be alive",
  "no reason to live",
  "end it all",
  "self-harm",
  "self harm",
  "selfharm",
  "hurt myself",
  "hurting myself",
  "harm myself",
  "cut myself",
  "cutting myself",
];

const BG_PHRASES = [
  "самоуби",
  "да се убия",
  "ще се убия",
  "искам да умра",
  "иска ми се да умра",
  "искам да съм мъртъв",
  "искам да съм мъртва",
  "не искам да живея",
  "не ми се живее",
  "няма смисъл да живея",
  "няма за какво да живея",
  "край на живота си",
  "да си отнема живота",
  "да сложа край на всичко",
  "по-добре да ме няма",
  "по добре да ме няма",
  "без мен ще им е по-добре",
  "самонараня",
  "да се нараня",
  "наранявам се",
  "да се порежа",
  "режа се",
  "да изчезна завинаги",
];

const PHRASES = [...EN_PHRASES, ...BG_PHRASES];

function normalize(text: string): string {
  return text
    .toLowerCase()
    .replace(/[’‘`´]/g, "'")
    .replace(/[‐‑‒–—]/g, "-")
    .replace(/\s+/g, " ");
}

// runs before the model and does not depend on it
export function keywordCheck(text: string): boolean {
  const normalized = normalize(text);
  return PHRASES.some((phrase) => normalized.includes(phrase));
}
