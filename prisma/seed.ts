import "dotenv/config";
import { db } from "../src/lib/db";
import {
  computeMoodScore,
  type EmotionKey,
  type SuggestionType,
  type TriggerKey,
} from "../src/lib/emotions";

// same id as DEMO_USER_ID in src/lib/user.ts (not imported, that file needs Next)
const DEMO_USER_ID = "demo";
const DAYS = 42;

interface Template {
  locale: "bg" | "en";
  text: string;
  emotions: [EmotionKey, number][];
  triggers: TriggerKey[];
  reflection: string;
  suggestions: [SuggestionType, string][];
}

// midweek: school pressure
const SCHOOL: Template[] = [
  {
    locale: "bg",
    text: "Днес имахме контролно по математика и мисля, че го оплесках. Учих цяла вечер, а на третата задача просто блокирах. Сега ме е яд на себе си.",
    emotions: [["disappointment", 4], ["stress", 4], ["anger", 2]],
    triggers: ["school"],
    reflection: "Вложил си много труд и е нормално да си разочарован, когато резултатът не го показва. Едно контролно не казва колко можеш.",
    suggestions: [
      ["breathing", "Направи една минута бавно дишане, преди да мислиш пак за задачите."],
      ["planning", "Запиши кои две задачи те затрудниха и попитай за тях утре."],
    ],
  },
  {
    locale: "bg",
    text: "Утре имам тест по химия, а още не съм започнала да уча. Имам и домашно по български. Чувствам се все едно нищо няма да успея.",
    emotions: [["stress", 5], ["anxiety", 4]],
    triggers: ["school"],
    reflection: "Когато задачите се натрупат наведнъж, всичко изглежда невъзможно. Звучи като много за една вечер и е разбираемо да си напрегната.",
    suggestions: [
      ["planning", "Раздели вечерта на три блока по 25 минути и започни с най-краткото."],
      ["rest", "След всеки блок стани и се раздвижи за 5 минути."],
    ],
  },
  {
    locale: "en",
    text: "Got my physics grade back and it was way lower than I expected. Everyone else seemed fine with theirs. I keep replaying it in my head.",
    emotions: [["disappointment", 4], ["sadness", 3], ["stress", 3]],
    triggers: ["school", "self"],
    reflection: "A grade that surprises you can sting for a while, especially when you compare yourself to others. It says something about one test, not about you.",
    suggestions: [
      ["planning", "Look through the test and mark one topic to go over this week."],
      ["social", "Tell a friend how it went, chances are you are not the only one."],
    ],
  },
  {
    locale: "bg",
    text: "Изпитаха ме по история пред целия клас и се обърках още на първия въпрос. Сърцето ми биеше лудо. Не искам да ходя утре.",
    emotions: [["anxiety", 5], ["fear", 3], ["disappointment", 3]],
    triggers: ["school"],
    reflection: "Да говориш пред всички е трудно и тялото ти е реагирало на напрежението. Това се случва на много хора и минава.",
    suggestions: [
      ["breathing", "Опитай дишане 4-4-6 за една минута, когато усетиш пак стягане."],
      ["activity", "Разходи се 10 минути навън, за да се разсееш."],
    ],
  },
  {
    locale: "bg",
    text: "Три контролни тази седмица и проект по география за петък. Не знам откъде да започна. Главата ми е пълна.",
    emotions: [["stress", 5], ["tiredness", 3], ["confusion", 3]],
    triggers: ["school"],
    reflection: "Седмицата ти наистина е претоварена и е нормално да не знаеш откъде да хванеш. Не е нужно да решиш всичко наведнъж.",
    suggestions: [
      ["planning", "Напиши всичко на лист и избери само едно нещо за тази вечер."],
      ["rest", "Легни си навреме, отпочиналият ум учи по-бързо."],
    ],
  },
  {
    locale: "en",
    text: "We have a group presentation on Thursday and nobody in my group has done their part. I ended up doing most of it tonight. I am so annoyed.",
    emotions: [["anger", 4], ["stress", 4], ["tiredness", 3]],
    triggers: ["school", "friends"],
    reflection: "Carrying a group project alone is frustrating, and your anger makes sense. You cared about doing it well.",
    suggestions: [
      ["social", "Write a short, calm message to the group with who does what."],
      ["rest", "Stop for tonight and do something you enjoy for 15 minutes."],
    ],
  },
  {
    locale: "bg",
    text: "Учителката по английски ми направи забележка пред всички, че не внимавам. А аз просто не разбрах задачата. Цял ден ми е криво.",
    emotions: [["sadness", 3], ["anger", 3], ["stress", 3]],
    triggers: ["school"],
    reflection: "Неприятно е да те посочат пред класа, особено когато има недоразумение. Нормално е да ти тежи.",
    suggestions: [
      ["social", "Разкажи на близък човек какво стана, за да не го носиш сам."],
      ["breathing", "Поеми няколко дълбоки вдишвания и остави деня зад себе си."],
    ],
  },
  {
    locale: "en",
    text: "Math homework took three hours and I still don't get half of it. The test is on Thursday. I feel so behind.",
    emotions: [["stress", 4], ["anxiety", 4], ["confusion", 3]],
    triggers: ["school", "future"],
    reflection: "Spending hours and still feeling lost is discouraging. Being behind right now does not mean you will stay there.",
    suggestions: [
      ["planning", "Pick the one type of problem that shows up most and practise only that."],
      ["social", "Ask a classmate or the teacher to explain one step tomorrow."],
    ],
  },
];

