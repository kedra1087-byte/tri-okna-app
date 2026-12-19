/** Герои таверны. Новый персонаж — объект в этом списке, не новая страница. */

const QUESTION_ROLES = ["Суть вопроса", "Что делать", "К чему идёт"]

export const HEROES = [
  {
    id: "iris",
    name: "Ирис Вейл",
    short: "Ирис",
    gen: "Ирис",
    acc: "Ирис",
    title: "Хозяйка колоды",
    school: "Арканум",
    theme: "Ситуация",
    topic: null,
    line: "Слушает ситуацию — в отношениях, на работе или с деньгами — и кладёт карты: суть, что делать и к чему это идёт.",
    sizes: [
      { count: 1, name: "Быстрый ответ", gives: "Один ясный ответ без подробностей. Для простого вопроса, когда нужно понять направление.", roles: ["Ответ"] },
      { count: 3, name: "Суть, совет, итог", gives: "Разбор ситуации: в чём суть, что делать и к чему всё идёт.", roles: QUESTION_ROLES },
    ],
    defaultSize: 1,
    prompts: [
      "Как мне поступить?",
      "Что меня ждёт?",
      "Стоит ли соглашаться?",
      "Что сейчас важно увидеть?",
      "Почему ничего не складывается?",
    ],
    followPrompt: "Например: а что мне сделать завтра?",
    deckId: "dawn",
    spreadId: "question",
    locked: false,
    sku: null,
    price: null,
    portrait: "assets/iris.webp",
    table: "assets/table-dawn.webp",
    audio: { theme: "dawn", ambience: null, music: null, sfx: { card: null } },
  },
  {
    id: "cael",
    name: "Каэль Морн",
    short: "Каэль",
    gen: "Каэля",
    acc: "Каэля",
    title: "Хранитель знаков",
    school: "Золотая заря",
    theme: "Саморазвитие",
    topic: "s",
    line: "Оставляет карту вашего знака, называет ваш декан и кладёт две карты на вопрос.",
    sizes: [
      { count: 3, name: "Ваш знак и ответ", gives: "Первая карта — карта вашего знака зодиака, при ней Каэль называет ваш декан. Две другие отвечают на вопрос: что сейчас и куда это ведёт.", roles: null },
    ],
    defaultSize: 0,
    prompts: [
      "Куда мне идти дальше?",
      "В чём сейчас мой путь?",
      "Чему меня учит этот год?",
      "Что во мне просится наружу?",
      "Какой шаг сейчас мой?",
    ],
    followPrompt: "Например: а что мне сейчас держать в уме?",
    deckId: "decan",
    spreadId: "decan",
    locked: false,
    sku: null,
    price: null,
    portrait: "assets/cael.webp",
    table: "assets/table-decan.webp",
    audio: { theme: "decan", ambience: null, music: null, sfx: { card: null } },
  },
  {
    id: "nerra",
    name: "Госпожа Нерра",
    short: "Нерра",
    gen: "Нерры",
    acc: "Нерру",
    title: "Лунный стол",
    school: "Прилив",
    theme: "Любовь",
    topic: "l",
    line: "Читает чувства и союз: что между вами и куда это идёт.",
    sizes: [
      { count: 3, name: "Что между вами", gives: "Вы, другой человек и то, что между вами. Чтобы понять чувства сейчас.", roles: ["Вы", "Другой человек", "Что между вами"] },
      { count: 5, name: "Куда идёт союз", gives: "То же, что в трёх картах, плюс что мешает и куда идут отношения. Чтобы увидеть будущее пары.", roles: ["Вы", "Другой человек", "Что между вами", "Что мешает", "Куда идёт"], hidden: true },
    ],
    defaultSize: 0,
    prompts: [
      "Что этот человек ко мне чувствует?",
      "Меня любят?",
      "Есть ли у нас будущее?",
      "Уходить из отношений или остаться?",
      "Когда я встречу близкого человека?",
    ],
    followPrompt: "Например: а напишут ли мне на этой неделе?",
    deckId: "tide",
    spreadId: "question",
    locked: false,
    sku: null,
    price: null,
    portrait: "assets/nerra.webp",
    table: "assets/table-tide.webp",
    audio: { theme: "tide", ambience: null, music: null, sfx: { card: null } },
  },
  {
    id: "sol",
    name: "Брат Соль",
    short: "Соль",
    gen: "Соля",
    acc: "Соля",
    title: "Огненный круг",
    school: "Уголь",
    theme: "Работа",
    topic: "w",
    line: "Смотрит на работу и деньги у очага: что держит, что мешает, куда идёт.",
    sizes: [
      { count: 3, name: "Как идёт работа", gives: "Суть ситуации на работе, что делать и к чему всё идёт.", roles: QUESTION_ROLES },
      { count: 5, name: "Работа и деньги", gives: "Подробный разбор: где вы сейчас, что держит, что мешает, что с деньгами и куда всё идёт. Для больших решений.", roles: ["Где вы сейчас", "Что держит", "Что мешает", "Деньги", "Куда идёт"] },
    ],
    defaultSize: 0,
    prompts: [
      "Стоит ли менять работу?",
      "Будут ли деньги в этом месяце?",
      "Как говорить с начальником?",
      "Получится ли повышение?",
      "Найду ли я новую работу?",
    ],
    followPrompt: "Например: а как об этом сказать на работе?",
    deckId: "ember",
    spreadId: "question",
    locked: false,
    sku: null,
    price: null,
    portrait: "assets/sol.webp",
    table: "assets/table-ember.webp",
    audio: { theme: "ember", ambience: null, music: null, sfx: { card: null } },
  },
  {
    id: "lin",
    name: "Линь Цзин",
    short: "Линь",
    gen: "Линь",
    acc: "Линь",
    title: "Хозяйка перемен",
    school: "Книга перемен",
    theme: "Выбор",
    topic: "s",
    line: "Бросает три монеты на развилку: уйти с работы или из отношений, ждать или действовать.",
    sizes: [
      {
        count: 1,
        name: "Знак на вопрос",
        gives: "Три монеты, шесть бросков, один знак. Прямой ответ: что происходит и как себя вести. Для развилки, когда нужно одно ясное направление.",
        roles: ["Знак"],
      },
      {
        count: 2,
        name: "Сейчас и перемена",
        gives: "Те же шесть бросков, не двенадцать. На столе две дощечки: «Сейчас» и «Перемена». Второй знак не кидают — он складывается из старших черт (6 и 9). Если все черты молодые, вторая дощечка остаётся пустой: перемены нет.",
        roles: ["Сейчас", "Перемена"],
      },
    ],
    defaultSize: 0,
    prompts: [
      "Уходить из отношений или остаться?",
      "Уходить с работы или остаться?",
      "Ждать или действовать сейчас?",
      "Принять предложение или отказаться?",
      "Какую из двух дорог выбрать?",
    ],
    followPrompt: "Например: а если я всё-таки уйду?",
    deckId: "changes",
    spreadId: "hexagram",
    locked: false,
    sku: null,
    price: null,
    portrait: "assets/lin.webp",
    table: "assets/table-changes.webp",
    audio: { theme: "changes", ambience: null, music: null, sfx: { card: null } },
  },
  {
    id: "einar",
    name: "Эйнар Хольт",
    short: "Эйнар",
    gen: "Эйнара",
    acc: "Эйнара",
    title: "Хозяин хода",
    school: "Старший футарк",
    theme: "Как пойдёт",
    topic: null,
    line: "Кидает руны: каким ходом пойдёт дело на работе или в отношениях, не что будет.",
    sizes: [
      {
        count: 1,
        name: "Один ход",
        gives: "Одна руна — как пойдёт: быстро, льдом, через слово, вдвоём.",
        roles: ["Ход"],
      },
      {
        count: 3,
        name: "Три норны",
        gives: "Откуда уже идёт, как идёт, как придёт.",
        roles: ["Откуда идёт", "Как идёт", "Как придёт"],
      },
    ],
    defaultSize: 1,
    prompts: [
      "Как пойдут эти отношения?",
      "Как вернётся близкий человек?",
      "Как пойдёт смена работы?",
      "Как будет идти этот разговор?",
      "Как это будет происходить?",
    ],
    followPrompt: "Например: а с чего лучше начать?",
    deckId: "futhark",
    spreadId: "runes",
    locked: false,
    sku: "hero-einar",
    price: "199 ₽",
    portrait: "assets/einar.webp",
    table: "assets/table-futhark.webp",
    audio: { theme: "futhark", ambience: null, music: null, sfx: { card: null } },
  },
]

/** Порядок плиток в зале: самая частая тема сверху. */
export const HALL_ORDER = ["nerra", "iris", "sol", "cael", "lin", "einar"]

export function heroById(id) {
  return HEROES.find((hero) => hero.id === id) ?? null
}

export function sizeOf(hero, index) {
  const sizes = hero?.sizes || []
  const at = Number.isInteger(index) ? index : hero?.defaultSize ?? 0
  if (sizes[at] && !sizes[at].hidden) return sizes[at]
  const byDefault = sizes[hero?.defaultSize ?? 0]
  if (byDefault && !byDefault.hidden) return byDefault
  return sizes.find((size) => !size.hidden) || sizes[0] || null
}

/** Расклады, доступные в интерфейсе: скрытые (hidden) не показываются,
 * но остаются в данных, чтобы их можно было вернуть без миграций. */
export function visibleSizes(hero) {
  return (hero?.sizes || []).filter((size) => !size.hidden)
}
