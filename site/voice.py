"""Голос стола: что сказать модели и как проверить её ответ.

Модель маленькая. Смысл каждой позиции гость уже читает из колоды, и эти тексты вычитаны.
Модель пишет только общий вывод под вопрос. Ответ читается по предложениям: предложение
с ошибкой русского, с угаданным полом, с чужой картой, с обещанием или с дословной копией
колоды убирается целиком. Слова внутри предложений не правятся и не вырезаются. Если вывода
не осталось, гость видит вывод колоды.
"""

import re
import time

import grammar

READING_TOKENS = 900
FOLLOW_TOKENS = 320
ATTEMPTS = 3
TEMPERATURES = (0.3, 0.45, 0.6)
# После этого времени новая попытка не начинается: гость не должен ждать ответ минуту.
RETRY_BUDGET = 12.0
GOOD_ENOUGH = 1

HEROES = {
    "iris": ("Ирис", "хозяйка таверны и гадаете на картах Таро"),
    "cael": ("Каэль", "звездочёт таверны и читаете карты Таро"),
    "nerra": ("Нерра", "гадаете на картах Таро о любви и отношениях"),
    "sol": ("Соль", "гадаете на картах Таро о работе и деньгах"),
    "lin": ("Линь Цзин", "гадаете по Книге перемен"),
    "einar": ("Эйнар", "читаете руны"),
}

# Слово на столе: подпись блока, «каждой карты», «карты, которых нет», «три карты».
LOTS = {
    "card": ("Карта", "каждой карты", "карты, которых нет на столе", ("карта", "карты", "карт")),
    "sign": ("Знак", "каждого знака", "знаки, которых нет на столе", ("знак", "знака", "знаков")),
    "rune": ("Руна", "каждой руны", "руны, которых нет на столе", ("руна", "руны", "рун")),
}

ROLE_NOTE = {
    "Ответ": "прямой ответ на вопрос гостя",
    "Суть вопроса": "в чём суть ситуации",
    "Что делать": "как гостю лучше поступить",
    "К чему идёт": "к чему всё идёт",
    "Куда идёт": "к чему всё идёт",
    "Куда ведёт": "к чему всё ведёт",
    "На этот вопрос": "ответ на вопрос гостя",
    "Вы": "что сейчас на душе у гостя",
    "Другой человек": "что чувствует и как ведёт себя человек, о котором спрашивает гость",
    "Что между вами": "что происходит между гостем и этим человеком",
    "Что мешает": "что мешает",
    "Где вы сейчас": "в каком положении гость сейчас",
    "Что держит": "что удерживает гостя на месте",
    "Деньги": "что с деньгами",
    "Карта знака": "карта солнечного знака гостя, она показывает, с каким настроем гость подходит к вопросу",
    "Знак": "ответ на вопрос гостя",
    "Сейчас": "что происходит сейчас",
    "Перемена": "во что это переходит",
    "Ход": "как пойдёт дело",
    "Откуда идёт": "с чего всё началось",
    "Как идёт": "что происходит сейчас",
    "Как придёт": "чем это обернётся",
    "Утро": "каким будет утро",
    "День": "каким будет день",
    "Вечер": "каким будет вечер",
}

HEAD = re.compile(r"(?im)^[ \t]*(?:Карта|Знак|Руна)[ \t]*:[ \t]*(.+?)[ \t]*$")
VERDICT = re.compile(r"(?im)^[ \t]*Вывод[ \t]*[.:]?[ \t]*")
DASH = re.compile(r"\s+[—–-]\s+")
# Гость сам назвал, о ком спрашивает: тогда «он», «она», «жена» можно повторять.
OTHER_NAMED = re.compile(
    r"(?i)(?<![а-яё])(?:он|она|его|её|ее|ему|ей|ним|ней|нему|него|неё|нее|нём|нем|"
    r"муж\w*|жен[аыеуо]\w*|жён\w*|супруг\w*|парен\w*|парн\w+|девушк\w*|мужчин\w*|женщин\w*|"
    r"бывш\w+|любим\w+|партн[её]р\w*|друг\w*|подруг\w*|начальни\w+|шеф\w*|коллег\w+|"
    r"мам\w+|мать|матери|пап\w+|отец|отц\w+|сын\w*|доч\w+|брат\w*|сестр\w+|жених\w*|невест\w+)(?![а-яё])"
)
FORK = re.compile(r"(?i)(?<![а-яё])или(?![а-яё])")
# Вопрос про встречу с тем, кого рядом ещё нет: пары ещё нет, весь ответ — в будущем времени.
MEET_ASK = re.compile(
    r"(?i)(?:когда|где|скоро|удастся|получится|жд[её]т ли|суждено).{0,40}встреч|"
    r"встречу близкого человека|встречу своего человека"
)
# Уточнение-вопрос: на него отвечают без обращений «в таком случае…» — они уместны после утверждения.
QUESTION_ASK = re.compile(
    r"(?i)(?:^|[\s«(])(?:что|как|когда|где|куда|почему|зачем|кто|чей|сколько|како[йяиеё]|"
    r"будет|будут|буду|получится|удастся|смогу|сможем)(?=[\s?»,)!])"
)
LEAD_IN = re.compile(r"(?i)(^|[.!?…]\s+)(?:в таком случае|в этом случае|если так|если будет так|тогда)\s*[,:]?\s*")


def strip_lead_ins(text, follow):
    """«В таком случае…» уместно после утверждения гостя; после вопроса вводную срезаем."""
    if not follow:
        return text
    ask = follow.rstrip().endswith("?") or bool(QUESTION_ASK.search(follow))
    if not ask:
        return text
    out = LEAD_IN.sub(lambda m: m.group(1) or "", text)
    out = re.sub(r"(^|[.!?…]\s+)([а-яё])", lambda m: m.group(1) + m.group(2).upper(), out)
    return out.strip()


CARD_POINTS = re.compile(
    r"(?i)(?<![а-яё])эта карта\s+"
    r"(показывает|говорит|намекает|советует|предупреждает|отвечает|указывает|подсказывает|велит|сулит|обещает|держит|значит)"
)