// poor sleep -> low mood
const SLEEP: Template[] = [
  {
    locale: "bg",
    text: "Спах само четири часа, защото до късно бях на телефона. Цял ден съм като зомби и всичко ме дразни.",
    emotions: [["tiredness", 5], ["anger", 2], ["sadness", 2]],
    triggers: ["sleep"],
    reflection: "Когато не си спал, всичко изглежда по-тежко, отколкото е. Тялото ти просто иска почивка.",
    suggestions: [
      ["rest", "Остави телефона в другата стая половин час преди сън."],
      ["activity", "Излез за 10 минути на светло, това помага на ритъма ти."],
    ],
  },
  {
    locale: "en",
    text: "Couldn't fall asleep until 3 am, my head kept going over tomorrow's test. Today I could barely focus in class and felt low all day.",
    emotions: [["tiredness", 4], ["anxiety", 3], ["sadness", 3]],
    triggers: ["sleep", "school"],
    reflection: "A night of worrying leaves you drained, and a tired mind makes the day feel heavier. This is your body asking for rest, not a sign something is wrong with you.",
    suggestions: [
      ["breathing", "Try slow 4-4-6 breathing in bed for a minute tonight."],
      ["planning", "Write tomorrow's worries on paper before you lie down."],
    ],
  },
  {
    locale: "bg",
    text: "Пак се събудих посред нощ и не можах да заспя. На сутринта нямах сили за нищо и се скарах с мама за глупост.",
    emotions: [["tiredness", 4], ["sadness", 3], ["anger", 2]],
    triggers: ["sleep", "family"],
    reflection: "Недоспиването прави и малките неща трудни, включително разговорите вкъщи. Разбираемо е да си по-раздразнителен.",
    suggestions: [
      ["rest", "Легни 30 минути по-рано тази вечер."],
      ["social", "Кажи на мама, че си бил изморен, това често стига."],
    ],
  },
  {
    locale: "bg",
    text: "Учих до два през нощта и днес нищо не помня. Чувствам се празна и уморена. Май не си струваше.",
    emotions: [["tiredness", 5], ["disappointment", 3], ["sadness", 2]],
    triggers: ["sleep", "school"],
    reflection: "Искала си да се подготвиш добре, но умората е взела своето. Сънят също е част от ученето.",
    suggestions: [
      ["rest", "Подремни 20 минути следобед, не повече."],
      ["planning", "Утре спри ученето до 22:30 и виж как ще се чувстваш."],
    ],
  },
  {
    locale: "en",
    text: "Stayed up gaming way too late again. Woke up with a headache, skipped breakfast, and the whole day felt grey.",
    emotions: [["tiredness", 4], ["sadness", 3]],
    triggers: ["sleep", "health"],
    reflection: "Short sleep and no breakfast can make a whole day feel flat. It is a pattern you noticed yourself, which is a good start.",
    suggestions: [
      ["rest", "Set an alarm for when to stop playing, not only for waking up."],
      ["activity", "Drink a glass of water and eat something small now."],
    ],
  },
];

