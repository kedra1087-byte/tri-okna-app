import test from "node:test"
import assert from "node:assert/strict"
import { DECK } from "./arkanum-data.js"
import { HEROES } from "./heroes.js"
import { GROUND, GROUND_PLAIN, groundFor } from "./ground.js"
import { ROLE5 } from "./roles5.js"
import { applyCard, boundLot } from "./topic.js"
import { faceLine, faceVerdict, preparedFace, TIE_PREFIXES } from "./asks.js"
import { synthesize } from "./synthesis.js"
import { phraseWindow } from "./echo.js"

const ROLES = ["", "Вы", "Другой человек", "Что между вами", "Суть вопроса", "Что делать", "К чему идёт", "Деньги"]

function shared(left, right) {
  const bag = phraseWindow(left)
  for (const phrase of phraseWindow(right)) {
    if (bag.has(phrase)) return phrase
  }
  return ""
}

const GENDERED = /(?<![а-яё])(?:он|она|муж|жена|мужчина|женщина|парень|девушка)(?![а-яё])/i

test("приземления разных карт не повторяют друг друга", () => {
  const lines = [...Object.entries(GROUND), ...Object.entries(GROUND_PLAIN).map(([id, text]) => [`${id}#plain`, text])]
  for (const [id, text] of lines) {
    assert.match(text, /[а-яё]/i, id)
    assert.doesNotMatch(text, GENDERED, `${id}: ${text}`)
  }
  for (let i = 0; i < lines.length; i += 1) {
    for (let j = i + 1; j < lines.length; j += 1) {
      const hit = shared(lines[i][1], lines[j][1])
      assert.equal(hit, "", `${lines[i][0]} || ${lines[j][0]} → ${hit}`)
    }
  }
})

test("у каждого заготовленного вопроса у каждой карты есть свой ответ", () => {
  const prompts = HEROES.filter((hero) => ["iris", "nerra", "sol", "cael"].includes(hero.id)).flatMap((hero) => hero.prompts)
  assert.equal(prompts.length, 20)
  for (const prompt of prompts) {
    const face = preparedFace(prompt)
    assert.ok(face, prompt)
    for (const card of DECK) {
      const line = faceLine(card, face, "Вы", 0)
      assert.ok(line, `${prompt} ${card.id}`)
      assert.match(line, /[а-яё]/i, line)
      assert.doesNotMatch(line, GENDERED, line)
      assert.ok(line.includes(groundFor(card)) || line.includes(groundFor(card, true)), `${prompt} ${card.id} теряет приземление`)
      const tiePart = line.split("\n\n").pop()
      assert.match(tiePart, /^[А-ЯЁ]/, line)
    }
    for (const score of [2, 0, -2]) {
      const verdict = faceVerdict(face, score, "На вопрос, уходить или остаться, карты отвечают: лучше остаться.")
      assert.ok(verdict, face)
      for (const card of DECK) {
        const hit = shared(faceLine(card, face, "Вы", 0), verdict)
        assert.equal(hit, "", `${face} ${score}: ${hit}\n${card.id}`)
      }
    }
  }
})

test("ответ карты на тот же вопрос стабилен в своей позиции, а соседние позиции берут разные варианты", () => {
  const card = DECK.find((item) => item.id === "mag")
  const byRole = ROLES.map((role) => new Set([0, 1, 2, 3, 4, 5].map((turn) => faceLine(card, "agree", role, turn))).size)
  assert.ok(byRole.every((size) => size === 1), byRole.join(","))
  const used = new Set()
  const waitCards = ["pentacles_7", "swords_2", "priestess"].map((id) => DECK.find((item) => item.id === id))
  const ties = waitCards.map((item, index) => faceLine(item, "job", ROLES[index], 0, used))
  assert.equal(new Set(ties).size, ties.length, ties.join(" | "))
})

test("спор остаётся спором и может быть внутренним конфликтом", () => {
  const line = applyCard(DECK.find((card) => card.id === "wands_5"), "Стоит ли соглашаться?", "s").act
  assert.match(line, /спор/)
  assert.match(line, /внутренн/)
})