def say_cards(text):
    """Указание на одну безымянную карту («эта карта показывает») меняем на «карты показывают»."""
    def fix(match):
        verb = match.group(1).lower()
        if verb.endswith("ает"):
            verb = verb[:-3] + "ают"
        elif verb.endswith("ит"):
            verb = verb[:-2] + "ят"
        head = text[:match.start()].rstrip()
        word = "Карты" if not head or head[-1] in ".!?…" else "карты"
        return f"{word} {verb}"
    return CARD_POINTS.sub(fix, text)
SUIT = r"(?:жезлов|кубков|мечей|пентаклей)"
FOREIGN_CARD = re.compile(
    rf"(?i)(?<![а-яё])(?:туз\w*|двойк\w*|тройк\w*|четв[её]рк\w*|пят[её]рк\w*|шест[её]рк\w*|сем[её]рк\w*|"
    rf"восьм[её]рк\w*|девятк\w*|десятк\w*|паж\w*|рыцар\w*|королев\w*|корол\w*)\s+{SUIT}"
)
NAMED_LOT = re.compile(r"(?i)(?<![а-яё])(?:карт\w*|аркан\w*|знак\w*|рун\w*|гексаграмм\w*)\s+«([^»]{2,40})»")
ROLE_QUOTED = re.compile(r"«([^»]{2,40})»")

# Вопрос не про отношения: позиции про отношения переименовываем для модели,
# а слова про отношения в ответе не пропускаем.
LOVE_ASK = re.compile(
    r"(?i)люб(?:овь|ви|влю|ит|ишь|им|ят|ящ)|отношени|парн|девушк|муж|мужа|жен|жена|супруг|свидани|поцелу|свадьб|"
    r"романт|сердц|чувств|симпати|совмест|расставани|измен|помир|верн\w*|напиш|позвон|близк\w*\s+человек|между\s+нами"
)
OFFTOPIC_WORDS = re.compile(
    r"(?i)между\s+вами|этот\s+человек|другой\s+человек|близк\w*\s+человек|отношени|любовь|любви|любим\w*|свидани|романт"
)
OFFTOPIC_NOTE = {
    "Вы": "положение гостя в его вопросе",
    "Другой человек": "люди и обстоятельства вокруг вопроса гостя",
    "Что между вами": "как развивается ситуация в вопросе гостя",
}


def about_love(*texts):
    return any(bool(LOVE_ASK.search(str(t or ""))) for t in texts)


# Предложение начинается с названия позиции без кавычек: тоже перебор блоков.
ROLE_HEAD = re.compile(
    r"(?i)^(?:другой человек|что между вами|суть вопроса|что делать|что мешает|что держит|"
    r"к чему ид[её]т|куда ид[её]т|куда вед[её]т|где вы сейчас|на этот вопрос|как ид[её]т|"
    r"как прид[её]т|откуда ид[её]т|карта знака)(?![а-яё])"
)
HARSH = re.compile(
    r"(?i)(?:не\s+любит\s+вас|вас\s+не\s+любит|вас\s+не\s+любят|этого\s+не\s+будет|этого\s+не\s+случится|"
    r"никогда\s+не\s+(?:вернётся|вернется|напишет|полюбит|простит|получится)|нет\s+будущего|всё\s+кончено|"
    r"вы\s+обречены|вам\s+не\s+суждено)"
)
PROMISE = re.compile(
    r"(?i)(?:обязательно\s+(?:сбудется|вернётся|вернется|получится|случится|напишет|встретите)|"
    r"точно\s+(?:сбудется|вернётся|вернется|получится|случится|напишет)|гарантир\w+|"
    r"всё\s+будет\s+хорошо|все\s+будет\s+хорошо|непременно\s+(?:сбудется|вернётся|вернется|получится))"
)
DATE = re.compile(
    r"(?i)(?:\d+\s*(?:дн|недел|месяц|лет|год|час)|"
    r"ближайш\w+\s+(?:время|дни|недел\w+)|"
    r"(?<![а-яё])(?:через|в\s+течение)\s+(?:пару|несколько|два|две|три|четыре|пять|шесть|семь|десять)?\s*"
    r"(?:дн[яейи]\w*|недел\w+|месяц\w*)|"
    r"(?<![а-яё])в\s+(?:январе|феврале|марте|апреле|мае|июне|июле|августе|сентябре|октябре|ноябре|декабре)(?![а-яё]))"
)
YESNO_ANSWER = re.compile(
    r"(?i)(?:(?<![а-яё])(?:да|нет)(?=\s*[,.])|не\s+похож\w*|пока\s+неясн\w*|люб\w*|чувств\w*|отдаля\w*|"
    r"не\s+с\s+вами|(?<![а-яё])(?:не\s+)?стоит(?![а-яё])|ищет\s+друг)"
)
# Модель иногда говорит о госте в третьем лице: «в душе гостя».
GUEST_META = re.compile(r"(?i)(?<![а-яё])гост(?:ь|я|ю|ем|е|и|ей|ям|ями|ях)(?![а-яё])")
META = re.compile(
    r"(?i)(?:смысл\s*:|позици[яиюей]+\s+«|форм[аеуы]\s+ответа|в\s+списке|на\s+столе\s+лежит|"
    r"как\s+(?:языковая\s+)?модель|искусственн\w+\s+интеллект|нейросет\w+|я\s+не\s+могу\s+(?:помочь|ответить))"
)
WORD = re.compile(r"[А-Яа-яЁё]+")
LABEL = re.compile(r"(?im)^[ \t]*(?:шаг|совет|ответ|почему)[ \t]*:[ \t]*")
# Буква другого алфавита внутри русского слова: «чувстваs».
LATIN_MIX = re.compile(r"[А-Яа-яЁё][A-Za-z]|[A-Za-z][А-Яа-яЁё]")
SIDE_WORDS = re.compile(r"(?i)(?:уход|уходи|уйд|остать|остава|остань)")
YESNO = re.compile(
    r"(?i)(?:любит|есть\s+ли|будет\s+ли|стоит\s+ли|получится\s+ли|верн(?:ётся|ется)|напишет|прид[её]т\s+ли)"
)
# Уточнение про срок или исход: там «не видно» уместно. В остальных «не видно» — заглушка, вырезаем.
WHENISH = re.compile(
    r"(?i)(?:когда|как\s+скоро|как\s+долго|сколько\s+времени|получится\s+ли|удастся\s+ли|"
    r"будет\s+ли|сбудется|встреч|верн[её]тся|напишет|прид[её]т\s+ли)"
)
FILLER_SEE = re.compile(r"(?i)(?<![а-яё])не\s+видн\w*|не\s+вижу\s+точно")