// weekends and good days
const GOOD: Template[] = [
  {
    locale: "bg",
    text: "Цял ден бяхме с приятели на плажа. Смяхме се много и изобщо не мислих за училище. Имах нужда от това.",
    emotions: [["joy", 5], ["calm", 3]],
    triggers: ["friends"],
    reflection: "Звучи като ден, който те е заредил. Времето с хора, с които ти е леко, наистина помага.",
    suggestions: [
      ["social", "Напиши на приятелите си, че ти е било хубаво."],
      ["planning", "Измисли кога пак можете да се видите."],
    ],
  },
  {
    locale: "bg",
    text: "Наспах се най-после! Закусихме всички заедно и после гледахме филм с брат ми. Спокоен и хубав ден.",
    emotions: [["calm", 4], ["joy", 3], ["gratitude", 3]],
    triggers: ["family"],
    reflection: "Добрият сън и спокойното време вкъщи са ти се отразили чудесно. Хубаво е, че го забелязваш.",
    suggestions: [
      ["rest", "Опитай да си легнеш по същото време и довечера."],
      ["activity", "Излез на кратка разходка, докато още е светло."],
    ],
  },
  {
    locale: "en",
    text: "Went hiking with my dad today. The view from the top was amazing and we talked about a lot of stuff. I feel light.",
    emotions: [["joy", 4], ["calm", 4], ["gratitude", 3]],
    triggers: ["family", "health"],
    reflection: "Time outside and a good talk can clear your head. It sounds like today gave you both.",
    suggestions: [
      ["social", "Tell your dad you enjoyed it, he will be glad to hear it."],
      ["activity", "Save one photo from today somewhere you will see it."],
    ],
  },
  {
    locale: "bg",
    text: "Имахме мач и вкарах два гола! Треньорът ме похвали пред отбора. Още съм развълнуван.",
    emotions: [["pride", 5], ["excitement", 4], ["joy", 4]],
    triggers: ["self", "friends"],
    reflection: "Заслужил си го с тренировките си и е страхотно, че се гордееш. Запомни това усещане.",
    suggestions: [
      ["social", "Сподели с някого у дома как мина мачът."],
      ["rest", "Разтегни се и пий вода, тялото ти работи здраво днес."],
    ],
  },
  {
    locale: "en",
    text: "Slept in, then met Ellie for hot chocolate. We laughed about the whole week. Sunday feels so much better than Wednesday.",
    emotions: [["joy", 4], ["calm", 3]],
    triggers: ["friends"],
    reflection: "Rest and a friend who gets you make a real difference. You noticed how different the weekend feels, and that is worth remembering.",
    suggestions: [
      ["planning", "Plan one small nice thing for the middle of next week."],
      ["social", "Thank Ellie for today."],
    ],
  },
  {
    locale: "bg",
    text: "Рисувах няколко часа и най-накрая завърших картината, която бях започнала преди месец. Много съм доволна от нея.",
    emotions: [["pride", 4], ["calm", 4], ["joy", 3]],
    triggers: ["self"],
    reflection: "Да завършиш нещо свое носи тихо удовлетворение. Личи, че рисуването те успокоява.",
    suggestions: [
      ["activity", "Отдели и утре 15 минути за рисуване."],
      ["social", "Покажи картината на човек, на когото имаш доверие."],
    ],
  },
  {
    locale: "bg",
    text: "Бяхме на гости при баба на село. Помагах ѝ в градината и ядохме баница. Беше тихо и много приятно.",
    emotions: [["gratitude", 4], ["calm", 4], ["joy", 3]],
    triggers: ["family"],
    reflection: "Простите неща с близки хора често носят най-много спокойствие. Хубаво е, че си го усетил.",
    suggestions: [
      ["social", "Обади се на баба през седмицата само за да я чуеш."],
      ["rest", "Запази това спокойствие с една тиха вечер без екрани."],
    ],
  },
  {
    locale: "en",
    text: "Movie night with friends at my place. Nothing special, just pizza and dumb jokes, but I haven't felt this relaxed in days.",
    emotions: [["joy", 4], ["calm", 4]],
    triggers: ["friends"],
    reflection: "Simple evenings like this can recharge you more than big plans. It is good that you let yourself enjoy it.",
    suggestions: [
      ["social", "Suggest making it a regular thing."],
      ["rest", "Go to bed while you still feel this calm."],
    ],
  },
];

