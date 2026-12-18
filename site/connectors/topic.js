/** Тема вопроса и привязка лица знака/карты к тому, что спросили.
 * Лицо лота не меняется: меняется только то, к чему оно прилагается.
 */

import { DECK, Q } from "./arkanum-data.js"
import { faceLine, preparedFace, LOVE_FACES } from "./asks.js"
import { MEET_O, MEET_B } from "./meet.js"
import { GROUND } from "./ground.js"
import { verdictOf } from "./yesno.js"

const stems = (list) => new RegExp(`(?<![а-яё])(?:${list})`)
const LOVE = stems("любл|любв|любим|любит|любов|влюб|отнош|муж|жен(?:а|ы|е|у|ой|щин|их|ат|ит|ись)|парн|девушк|свадьб|замуж|роман|семь(?:я|и|ю|ей|ёй)|семейн|сердц|свидан|расстав|развод|ревн|бывш|чувств|верну|вернёт|вернется|вернёшься|напишет|позвон|бросит|измен")
const WORK = stems("(?:под|без|пере)?работ|карьер|бизнес|проект|приложени|стартап|запуск|клиент|заказчик|сайт|компани|офис|начальн|руковод|увол|коллег|должност|собеседов|ваканс|учеб|учёб|экзамен")
const MONEY = stems("деньг|денег|денеж|заработ|зарплат|доход|долг|кредит|покупк|продаж|ипотек|финанс|оплат|инвест|бюджет")
const LEAVE = stems("уходить|уйти|уйду|уйдёте|уйдете|остаться|оставаться|останусь|расста|разъеха")

const STAY_HINTS = new Set([
  "рано бросать", "звать своих", "примкнуть", "сначала старое", "встретить",
  "не менять курс", "держаться берега", "сначала свои", "починить своё", "остаться на месте",
])
const GO_HINTS = new Set([
  "пора идти", "сказать «пошли»", "отойти", "развязать", "не держать", "отпустить", "не пускать корни",
])

export function detectTopic(text) {
  const t = String(text || "").toLowerCase()
  if (LOVE.test(t)) return "l"
  if (WORK.test(t)) return "w"
  if (MONEY.test(t)) return "m"
  return "s"
}

export function askKind(text) {
  const raw = String(text || "")
  const t = raw.toLowerCase()
  return {
    topic: detectTopic(raw),
    leave: LEAVE.test(t),
    question: raw.trim(),
  }
}

export function questionTopic(question, fallback = "s") {
  const kind = askKind(question)
  if (kind.topic !== "s") return kind.topic
  if (kind.leave) return "s"
  return fallback
}

export function hexStance(hex) {
  const hint = String(hex?.hint || "")
  if (STAY_HINTS.has(hint)) return "stay"
  if (GO_HINTS.has(hint)) return "go"
  if (hex?.tone === "wait") return "wait"
  if (hex?.tone === "no") return "hold"
  return "do"
}

export function signLeaveCall(hex) {
  const stance = hexStance(hex)
  if (stance === "stay") return "Уходить или остаться: знак склоняется к тому, чтобы остаться. Решение, конечно, за вами."
  if (stance === "go") return "Уходить или остаться: знак склоняется к уходу. Решение, конечно, за вами."
  if (stance === "hold") return "Уходить или остаться: резких шагов сейчас лучше не делать."
  if (stance === "wait") return "Уходить или остаться: не решайте сгоряча."
  return ""
}

/** Шаг знака без чужой темы: «работа» только если спросили про работу. */
export function bindStep(step, kind) {
  const text = String(step || "").trim()
  if (!text || kind?.topic === "w") return text
  return text
    .replace(/вчерашний рабочий шаг/g, "вчерашний шаг")
    .replace(/Доведите работу/g, "Доведите начатое")
    .replace(/в работе, не в разговоре/g, "в деле, не в споре")
    .replace(/шаг в работе/g, "шаг в деле")
    .replace(/главная работа/g, "главное дело")
}

export function applySign(hex, question) {
  const kind = askKind(question)
  const lean = String(hex?.meaning || "")
  return {
    kind,
    act: lean,
    lean,
    step: bindStep(hex?.a, kind),
  }
}

const RUNE_STAY = new Set(["eihwaz", "othala"])
const RUNE_GO = new Set(["raidho", "dagaz", "uruz", "sowilo", "wunjo"])
const RUNE_HOLD = new Set(["thurisaz", "hagalaz"])

export function runeStance(rune) {
  const id = rune?.id
  if (RUNE_STAY.has(id)) return "stay"
  if (RUNE_GO.has(id)) return "go"
  if (RUNE_HOLD.has(id)) return "hold"
  if (rune?.tone === "wait") return "wait"
  if (rune?.tone === "no") return "hold"
  return "do"
}

export function runeLeaveCall(rune) {
  const stance = runeStance(rune)
  if (stance === "stay") return "На вопрос, уходить или остаться, руна отвечает: остаться, пожалуй, надёжнее. Сейчас важнее сохранить свою опору."
  if (stance === "go") return "На вопрос, уходить или остаться, руна отвечает: уйти можно, но решиться на это должны вы сами."
  if (stance === "hold") return "На вопрос, уходить или остаться, руна отвечает: не действуйте напролом. Любой шаг сейчас лучше делать в обход."
  if (stance === "wait") return "На вопрос, уходить или остаться, руна отвечает: пока не торопитесь. Это решение ещё не созрело."
  return ""
}