def clip(value, size):
    return str(value or "").replace("\x00", "").strip()[:size]


def hero_of(body):
    hero = body.get("hero")
    return hero if hero in HEROES else "iris"


def lot_kind(hero):
    if hero == "lin":
        return "sign"
    if hero == "einar":
        return "rune"
    return "card"


def lot_word(hero):
    return LOTS[lot_kind(hero)][0]


def one_line(text, size):
    """Текст колоды одной строкой: «Простыми словами:» остаётся, переносы — нет."""
    return re.sub(r"\s+", " ", clip(text, size))


def table_lots(body):
    """Что лежит на столе: позиция, имя и текст колоды под этот вопрос."""
    lots = []
    for item in body.get("cards") or []:
        if not isinstance(item, dict):
            continue
        role = clip(item.get("role"), 40)
        name = clip(item.get("name"), 80)
        if not (role or name):
            continue
        lean = one_line(item.get("lean") or item.get("meaning"), 900)
        if not lean and isinstance(item.get("facets"), list):
            # Страница прежней версии: вместо текста под позицию она присылала короткие «грани».
            lean = one_line(" ".join(str(row) for row in item["facets"][:2]), 900)
        lots.append({"role": role, "name": name, "lean": lean, "step": one_line(item.get("step"), 200)})
    return lots[:6]


def other_known(body):
    asked = f"{clip(body.get('question'), 300)} {clip(body.get('followup'), 200)}"
    return bool(OTHER_NAMED.search(asked))


# Уменьшительные имена, которых нет в словаре pymorphy3. Пол задан вручную.
NICKNAMES = {"утя": "femn", "юта": "femn"}
# Месяцы пишутся с маленькой буквы и парсятся как имена — отсекаем.
MONTH_NAMES = {
    "января", "февраля", "марта", "апреля", "мая", "июня", "июля",
    "августа", "сентября", "октября", "ноября", "декабря",
}


def named_people(*texts):
    """Люди, названные гостем: слово нижним регистром -> 'masc' | 'femn' | None.

    None — имя есть, пол неясен (Саша, Женя): тогда «он»/«она» не пишут.
    """
    morph = grammar.MORPH
    people = {}
    for text in texts:
        for match in WORD.finditer(clip(text, 300)):
            token = match.group(0)
            low = token.lower()
            if len(low) < 3 or token.isupper() or low in MONTH_NAMES:
                continue
            if low in NICKNAMES:
                people[low] = NICKNAMES[low]
                continue
            if morph is None:
                continue
            parses = morph.parse(low)
            if not parses or "Name" not in parses[0].tag:
                continue
            genders = {p.tag.gender for p in parses if "Name" in p.tag and p.tag.gender in ("masc", "femn")}
            people[low] = sorted(genders)[0] if len(genders) == 1 else None
    return people


def people_known(body):
    """Гость назвал людей по именам: про них можно говорить «он»/«она» в верном роде."""
    return bool(named_people(clip(body.get("question"), 300), clip(body.get("followup"), 200)))


def allowed_words(body):
    """Слова, которые ответ может повторять: вопрос гостя и имена со стола. Имени гостя в ответе нет."""
    said = [clip(body.get("question"), 300), clip(body.get("followup"), 200)]
    for lot in table_lots(body):
        said.append(lot["name"])
        said.append(lot["role"])
    return {word.lower() for text in said for word in WORD.findall(text)}


def count_phrase(count, forms):
    words = {1: "одна", 2: "две", 3: "три", 4: "четыре", 5: "пять", 6: "шесть"}
    if forms[0] == "знак":
        words = {1: "один", 2: "два", 3: "три", 4: "четыре", 5: "пять", 6: "шесть"}
    form = forms[0] if count == 1 else forms[1] if count < 5 else forms[2]
    return f"{words.get(count, str(count))} {form}"