// ordinary days: mondays, fridays and the rest
const MIXED: Template[] = [
  {
    locale: "bg",
    text: "Обикновен ден. Часовете минаха бързо, но следобеда не ми се правеше нищо. Не знам какво ми е.",
    emotions: [["confusion", 3], ["tiredness", 2]],
    triggers: ["self"],
    reflection: "Има дни, в които няма ясна причина за настроението, и това е напълно нормално. Не е нужно да го обясняваш.",
    suggestions: [
      ["activity", "Направи нещо малко и приятно за 10 минути, например музика."],
      ["rest", "Позволи си вечер без задачи."],
    ],
  },
  {
    locale: "bg",
    text: "Петък най-после! Последният час беше скучен, но после излязохме с класа. Радвам се, че седмицата свърши.",
    emotions: [["joy", 3], ["calm", 3], ["tiredness", 2]],
    triggers: ["friends", "school"],
    reflection: "Изкарал си тежка седмица и е заслужено да си отдъхнеш. Усещането за облекчение е хубаво.",
    suggestions: [
      ["rest", "Тази вечер не мисли за домашни."],
      ["planning", "Избери едно приятно нещо за уикенда."],
    ],
  },
  {
    locale: "en",
    text: "Monday again. Not terrible, just slow. I already dread the tests later this week.",
    emotions: [["tiredness", 3], ["anxiety", 3]],
    triggers: ["school"],
    reflection: "The start of the week can feel heavy when you already see what is coming. Worrying ahead is common, and it also means you care.",
    suggestions: [
      ["planning", "Write down the test dates and one small step for each."],
      ["breathing", "Take a minute of slow breathing before you start studying."],
    ],
  },
  {
    locale: "bg",
    text: "Скарах се с най-добрата си приятелка за нещо дребно и сега не си пишем. Чувствам се самотна.",
    emotions: [["sadness", 4], ["loneliness", 4]],
    triggers: ["friends"],
    reflection: "Кавгите с близък човек болят точно защото той е важен за теб. Тишината след тях е трудна.",
    suggestions: [
      ["social", "Напиши ѝ кратко съобщение, че ти липсва."],
      ["activity", "Разходи се малко, за да подредиш мислите си."],
    ],
  },
  {
    locale: "bg",
    text: "Всички говорят в кой университет ще кандидатстват, а аз нямам идея какво искам. Малко ме е страх.",
    emotions: [["anxiety", 3], ["confusion", 4], ["fear", 2]],
    triggers: ["future"],
    reflection: "Не си единственият, който още не знае, макар да изглежда така. Имаш време да откриеш какво ти харесва.",
    suggestions: [
      ["planning", "Запиши три неща, които ти е интересно да правиш."],
      ["social", "Попитай по-голям познат как е избрал той."],
    ],
  },
  {
    locale: "en",
    text: "Got a good grade on the essay I was worried about. Small thing, but it made the day better. Then practice was cancelled, which was a bit annoying.",
    emotions: [["pride", 3], ["joy", 3], ["disappointment", 2]],
    triggers: ["school"],
    reflection: "Your work on that essay paid off, and it is fine to enjoy it. A cancelled plan does not take that away.",
    suggestions: [
      ["social", "Share the good news with someone at home."],
      ["activity", "Do a short workout or walk instead of practice."],
    ],
  },
  {
    locale: "bg",
    text: "Родителите ми пак ме питаха за оценките на вечеря. Знам, че им пука, но ме напрягат още повече.",
    emotions: [["stress", 3], ["anger", 2], ["sadness", 2]],
    triggers: ["family", "school"],
    reflection: "Трудно е, когато грижата на близките звучи като натиск. И двете неща могат да са верни едновременно.",
    suggestions: [
      ["social", "Кажи им спокойно, че въпросите те притесняват."],
      ["breathing", "Преди разговора поеми няколко бавни вдишвания."],
    ],
  },
  {
    locale: "en",
    text: "Quiet day. Finished my homework early and read for an hour. Nothing happened and that was kind of nice.",
    emotions: [["calm", 4], ["gratitude", 2]],
    triggers: ["self", "school"],
    reflection: "Calm days are easy to overlook, but they matter. You gave yourself time and it worked.",
    suggestions: [
      ["rest", "Keep the evening slow and screen free for a bit."],
      ["planning", "Try finishing homework early once more this week."],
    ],
  },
];