export function applyRune(rune, question) {
  const kind = askKind(question)
  const lean = String(rune?.meaning || "")
  return {
    kind,
    act: lean,
    lean,
    how: rune?.how || "",
    step: bindStep(rune?.a, kind),
  }
}

const CARD_STAY = new Set(["emperor", "hermit", "strength", "pentacles_4", "pentacles_9", "pentacles_king", "swords_4"])
const CARD_GO = new Set(["fool", "death", "cups_8", "swords_6", "chariot", "wands_ace", "tower", "judgement"])
const CARD_WAIT = new Set(["priestess", "moon", "swords_2", "pentacles_7", "hanged"])

export function cardStance(card) {
  const id = card?.id
  if (CARD_STAY.has(id)) return "stay"
  if (CARD_GO.has(id)) return "go"
  if (CARD_WAIT.has(id)) return "wait"
  const tone = verdictOf(id)
  if (tone === "wait") return "wait"
  if (tone === "no") return "hold"
  return "do"
}

const ASIDE_ROLES = new Set(["Что мешает", "Что отпустить"])
const ANSWER_ROLES = new Set(["Ответ", "Что делать", "На этот вопрос"])

/** Ответ на «уйти или остаться» по всему столу: одна строка для вывода, а не окрик в каждой карте. */
export function cardsLeaveCall(items) {
  const flow = (items || []).filter((item) => item?.card && !ASIDE_ROLES.has(item.role))
  if (!flow.length) return ""
  let go = 0
  let stay = 0
  let wait = 0
  flow.forEach((item, index) => {
    const weight = ANSWER_ROLES.has(item.role) ? 3 : index === flow.length - 1 ? 2 : 1
    const stance = cardStance(voiceCard(item.card))
    if (stance === "go") go += weight
    else if (stance === "stay") stay += weight
    else if (stance === "wait" || stance === "hold") wait += weight
  })
  const say = flow.length === 1 ? "карта отвечает" : "карты отвечают"
  if (go > stay && go >= wait) return `На вопрос, уходить или остаться, ${say}: колода склоняется к уходу, но решение за вами.`
  if (stay > go && stay >= wait) return `На вопрос, уходить или остаться, ${say}: колода склоняется к тому, чтобы остаться, но решение за вами.`
  if (wait) return `На вопрос, уходить или остаться, ${say}: не решайте сгоряча. Дайте себе время, прежде чем делать резкий шаг.`
  return flow.length === 1
    ? "Ни «уходите», ни «оставайтесь» карта прямо не говорит: решение за вами, и торопиться с ним не нужно."
    : "Ни «уходите», ни «оставайтесь» карты прямо не говорят: решение за вами, и торопиться с ним не нужно."
}

const ARCANUM = Object.fromEntries(DECK.map((card) => [card.id, card]))

/** Карта колоды стола (у Каэля id вроде magician и нет meaning) → текст Арканума. */
export function voiceCard(card) {
  if (!card || card.kind === "rune" || card.lines) return card
  const id = card.id === "magician" ? "mag" : card.id
  const known = ARCANUM[id]
  if (!known) return card
  if (card.meaning && card.hint && card.id === known.id) return card
  return { ...known, name: card.name || known.name }
}

/** Позиции стола про людей: у каждой свой текст в колоде, его не склеивают из общих фраз. */
const PERSON_KEY = { "Вы": "y", "Другой человек": "o", "Что между вами": "b" }

/** Вопрос про встречу с тем, кого рядом ещё нет: позиции пары нельзя читать как про
 * нынешние отношения. «Другой человек» описывает того, кто придёт, «между вами» — то,
 * что может сложиться. Описания — в meet.js, в будущем времени; рамка у позиции
 * выбирается из вариантов по карте: один расклад звучит стабильно, разные — с вариациями. */
const MEET_FUTURE_ROLES = new Set(["Другой человек", "Что между вами"])
const MEET_GLOSS = {
  "Другой человек": [
    "Этого человека вы ещё не встретили. А возможно, есть кто-то, кого вы ещё не заметили, но он уже в вашем окружении.",
    "Этого человека вы ещё не встретили. Возможно, вы уже пересекались, но пока не заметили друг друга.",
    "Этого человека вы ещё не встретили. Но карта уже показывает, каким он будет.",
  ],
  "Что между вами": [
    "Когда вы встретитесь, будет так:",
    "Смотрите, что может быть между вами:",
    "Когда вы встретитесь, картина будет такой:",
  ],
}
const TIE_PREFIX = /^(?:Проще говоря|Если по-простому|Если прямо|По-простому|Иначе говоря|Другими словами|Если перевести на жизнь|Если совсем коротко|Если применить к вашему вопросу|Коротко),\s*/