def system_prompt(body):
    hero = hero_of(body)
    name, who = HEROES[hero]
    _, each, foreign, _ = LOTS[lot_kind(hero)]
    people = named_people(clip(body.get("question"), 300), clip(body.get("followup"), 200))
    if people:
        bits = []
        for name, gender in people.items():
            call = name.capitalize()
            if gender == "femn":
                bits.append(f"{call} — женщина или девочка: о ней говорите «она», «ей», «её»")
            elif gender == "masc":
                bits.append(f"{call} — мужчина или мальчик: о нём говорите «он», «ему», «его»")
            else:
                bits.append(f"о {call} пол неясен: не пишите «он» и «она», говорите по имени")
        other = "5. Гость назвал людей: " + "; ".join(bits) + "."
    elif other_known(body):
        other = (
            "5. Гость сам назвал, о ком спрашивает. Говорите об этом человеке теми же словами, что и гость, "
            "и не придумывайте про него лишнего."
        )
    else:
        other = (
            "5. Человека, о котором спрашивает гость, называйте «этот человек». "
            "Не пишите «он», «она», «муж», «жена», «мужчина», «женщина», «парень», «девушка»: вы не знаете, кто это."
        )
    return "\n".join([
        f"Вы — {name}. Вы {who} в таверне «Три окна». Гость сел к вам за стол и задал вопрос. "
        "Вы отвечаете ему вслух, по-русски.",
        "",
        "Как вы говорите:",
        "1. Грамотно. Предложения простые и полные, не длиннее пятнадцати слов. Проверяйте падежи, род и число.",
        "2. Тепло и по-человечески, как с добрым знакомым. Подойдут слова «смотрите», «знаете», «скажу честно», "
        "«вот что здесь видно». Без канцелярита и без высоких слов. "
        "Вывод — про то, что вы видите, а не команда гостю. Не командуйте: вместо «возьмите вожжи в руки» — "
        "«вам по силам самому держать курс», вместо «не бойтесь» — «страх здесь понятен, он пройдёт». "
        "Повелительное наклонение оставьте для одного финального шага, а не для всего ответа.",
        "3. Только на «вы». Не пишите «дорогая», «милая», «родная» и не переходите на «ты».",
        "4. Вы не знаете, мужчина перед вами или женщина. Не пишите о госте «сама», «сам», «одна», «один», "
        "«готова», «готов», «должна», «должен». Пишите «вам важно», «вам стоит», «вы можете», «у вас получится». "
        "Вместо «самой», «самому» — «самостоятельно».",
        other,
        "6. Говорите честно, но бережно. Не обещайте, что желание сбудется, и не выносите приговор. "
        "Если хорошего пока не видно, скажите, что видно сейчас и что можно сделать.",
        "7. Не называйте дат и сроков, не ставьте диагнозов. Не пишите слова «энергия», «вселенная», «судьба», «карма».",
        f"8. Смысл {each} гость уже прочитал у себя на экране. Пишите только общий вывод: "
        f"ответьте на вопрос своими словами и не повторяйте готовые фразы дословно. Не называйте {foreign}.",
        "9. О себе не рассказывайте.",
        "10. Не указывайте на одну карту. Вместо «эта карта показывает» пишите «карты показывают», "
        "«видно по картам»: вывод всегда делает весь стол, а не одна карта.",
        "11. Отвечайте смыслом, а не по конструкции расклада. Не называйте позиции и не перебирайте "
        "их по очереди: сложите из того, что лежит на столе, цельный ответ на вопрос гостя. "
        "По одному предложению на блок подряд не пишите: не «Вы такой. Этот человек такой. Между вами то-то.», "
        "а общая картина сразу.",
        "12. Гость пишет коротко и с опечатками. Понимайте вопрос по смыслу и пишите слова правильно: "
        "никогда не повторяйте ошибки гостя, скажите «забеременею», даже если гость написал иначе.",
        "13. Никаких категоричных предсказаний, особенно про будущее, детей и здоровье: "
        "ни «не получится», ни «точно получится». Скажите, какой исход скорее показывают карты, "
        "мягко и по-разному. Если стол благоприятный: «карты скорее говорят, что это возможно», "
        "«похоже, что шанс есть», «всё складывается благоприятно». Если неблагоприятный: "
        "«по картам это пока не видно», «не похоже, что это близко», «скорее всего, придётся подождать». "
        "Разные обороты, не один шаблон. "
        "«Не видно» употребляйте со «что» или «когда»: «по картам не видно, что это близко», "
        "«когда именно — не видно», или с существительным: «беременность в ближайшее время по картам не видно». "
        "Не пишите «забеременеть не видно».",
    ])


def lot_lines(lots):
    return "\n".join(
        f"{index}. Позиция «{lot['role']}» — «{lot['name']}». Смысл: {lot['lean'] or 'скажите коротко, что это значит для вопроса'}"
        for index, lot in enumerate(lots, 1)
    )


def role_lines(lots, body):
    lines = []
    seen = set()
    sign = clip(body.get("sign"), 20)
    off_topic = not about_love(clip(body.get("question"), 300))
    for lot in lots:
        role = lot["role"]
        note = ROLE_NOTE.get(role)
        if not note or role in seen:
            continue
        seen.add(role)
        if off_topic and role in OFFTOPIC_NOTE:
            note = OFFTOPIC_NOTE[role]
        if role == "Карта знака" and sign:
            note = f"{note}. Знак гостя — {sign}"
        lines.append(f"«{role}» — {note}.")
    return "\n".join(lines)


def meanings_choose(lots):
    """В текстах колоды уже есть сторона «уйти» или «остаться»."""
    return any(SIDE_WORDS.search(lot["lean"]) for lot in lots)