// small deterministic generator, so every seed run gives the same demo data
function mulberry32(seed: number) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const rand = mulberry32(2026);

// hands out every template of a pool once before repeating any
function makeBag(pool: Template[]) {
  let left: Template[] = [];
  return () => {
    if (left.length === 0) left = [...pool].sort(() => rand() - 0.5);
    return left.pop()!;
  };
}

const next = {
  school: makeBag(SCHOOL),
  sleep: makeBag(SLEEP),
  good: makeBag(GOOD),
  mixed: makeBag(MIXED),
};

function pickFor(weekday: number): Template {
  const r = rand();
  // 0 = Sunday ... 6 = Saturday
  if (weekday === 0 || weekday === 6) return r < 0.85 ? next.good() : next.mixed();
  if (weekday >= 2 && weekday <= 4) {
    if (r < 0.65) return next.school();
    if (r < 0.88) return next.sleep();
    return next.mixed();
  }
  if (weekday === 5) return r < 0.55 ? next.mixed() : next.good();
  // monday
  if (r < 0.6) return next.mixed();
  return r < 0.85 ? next.school() : next.sleep();
}

function clampIntensity(n: number) {
  return Math.min(5, Math.max(1, n));
}

async function createEntry(template: Template, createdAt: Date) {
  const emotions = template.emotions.map(([key, intensity]) => ({
    key,
    // small variation so repeated templates do not look identical in charts
    intensity: clampIntensity(intensity + (rand() < 0.3 ? (rand() < 0.5 ? -1 : 1) : 0)),
  }));

  await db.entry.create({
    data: {
      userId: DEMO_USER_ID,
      text: template.text,
      locale: template.locale,
      createdAt,
      moodScore: computeMoodScore(emotions),
      reflection: template.reflection,
      suggestions: JSON.stringify(
        template.suggestions.map(([type, text]) => ({ type, text })),
      ),
      emotions: { create: emotions },
      triggers: { create: template.triggers.map((key) => ({ key })) },
    },
  });
}

async function main() {
  // start clean: entries go away with the user (cascade)
  await db.user.deleteMany({ where: { id: DEMO_USER_ID } });
  await db.user.create({ data: { id: DEMO_USER_ID } });

  const now = new Date();
  let count = 0;

  for (let daysAgo = DAYS - 1; daysAgo >= 0; daysAgo--) {
    // a few skipped days look more real, but keep the latest days filled
    if (daysAgo > 2 && rand() < 0.1) continue;

    const perDay = rand() < 0.2 ? 2 : 1;
    for (let i = 0; i < perDay; i++) {
      const at = new Date(now);
      at.setDate(at.getDate() - daysAgo);
      at.setHours(15 + Math.floor(rand() * 7), Math.floor(rand() * 60), 0, 0);
      if (at > now) at.setTime(now.getTime() - (i + 1) * 60 * 60 * 1000);

      await createEntry(pickFor(at.getDay()), at);
      count++;
    }
  }

  console.log(`Seeded demo user "${DEMO_USER_ID}" with ${count} entries.`);
}

main()
  .catch((err) => {
    console.error(err);
    process.exitCode = 1;
  })
  .finally(() => db.$disconnect());