test("позиции пятиугольника: тексты ролей уникальны и без гендерных слов", () => {
  const texts = []
  for (const [role, cards] of Object.entries(ROLE5)) {
    assert.ok(Object.keys(cards).length >= 22, `${role}: меньше 22 арканов`)
    for (const [id, text] of Object.entries(cards)) {
      assert.match(text, /[а-яё]/i, `${role} ${id}`)
      assert.doesNotMatch(text, GENDERED, `${role} ${id}: ${text}`)
      texts.push([`${role} ${id}`, text])
    }
  }
  for (let i = 0; i < texts.length; i += 1) {
    for (let j = i + 1; j < texts.length; j += 1) {
      const hit = shared(texts[i][1], texts[j][1])
      assert.equal(hit, "", `${texts[i][0]} || ${texts[j][0]} → ${hit}`)
    }
  }
})

test("срок и месяц в ответе не назначаются", () => {
  for (const card of DECK) {
    const meet = faceLine(card, "meet", "Другой человек", 0)
    const money = faceLine(card, "money", "", 0)
    const ahead = faceLine(card, "ahead", "", 0)
    const job = faceLine(card, "job", "", 0)
    assert.match(meet, /срок|дат/i, meet)
    assert.doesNotMatch(meet, /январ|феврал|март|апрел|ма[йя]|июн|июл|август|сентябр|октябр|ноябр|декабр|в этот день/i, meet)
    assert.match(money, /месяц/i, money)
    assert.match(money, /деньг/i, money)
    assert.doesNotMatch(money, /в этом месяце будут/i, money)
    assert.match(ahead, /ждёт|впереди|перемен/i, ahead)
    assert.match(job, /работ/i, job)
  }
})

test("вопрос про будущую встречу: позиции пары описывают того, кто придёт, а не нынешние отношения", () => {
  const roles = ["Вы", "Другой человек", "Что между вами"]
  const cards = ["wands_page", "cups_2", "sun"].map((id, index) =>
    boundLot({ role: roles[index], card: DECK.find((card) => card.id === id) }, "Когда я встречу близкого человека?", "s"))
  const other = cards[1].card.meaning
  const between = cards[2].card.meaning
  assert.match(other, /ещё не встретили/, other)
  assert.match(other, /взаимност|Будет|Человек|Ответит/, other)
  assert.match(between, /встретитесь/, between)
  assert.match(between, /между вами|будет/i, between)
  assert.doesNotMatch(between, /пока (ничего нет|пусто)/, between)
  const note = synthesize({ cards, question: "Когда я встречу близкого человека?" })
  assert.match(note, /ещё не встретили/, note)
})

test("оранжевый вывод отвечает на заготовленный вопрос и не называет карт", () => {
  const samples = [
    ["Меня любят?", ["Вы", "Другой человек", "Что между вами"], ["sun", "hermit", "lovers"], /Этот человек|Между вами/],
    ["Что этот человек ко мне чувствует?", ["Вы", "Другой человек", "Что между вами"], ["cups_2", "moon", "tower"], /чувств/i],
    ["Есть ли у нас будущее?", ["Вы", "Другой человек", "Что между вами"], ["world", "death", "temperance"], /Этот человек|Между вами/],
    ["Уходить из отношений или остаться?", ["Вы", "Другой человек", "Что между вами"], ["hermit", "fool", "moon"], /остать|уход/i],
    ["Как мне поступить?", ["Суть вопроса", "Что делать", "К чему идёт"], ["mag", "hanged", "star"], /действ/i],
    ["Стоит ли менять работу?", ["Суть вопроса", "Что делать", "К чему идёт"], ["wands_8", "pentacles_4", "fool"], /начать|заново|шаг/i],
    ["Будут ли деньги в этом месяце?", ["Где вы сейчас", "Деньги", "Куда идёт"], ["pentacles_ace", "cups_4", "pentacles_king"], /доход|приобретени/i],
    ["Куда мне идти дальше?", ["Карта знака", "Куда идёт", "Что делать"], ["chariot", "hermit", "wheel"], /направлен|цель|тих/i],
  ]
  for (const [question, roles, ids, expect] of samples) {
    const cards = ids.map((id, index) => boundLot({ role: roles[index], card: DECK.find((card) => card.id === id) }, question, "s"))
    const note = synthesize({ cards, question })
    assert.match(note, /^Итог расклада\. /, note)
    assert.match(note, expect, note)
    assert.doesNotMatch(note, /карта «|Карты легли|Проще говоря|Другими словами|спорят/, note)
    for (const item of cards) {
      const name = item.card.name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")
      assert.doesNotMatch(note, new RegExp(name), `${item.card.name} || ${note}`)
    }
  }
})