def reading_prompt(body):
    hero = hero_of(body)
    _, _, foreign, forms = LOTS[lot_kind(hero)]
    lots = table_lots(body)
    question = clip(body.get("question"), 300)
    parts = [f"Вопрос гостя: «{question}»" if question else "Гость спрашивает, каким будет его день."]
    parts.append(
        "Имени гостя вы не знаете. Никогда не называйте его по имени и не обращайтесь по имени: "
        "говорите с гостем просто на «вы». Человека, о котором спрашивает гость, его именем тоже не называйте."
    )
    if MEET_ASK.search(question or ""):
        parts.append(
            "Вопрос про встречу с тем, кого гость ещё не встретил: этих отношений ещё нет, они только начнутся. "
            "Говорите о будущем — о том, что будет: «будет», «начнётся», «когда вы встретитесь». "
            "Не говорите «сейчас между вами» — про настоящее здесь говорить не о чем."
        )
    if lots:
        parts.append("")
        parts.append(f"На столе {count_phrase(len(lots), forms)}. Гость эти тексты уже прочитал:")
        parts.append(lot_lines(lots))
        roles = role_lines(lots, body)
        if roles:
            parts.append("")
            parts.append("Что значат позиции:")
            parts.append(roles)
    parts.append("")
    parts.append("Напишите только вывод. Форма такая: строка «Вывод.», под ней три или четыре предложения.")
    parts.append("Первое предложение — прямой ответ на вопрос гостя. Не повторяйте сам вопрос "
                "и не перефразируйте его: «Стоит ли начинать своё дело?» в ответе не пишите — "
                "начинайте сразу с ответа, например «Карты скорее говорят…», «По картам…».")
    parts.append("Дальше коротко почему так: опирайтесь на позиции, но своими словами, без дословных фраз из списка. "
                "Вывод — минимум три содержательных предложения: прямой ответ, почему так, шаг. "
                "Не сокращайте вывод до одной фразы и не копируйте формулировки позиций — скажите иначе.")
    parts.append(
        "Не перебирайте блоки по очереди: не «Вы такой, другой человек такой, между вами то-то», "
        "а сначала прямой ответ на вопрос, потом одна связная картина из всего стола. "
        "Не давайте по одному предложению на карту: три карты — это одна история, а не три отдельных тезиса. "
        "Связывайте: «сейчас обстоятельства такие, и из этого следует, что…», "
        "а не «первая карта говорит одно, вторая — другое». "
        "Если карты говорят о разном (одна о трудностях, другая о шансе), не противопоставляйте их "
        "и не давайте двух ответов сразу («не будет… если приложить усилия, будет»). Свяжите в одну фразу: "
        "«хоть карты показывают, что с деньгами в этом месяце будет туго, приложив усилия, можно добиться "
        "пополнения на счету». Эту связку скажите один раз — дальше другие мысли из расклада, не возвращайтесь "
        "к ней другими словами."
    )
    parts.append("Последнее предложение — один небольшой шаг, который можно сделать уже сейчас, "
                "связанный с вопросом: «Начните с малого шага сегодня, чтобы увеличить шансы на более "
                "значительное пополнение счета» — образец тона, а не дословная формула.")
    side = clip(body.get("side"), 400)
    if side:
        parts.append(f"По этому выбору колода уже сказала: {side} Скажите то же своими словами и не говорите обратное.")
    elif question and FORK.search(question):
        if meanings_choose(lots):
            parts.append("В текстах сторона уже названа. В первом предложении скажите её своими словами.")
        else:
            parts.append(
                "В текстах не сказано, уходить или оставаться. Не выбирайте сторону за гостя. "
                "Скажите, что расклад сторону не называет, и как принять решение. "
                "Называйте развилку кратко, как её задал гость: «понять — уйти или остаться»."
            )
    elif question and re.search(r"(?i)когда", question):
        parts.append(
            "На вопрос «когда» срок не называйте. Скажите, что время по картам не видно, и что видно вместо срока. "
            "Если гость спрашивает о будущей встрече, не описывайте нынешние отношения."
        )
    elif question and YESNO.search(question):
        parts.append(
            "Вопрос ждёт прямого ответа в первом предложении: да, нет или пока неясно, и сразу почему. "
            "Первое слово — вердикт: «Стоит…», «Не стоит…», «Скорее стоит…», «Скорее не стоит…», «Да,…», «Нет,…». "
            "Не начинайте с совета («прислушайтесь», «подумайте») и не с общих слов: сначала ясно — "
            "благоприятно или нет, потом пояснение. "
            "Не говорите «да», если по позиции, которая отвечает на вопрос, человек отдаляется, молчит или уходит. "
            "Карта здесь и есть ответ: не уходите в «решайте сами» и «выбор за вами» — так говорят только "
            "на развилках с «или». Имена карт, знаков и рун в выводе не пишите."
        )
    if not about_love(question):
        parts.append(
            "Вопрос гостя не про отношения. Ответьте на него как есть, перенеся смысл карт на тему вопроса: "
            "позиции здесь — про его ситуацию, а не про пару. Слова про отношения («между вами», «этот человек», "
            "«любовь») не используйте, если сам вопрос о другом."
        )
    parts.append(f"Не называйте {foreign}.")
    parts.append("Больше ничего не пишите: ни разбора по каждой позиции, ни списков, ни звёздочек.")
    return "\n".join(parts)


def followup_prompt(body):
    hero = hero_of(body)
    _, _, _, forms = LOTS[lot_kind(hero)]
    lots = table_lots(body)
    question = clip(body.get("question"), 300)
    follow = clip(body.get("followup"), 200)
    parts = []
    if question:
        parts.append(f"Первый вопрос гостя: «{question}»")
    parts.append(f"На столе {count_phrase(len(lots), forms)}, они те же:")
    parts.append(lot_lines(lots))
    thread = [item for item in (body.get("thread") or []) if isinstance(item, dict)][-2:]
    if thread:
        parts.append("")
        parts.append("Вы уже говорили с гостем:")
        for item in thread:
            asked = clip(item.get("q"), 200)
            said = re.sub(r"\s+", " ", clip(item.get("a"), 400))
            if asked and said:
                parts.append(f"Гость: «{asked}»")
                parts.append(f"Вы: «{said}»")
    parts.append("")
    parts.append(f"Теперь гость уточняет: «{follow}»")
    if MEET_ASK.search(f"{question} {follow}"):
        parts.append("Эти люди ещё не встретились: отвечайте о будущем, а не о настоящем.")
    parts.append("")
    parts.append(
        "Ответьте на уточнение тремя-четырьмя предложениями. Сначала прямой ответ, потом почему так, "
        "потом один небольшой шаг. Опирайтесь на то, что лежит на столе, и ничего нового не называйте. "
        "Без заголовков, списков и звёздочек."
    )
    parts.append(
        "Первое предложение отвечает именно на эти слова гостя, а не на первый вопрос. "
        "Не повторяйте слова уточнения дословно: «Если на новой работе будет хуже, это пока не видно» "
        "звучит плохо. Отвечайте сразу по сути или переформулируйте условие естественно: "
        "«вряд ли будет хуже», «по картам это близко». Не начинайте ответ с «Если…» — это эхо вопроса, "
        "и связка звучит несвязно: на «А что если прогорит?» не «Если прогореть…», а сразу по сути: "
        "«Прогореть здесь не грозит…», «Риск есть, но…». "
        "Если гость переспрашивает («о ком ты говоришь», «про что», «почему», «про какой»), начните с "
        "пояснения от первого лица: «я говорю о человеке, который…», «речь о разговоре, который…». "
        "Не говорите о себе в третьем лице: не «вы говорите о…», а «я говорю о…». "
        "Затем вернитесь к первому вопросу гостя. Не начинайте с общих слов вроде «это важно» или «смотрите»."
    )
    parts.append(
        "«По картам не видно» — только когда гость спрашивает о сроке или исходе («получится ли», «когда», "
        "«удастся ли»). На вопросы «а если», «сколько», «что для этого» отвечайте прямо по сути, без заглушек. "
        "Если гость называет условие («а если не найду работу», «а если цены вырастут»), оцените его мягко "
        "и конкретно, естественным порядком слов: «вряд ли на новой работе будет хуже», "
        "«ничего ужасного не случится», «она найдётся спустя время». Не начинайте с «если…, то…»: "
        "это перевернутый порядок. Если условие вне того, "
        "что показывает стол, скажите коротко: «карты этого не видят — по ним видно одно: …» и вернитесь "
        "к выводу расклада, не стройте предположений."
    )
    parts.append(
        "Если гость просит расширить («что меня держит», «почему так», «расскажи подробнее»), отвечайте шире, "
        "по-человечески: назовите естественные варианты, которые могут стоять за картой (интересные задачи, "
        "команда, привычный порядок, материальная стабильность), а не сжимайте карту в одну уже сказанную фразу. "
        "Если спрашивают «когда», срок не называйте, но привяжитесь к событию из расклада — «когда доведёте "
        "текущее дело до конца», «после того как сравните условия», — а не к абстрактной «готовности»."
    )
    parts.append(
        "Смотрите на форму уточнения. Вопрос («а что», «а если», «а как быть») — начинайте ответ сразу с сути, "
        "без вводных «в таком случае», «если так», «тогда». Такие вводные уместны только когда гость "
        "сделал утверждение или назвал условие («я останусь», «думаю уйти»)."
    )
    parts.append(
        "Отвечайте именно на то, что спросили: конкретный вопрос — конкретный ответ, а не общие слова по карте. "
        "Если по картам на вопрос видно не всё, всё равно отвечайте: судите по смыслу того, что на столе, "
        "и мягко обозначьте неуверенность («не вижу точно», «скажу осторожно»). "
        "Не отказывайтесь от ответа и не говорите, что карты молчат или не ответили."
    )
    parts.append(
        "Не ходите по позициям по очереди и не называйте их: ответьте цельно, опираясь на смысл того, "
        "что лежит на столе. Позиции — ваш источник, а не строительный материал ответа."
    )
    parts.append(
        "Свои прошлые слова не цитируйте: не «вы говорили, что…», не «я говорил, что…». Прошлый ответ — "
        "фон разговора, а источник ответа — карты. На вопросы «с чего начать», «как понять», «что делать» "
        "отвечайте через смысл того, что лежит на столе: «карты здесь говорят, что можно начать с чистого "
        "листа…» — без имени карты."
    )
    parts.append(
        "Не повторяйте предложения из своих прошлых ответов дословно: скажите иначе или добавьте "
        "то, чего ещё не говорили. Не размножайте смыслы: если уже сказали «предложение хорошее, "
        "ждать лучшего незачем», не добавляйте «оно может оказаться лучше, чем кажется» — одна мысль "
        "сказана, дальше другая. Совет подождать звучит естественно так: «Пусть всё идёт своим чередом. "
        "Не форсируйте события…». Если спрашивают, откуда придут деньги, называйте источник по смыслу "
        "карт и меняйте его от расклада к раскладу: премия, возврат долга, подарок, дело, которое уже "
        "начато, — а не всегда «новая работа или дополнительный заработок»."
    )
    if not about_love(question, body.get("followup")):
        parts.append(
            "Вопрос гостя не про отношения: отвечайте на его тему и не используйте слова про отношения, "
            "если в вопросе их нет."
        )
    return "\n".join(parts)