/** Ответ на «когда» без приставки и с заглавной буквы — для склейки в конец текста позиции. */
function bareTie(line) {
  const text = String(line || "").split("\n\n").pop().replace(TIE_PREFIX, "")
  return text.charAt(0).toUpperCase() + text.slice(1)
}

function meetGloss(role, card) {
  const row = MEET_GLOSS[role]
  if (!row) return ""
  let hash = 0
  for (const ch of String(card?.id || role)) hash = (hash * 33 + ch.charCodeAt(0)) >>> 0
  return row[hash % row.length]
}

/** Позиции «в стороне» со светлой картой: общий текст карты не звучит как помеха,
 * поэтому к нему добавляется короткая рамка, почему светлое может мешать. */
const ASIDE_GLOSS = {
  "Что мешает": [
    "Помеха здесь не в плохом: за хорошее держитесь слишком крепко, и оно мешает двигаться дальше.",
    "Мешает не беда, а привычка: хорошее уже есть, и его жаль тревожить.",
  ],
  "Что отпустить": [
    "Отпустить стоит лишний контроль: хорошее останется и без вашей опёки.",
    "Отпускать нужно не само хорошее, а тревогу за него.",
  ],
}

function asideGloss(line, card, role) {
  const row = ASIDE_GLOSS[role]
  if (!row || verdictOf(card?.id) !== "yes") return line
  let hash = 0
  for (const ch of String(card?.id || "")) hash = (hash * 33 + ch.charCodeAt(0)) >>> 0
  return `${line}\n\n${row[hash % row.length]}`
}

/** Позиции, где привязка к вопросу не нужна: у любовного стола текст позиции и оранжевый
 * вывод уже отвечают за позицию, а в одиночном раскладе вывод идёт сразу за картой. */
const TIELESS_ROLES = new Set(["Что мешает", "Что отпустить", "Куда идёт"])

/** Текст карты под тему и позицию. Готовые предложения из колоды идут как есть, без приставок. */
export function cardLean(card, topic, role = "", question = "", turn = 0, withTie = true, used = null) {
  const lines = Q[card?.id] || {}
  const meaning = String(card?.meaning || "").trim()
  const asked = preparedFace(question)
  // Вопрос про будущую встречу: «другой человек» и «между вами» ещё не существуют —
  // лицо пары здесь не подходит, позиция отвечает на сам вопрос, с честной рамкой.
  const futureMeet = asked === "meet" && MEET_FUTURE_ROLES.has(role)
  // Позиции про людей важнее общего шаблона вопроса: «другого человека» надо описывать,
  // а не пересказывать значение карты вообще.
  const person = PERSON_KEY[role]
  if (person && lines[person] && !futureMeet) return lines[person]
  if (asked) {
    if (futureMeet) {
      // Описание из meet.js: «другой человек» — каким он будет, «между вами» — что может сложиться.
      const desc = String((person === "o" ? MEET_O : MEET_B)[card?.id] || "")
      const line = faceLine(card, asked, role, turn, used)
      const tie = line ? bareTie(line) : ""
      const gloss = meetGloss(role, card)
      // Позиция целиком про будущее: сроки и «пока пусто» здесь не нужны, остаётся описание.
      const close = desc ? "" : tie
      const lead = desc ? (gloss.endsWith(":") ? desc : desc.charAt(0).toUpperCase() + desc.slice(1)) : ""
      return [gloss, lead, close].filter(Boolean).join(" ")
    }
    const bare = !withTie || (TIELESS_ROLES.has(role) && LOVE_FACES.has(asked))
    if (bare) {
      const ground = GROUND[card?.id] || meaning
      return ground ? asideGloss(ground, card, role) : ""
    }
    const line = faceLine(card, asked, role, turn, used)
    if (line) return asideGloss(line, card, role)
  }
  if (role === "Деньги" && lines.m) return lines.m
  if (topic === "l" && lines.l) return lines.l
  if ((topic === "w" || topic === "m") && lines[topic]) return [meaning, lines[topic]].filter(Boolean).join(" ")
  return meaning
}

/** Позиции, где гость ждёт действия, а не описания: ответ начинается с совета карты. */
const STEP_FIRST_ROLES = new Set(["Что делать", "Что поможет"])

export function applyCard(card, question, topic, role = "", turn = 0, withTie = true, used = null) {
  card = voiceCard(card)
  const kind = askKind(question)
  const t = topic && topic !== "s" ? topic : kind.topic
  const advice = Q[card?.id] || {}
  const lean = cardLean(card, t, role, question, turn, withTie, used)
  const step = bindStep(advice.a || card?.a, { topic: t })
  const act = STEP_FIRST_ROLES.has(role) && step && lean ? `${step}\n\n${lean}` : lean
  return {
    kind,
    act,
    lean,
    step,
    topic: t,
  }
}

export function boundLot(item, question, topic, turn = 0, used = null) {
  if (!item?.card) return item
  const lot = item.card.kind === "rune"
    ? applyRune(item.card, question)
    : item.card.lines
      ? applySign(item.card, question)
      : applyCard(item.card, question, topic, item.role || "", turn, true, used)
  return {
    ...item,
    card: { ...item.card, a: lot.step, meaning: lot.lean },
  }
}