def tidy(text):
    """Убирает разметку, которую модель добавляет от себя."""
    out = str(text or "").replace("\r", "")
    out = out.replace("*", "").replace("#", "").replace("`", "")
    out = re.sub(r"(?m)^[ \t]*(?:[-•–—]|\d+[.)])[ \t]+", "", out)
    out = re.sub(r"(?i)(?<!\n)[ \t]*(?=(?:Карта|Знак|Руна)[ \t]*:)", "\n", out)
    out = LABEL.sub("", out)
    return out.strip()


def flat(text):
    out = re.sub(r"\s+", " ", str(text or "")).strip()
    return out.strip("\"'")


def norm(text):
    return re.sub(r"[^а-яa-z0-9 ]", "", str(text or "").lower().replace("ё", "е")).strip()


def split_reply(speech, lots):
    """Режет ответ на блоки по столу и вывод. Блок, которого модель не дала, остаётся пустым."""
    text = tidy(speech)
    verdict = None
    for match in VERDICT.finditer(text):
        verdict = match
    if verdict:
        head = text[:verdict.start()]
        note = flat(text[verdict.end():])
        note = re.sub(r"(?i)\s*Вывод[ \t]*[.:]?\s*$", "", note).strip()
    else:
        head, note = text, ""
    bodies = [""] * len(lots)
    marks = list(HEAD.finditer(head))
    free = list(range(len(lots)))
    for index, match in enumerate(marks):
        end = marks[index + 1].start() if index + 1 < len(marks) else len(head)
        title = match.group(1)
        after = head[match.end():end]
        pieces = DASH.split(title, maxsplit=1)
        named = norm(pieces[1] if len(pieces) > 1 else title)
        role = norm(pieces[0]) if len(pieces) > 1 else ""
        slot = None
        for candidate in free:
            key = norm(lots[candidate]["name"])
            if key and (named == key or named.startswith(key + " ")):
                slot = candidate
                break
        if slot is None and role:
            for candidate in free:
                if norm(lots[candidate]["role"]) == role:
                    slot = candidate
                    break
        if slot is None:
            # Имени со стола в заголовке нет: блок про чужую карту, его не берём.
            continue
        free.remove(slot)
        extra = ""
        key = norm(lots[slot]["name"])
        if named != key and len(pieces) > 1:
            # Модель дописала текст в строку заголовка: «Карта: Вы — Маг. У вас всё есть».
            cut = re.search(r"[.!?…]\s+", pieces[1])
            extra = pieces[1][cut.end():] if cut else ""
        bodies[slot] = flat(f"{extra} {after}")
    if not marks and len(lots) == 1 and head.strip():
        bodies[0] = flat(head)
    return bodies, note


def phrase_words(text):
    return [word for word in norm(text).split() if len(word) >= 2]


SPEAKS = re.compile(r"(?i)(?<![а-яё])(?:говорит|показывает|советует|предупреждает|отвечает|просит)(?![а-яё])")
ABOUT_SOMEONE = re.compile(
    r"(?i)(?:человек|отношен|люб|партн|муж|жен|бывш|друг|семь|мам|пап|сын|доч|брат|сестр|начальн|шеф|коллег)"
)


def mentions_lot(sentence, lots):
    """В выводе не называют карту, знак или руну по имени. Обычное слово из названия знака — можно."""
    words = set(norm(sentence).split())
    for lot in lots:
        parts = [part for part in norm(lot["name"]).split() if part]
        if len(parts) >= 2 and all(part in words for part in parts):
            return True
        if len(parts) == 1 and parts[0] in words and SPEAKS.search(sentence):
            return True
    return False


def head_without_verb(sentence):
    """«Перемены к лучшему, но…» — обрывок без глагола."""
    parts = re.split(r"(?i),\s*но\b", sentence, maxsplit=1)
    if len(parts) < 2 or grammar.MORPH is None:
        return False
    words = WORD.findall(parts[0])
    if not (2 <= len(words) <= 5):
        return False
    return not any(
        parse.tag.POS in ("VERB", "INFN", "PRED")
        for word in words
        for parse in grammar.MORPH.parse(word.lower())
    )


def answers_yesno(question, verdict):
    if not question or not YESNO.search(question):
        return True
    return bool(YESNO_ANSWER.search(verdict or ""))


def answers_when(question, verdict):
    """На «когда» нужен прямой отказ называть срок, а не история про нынешние отношения."""
    if not question or not re.search(r"(?i)(?<![а-яё])когда(?![а-яё])", question):
        return True
    return bool(re.search(r"(?i)срок|время|не\s+видн|заранее|когда\s+именно", verdict or ""))


def echoes(sentence, lots):
    """Четыре слова подряд уже были в тексте, который гость прочитал."""
    said = phrase_words(sentence)
    if len(said) < 4:
        return False
    windows = {" ".join(said[index:index + 4]) for index in range(len(said) - 3)}
    for lot in lots:
        prior = phrase_words(lot["lean"])
        for index in range(len(prior) - 3):
            if " ".join(prior[index:index + 4]) in windows:
                return True
    return False


def sentence_flaw(sentence, body, allow, known, names, before=""):
    """Почему предложение нельзя показать гостю. Пустая строка — можно."""
    if LATIN_MIX.search(sentence):
        return "typo"
    guest = GUEST_META.search(sentence)
    if guest and guest.group(0).lower().replace("ё", "е") not in set(allow):
        return "meta"
    question = clip(body.get("question"), 300)
    roles = " ".join(lot["role"] for lot in table_lots(body))
    about = known or ABOUT_SOMEONE.search(question) or "Другой" in roles or "между вами" in roles
    if re.search(r"(?i)эт(?:от|ого|ому|им)\s+человек", sentence) and not about:
        return "meta"
    if head_without_verb(sentence):
        return "stub"
    flaws = grammar.sentence_flaws(sentence, allow, known, before)
    if flaws:
        return flaws[0][0]
    if META.search(sentence):
        return "meta"
    if HARSH.search(sentence):
        return "harsh"
    if PROMISE.search(sentence):
        return "promise"
    if DATE.search(sentence) and not DATE.search(clip(body.get("question"), 300)):
        return "date"
    if lot_kind(hero_of(body)) == "card":
        hit = FOREIGN_CARD.search(sentence)
        if hit and norm(hit.group(0)) not in names:
            return "foreign"
    for hit in NAMED_LOT.finditer(sentence):
        if norm(hit.group(1)) not in names:
            return "foreign"
    # Позиции расклада в ответе не называют: гость читает смысл, а не конструкцию стола.
    roles = {norm(lot["role"]) for lot in table_lots(body)}
    for hit in ROLE_QUOTED.finditer(sentence):
        if norm(hit.group(1)) in roles:
            return "meta"
    head_role = ROLE_HEAD.match(sentence.strip())
    if head_role and norm(head_role.group(0).rstrip(".,:—– ")) in roles:
        return "meta"
    if re.match(r"(?i)^вы\s+[—–]\s", sentence.strip()) and "вы" in roles:
        return "meta"
    if re.match(r"(?i)^на\s+этот\s+вопрос(?![а-яё])", sentence.strip()):
        return "meta"
    if not about_love(question, body.get("followup")) and OFFTOPIC_WORDS.search(sentence):
        return "meta"
    if MEET_ASK.search(question or "") and re.search(
        r"(?i)(?:сейчас|пока\s+что)[^.!?]{0,30}между\s+вами|между\s+вами[^.!?]{0,30}(?:сейчас|пока\s+что)", sentence
    ):
        return "meta"
    return ""


def guest_name_miss(sentence, name):
    """Имя гостя запрещено в раскладе: любое вхождение вырезается, даже обращение."""
    if not name:
        return ""
    name_words = WORD.findall(name)
    forms = [w.lower().replace("ё", "е") for w in name_words if len(w) >= 2]
    if not forms:
        return ""
    raw = sentence.strip()
    low = raw.lower().replace("ё", "е")
    for form in forms:
        for hit in re.finditer(r"(?<![а-яё])" + re.escape(form) + r"(?![а-яё])", low):
            return raw[hit.start():hit.end()]
    return ""


def clean_block(text, body, allow, known, names, lots=(), echoes_on=False):
    """Блок без негодных предложений и число убранных."""
    kept = []
    dropped = 0
    before = ""
    guest = clip(body.get("name"), 40)
    for sentence in grammar.split_sentences(text):
        if len(sentence) < 3:
            continue
        flawed = sentence_flaw(sentence, body, allow, known, names, before)
        if not flawed and guest_name_miss(sentence, guest):
            flawed = "guest"
        if not flawed and echoes_on and mentions_lot(sentence, lots):
            flawed = "name"
        if not flawed and echoes_on and echoes(sentence, lots):
            flawed = "echo"
        if flawed:
            dropped += 1
        elif sentence.rstrip("»\")")[-1:] not in tuple(".!?…"):
            # Оборванный хвост: модели не хватило места.
            dropped += 1
        else:
            kept.append(sentence)
        before = sentence
    return " ".join(kept).strip(), dropped


def verdict_text(speech, lots):
    """Вывод модели. Если подписи «Вывод» нет, берётся весь ответ: разбор позиций мы не просим."""
    bodies, note = split_reply(speech, lots)
    if note:
        return note
    joined = flat(" ".join(body for body in bodies if body))
    return joined or flat(tidy(speech))


def judge(speech, body):
    """Разбирает вывод. Тексты позиций остаются колоды: их гость уже читает, модель их не переписывает."""
    lots = table_lots(body)
    allow = allowed_words(body)
    known = other_known(body) or people_known(body)
    names = {norm(lot["name"]) for lot in lots}
    verdict, dropped = clean_block(say_cards(verdict_text(speech, lots)), body, allow, known, names, lots, echoes_on=True)
    # Модель иногда ставит подпись «Вывод:» второй раз в середине текста.
    verdict = re.sub(r"(?i)(?<=[.!?…]\s)вывод\s*[.:](?=\s)", "", verdict)
    # На вопрос «стоит ли» без развилки уклончивость недопустима: «решайте сами» вырезается.
    question = clip(body.get("question"), 300)
    if YESNO.search(question) and not FORK.search(question):
        evasive = re.compile(r"(?i)(?<![а-яё])(?:решайте\s+сами|сами\s+решайте|выбор\s+за\s+вами|решение\s+за\s+вами)(?![а-яё])")
        kept, cut = [], 0
        for s in grammar.split_sentences(verdict):
            if evasive.search(s):
                cut += 1
                continue
            kept.append(s)
        if cut:
            verdict = " ".join(kept)
            dropped += 2 * cut
    question = clip(body.get("question"), 300)
    if (
        len(grammar.split_sentences(verdict)) < 2
        or not answers_yesno(question, verdict)
        or not answers_when(question, verdict)
    ):
        verdict = ""
    items = [{"role": lot["role"], "name": lot["name"], "body": lot["lean"]} for lot in lots]
    return {"items": items, "note": f"Вывод. {verdict}" if verdict else "", "score": dropped + (0 if verdict else 4)}


def shaped(result, body):
    mark = lot_word(hero_of(body))
    parts = [f"{mark}: {item['role']} — {item['name']}\n{item['body']}" for item in result["items"] if item["body"]]
    if result["note"]:
        parts.append(result["note"])
    out = {"ok": True, "items": result["items"], "speech": "\n\n".join(parts)}
    if result["note"]:
        out["note"] = result["note"]
    return out


def attempts(ask, score_of, started=None, tries=None):
    """Спрашивает модель до трёх раз и возвращает лучший разбор. Первая ошибка сети идёт наружу.

    tries=1 — один запрос. Так зовут запасную модель, чтобы гость не ждал вторую серию.
    """
    started = started if started is not None else time.monotonic()
    best = None
    total = ATTEMPTS if tries is None else tries
    for index in range(total):
        try:
            speech = ask(TEMPERATURES[min(index, len(TEMPERATURES) - 1)])
        except Exception:
            if best is None:
                raise
            break
        result = score_of(speech) if speech else None
        if result and (best is None or result["score"] < best["score"]):
            best = result
        if best and best["score"] <= GOOD_ENOUGH:
            break
        if time.monotonic() - started > RETRY_BUDGET:
            break
    return best


def reading(body, complete, tries=None):
    """Ответ на расклад. None — модель ничего годного не сказала, гость видит текст колоды."""
    if not clip(body.get("question"), 300) and not table_lots(body):
        return None
    system = system_prompt(body)
    user = reading_prompt(body)
    best = attempts(
        lambda temperature: complete(user, READING_TOKENS, system=system, temperature=temperature),
        lambda speech: judge(speech, body),
        tries=tries,
    )
    if not best or not best["note"]:
        return None
    return shaped(best, body)


def judge_followup(speech, body):
    allow = allowed_words(body)
    known = other_known(body) or people_known(body)
    names = {norm(lot["name"]) for lot in table_lots(body)}
    text = tidy(speech)
    text = VERDICT.sub("", text)
    text = HEAD.sub("", text)
    text = strip_lead_ins(flat(text), clip(body.get("followup"), 200))
    text = say_cards(text)
    clean, dropped = clean_block(text, body, allow, known, names, table_lots(body), echoes_on=True)
    if not WHENISH.search(clip(body.get("followup"), 200)):
        kept = [s for s in grammar.split_sentences(clean) if not FILLER_SEE.search(s)]
        clean = " ".join(kept)
    # Модель цитирует свой прошлый ответ вместо того, чтобы опираться на карты: «вы говорите, что…».
    self_quote = re.compile(r"(?i)^\s*(?:вы\s+(?:говорите|говорили|сказали)\s*,?\s*что|я\s+говорил[аи]?\s*,?\s*что)")
    clean = " ".join(s for s in grammar.split_sentences(clean) if not self_quote.match(s))
    # Эхо условия: на «А что если прогорит?» модель начинает «Если прогореть…» — режем такие предложения.
    if re.search(r"(?i)(?<![а-яё])если(?![а-яё])", clip(body.get("followup"), 200)):
        follow_words = {norm(w) for w in WORD.findall(clip(body.get("followup"), 200)) if len(norm(w)) >= 4}
        kept = []
        for s in grammar.split_sentences(clean):
            if re.match(r"(?i)^\s*если(?![а-яё])", s) and follow_words & {norm(w) for w in WORD.findall(s)}:
                continue
            kept.append(s)
        clean = " ".join(kept)
    said = " ".join(
        re.sub(r"\s+", " ", clip(item.get("a"), 400))
        for item in (body.get("thread") or [])
        if isinstance(item, dict)
    )
    prev = {norm(s) for s in grammar.split_sentences(said) if len(norm(s)) > 35}
    if prev:
        clean = " ".join(s for s in grammar.split_sentences(clean) if norm(s) not in prev)
    enough = len(grammar.split_sentences(clean)) >= 2
    return {"speech": clean if enough else "", "score": dropped + (0 if enough else 6)}


def followup(body, complete, tries=None):
    """Ответ на уточнение. Пустая строка — говорит колода."""
    system = system_prompt(body)
    user = followup_prompt(body)
    best = attempts(
        lambda temperature: complete(user, FOLLOW_TOKENS, system=system, temperature=temperature),
        lambda speech: judge_followup(speech, body),
        tries=tries,
    )
    return best["speech"] if best else ""
