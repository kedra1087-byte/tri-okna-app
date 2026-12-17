# -*- coding: utf-8 -*-
"""Автоответчик поддержки «Три окна».

Читает непрочитанные письма на tri.okna.support@gmail.com (включая «Спам» —
свежий ящик туда иногда отправляет письма пользователей), классифицирует по
templates.json и отправляет автоответ (SMTP). Письма-эскалации копятся в
escalations.md для личного ответа Юли.

Метки Gmail (статусы):
- «Эскалация» — письмо ждёт личного ответа Юли;
- «Решено» — категория с полным автоответом, либо эскалация, на которую Юля
  ответила вручную (б_detected по папке «Отправленные»: в ветке есть исходящее
  письмо без служебного заголовка Auto-Submitted);
- «Бэклог текстов» — замечания к текстам карт.

Использование:
    python support_bot.py            # обычный прогон с отправкой
    python support_bot.py --dry-run  # только классификация и лог, без отправки

Защита от петель: не отвечает на письма от самого ящика, с заголовком
Auto-Submitted, от mailer-daemon и системных адресов Google.
Состояние обработанных писем — файл processed.json.
"""
import argparse
import base64
import datetime
import email
import email.header
import email.utils
import imaplib
import json
import os
import re
import smtplib
import sys
from email.message import EmailMessage

BASE = os.path.dirname(os.path.abspath(__file__))
SECRETS = os.path.join(BASE, "secrets.json")
TEMPLATES = os.path.join(BASE, "templates.json")
PROCESSED = os.path.join(BASE, "processed.json")
LOG_DIR = os.path.join(BASE, "log")
ESCALATIONS = os.path.join(BASE, "escalations.md")

# Папки, которые проверяем. «Спам» у Gmail в русской локали (UTF-7).
FOLDERS = ["INBOX", "[Gmail]/&BCEEPwQwBDw-"]
SENT_FOLDER = "[Gmail]/&BB4EQgQ,BEAEMAQyBDsENQQ9BD0ESwQ1-"  # Отправленные
LABEL_ESCALATION = "Эскалация"
LABEL_RESOLVED = "Решено"
LABEL_BACKLOG = "Бэклог текстов"
LABEL_SYSTEM = "Служебные"


def encode_utf7(s):
    """IMAP modified UTF-7 для русских имён меток и папок."""
    res, buf = [], []

    def flush():
        if buf:
            b = "".join(buf).encode("utf-16-be")
            res.append("&" + base64.b64encode(b).decode().replace("/", ",").rstrip("=") + "-")
            buf.clear()

    for ch in s:
        if ch == "&":
            flush()
            res.append("&-")
        elif ord(ch) < 0x20 or ord(ch) > 0x7E:
            buf.append(ch)
        else:
            flush()
            res.append(ch)
    flush()
    return "".join(res)


def decode_header(value):
    parts = email.header.decode_header(value or "")
    out = []
    for text, enc in parts:
        if isinstance(text, bytes):
            try:
                out.append(text.decode(enc or "utf-8", errors="replace"))
            except LookupError:
                out.append(text.decode("utf-8", errors="replace"))
        else:
            out.append(text)
    return "".join(out)


def load_json(path, default):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def classify(body_text, categories):
    low = body_text.lower()
    best, best_hits = None, 0
    for cat in categories:
        hits = sum(1 for kw in cat["keywords"] if kw in low)
        if hits > best_hits:
            best, best_hits = cat, hits
    return best


def build_reply(category, fallback, signature, raw_subject, msg_id):
    tpl = category or fallback
    kind = "confirm" if tpl.get("escalate") else "reply"
    text = tpl[kind].strip() + "\n\n" + signature
    out = EmailMessage()
    out["From"] = SECRETS_DICT["login"]
    subj = raw_subject.strip()
    # Пустую тему не выдумываем: ответ без темы склеивается с письмом в цепочку,
    # а "Re: (без темы)" — нет.
    out["Subject"] = ("Re: " + subj) if subj and not subj.lower().startswith("re:") else subj
    if msg_id:
        out["In-Reply-To"] = msg_id
        out["References"] = msg_id
    out["Auto-Submitted"] = "auto-replied"
    out.set_content(text, subtype="plain", charset="utf-8")
    return out, tpl, text


SECRETS_DICT = {}


def auto_close_escalations(imap, log_lines):
    """Эскалации, на которые Юля ответила вручную, → «Решено».

    Критерий: в ветке (X-GM-THRID) есть исходящее письмо из «Отправленных»
    без служебного заголовка Auto-Submitted (т.е. не автоответ бота),
    позже входящего письма.
    """
    esc_enc = encode_utf7(LABEL_ESCALATION)
    res_enc = encode_utf7(LABEL_RESOLVED)
    targets = {}  # thread_id -> (folder, mid, date)
    for folder in FOLDERS:
        imap.select(folder)
        _, data = imap.search(None, "X-GM-LABELS", esc_enc)
        for mid in data[0].split():
            _, d = imap.fetch(mid, "(X-GM-THRID INTERNALDATE)")
            row = d[0]
            raw = row[1] if isinstance(row, tuple) else row
            raw_s = raw.decode(errors="replace") if isinstance(raw, bytes) else str(raw)
            tid = re.search(r"X-GM-THRID (\d+)", raw_s)
            idate = re.search(r"INTERNALDATE \"([^\"]+)\"", raw_s)
            if not tid:
                continue
            date = imaplib.Internaldate2tuple(idate.group(1).encode()) if idate else None
            targets[tid.group(1)] = (folder, mid, date)

    if not targets:
        return

    imap.select(SENT_FOLDER)
    for tid, (folder, mid, in_date) in targets.items():
        _, data = imap.search(None, "X-GM-THRID", tid)
        answered = False
        for smid in data[0].split():
            _, d = imap.fetch(smid, "(BODY.PEEK[HEADER.FIELDS (AUTO-SUBMITTED DATE)])")
            head = d[0][1].decode(errors="replace") if isinstance(d[0], tuple) else ""
            if "auto-replied" in head.lower():
                continue  # это автоответ бота, не ручной ответ Юли
            dm = re.search(r"^Date:\s*(.+)$", head, re.M)
            sdate = email.utils.parsedate_to_datetime(dm.group(1)) if dm else None
            if sdate and in_date:
                a = sdate.timestamp()
                b = datetime.datetime(*in_date[:6]).timestamp()
                if a > b:
                    answered = True
                    break
        if answered:
            imap.select(folder)
            imap.store(mid, "+X-GM-LABELS", f'("{res_enc}")')
            imap.store(mid, "-X-GM-LABELS", f'("{esc_enc}")')
            log_lines.append(f"\n## AUTO-RESOLVED эскалация закрыта ответом (message {mid}, folder {folder})")
            print(f"Эскалация {mid} закрыта (Юля ответила)")


def main():
    global SECRETS_DICT
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="не отправлять письма")
    args = parser.parse_args()

    secrets = load_json(SECRETS, None)
    templates = load_json(TEMPLATES, None)
    if not secrets or not templates:
        sys.exit("Нет secrets.json или templates.json рядом со скриптом")
    SECRETS_DICT = secrets

    today = datetime.date.today().isoformat()
    os.makedirs(LOG_DIR, exist_ok=True)
    log_path = os.path.join(LOG_DIR, today + ".md")
    processed = load_json(PROCESSED, {"ids": []})
    done_ids = set(processed.get("ids", []))

    log_lines = [f"# Прогон {datetime.datetime.now().isoformat(timespec='seconds')}"
                 + (" (dry-run)" if args.dry_run else "")]
    escalations_added = []

    imap = imaplib.IMAP4_SSL(secrets["imap_host"], secrets["imap_port"])
    imap.login(secrets["login"], secrets["app_password"].replace(" ", ""))

    sent = 0
    smtp = None

    def handle(mid, folder):
        nonlocal sent, smtp
        status, msg_data = imap.fetch(mid, "(BODY.PEEK[])")
        raw = msg_data[0][1]
        msg = email.message_from_bytes(raw)

        msg_id = decode_header(msg.get("Message-ID", ""))
        if msg_id and msg_id in done_ids:
            return
        if msg_id and not args.dry_run:
            # сразу помечаем как обработанное — иначе каждый прогон
            # отвечает на одно и то же письмо заново
            done_ids.add(msg_id)
        frm_raw = decode_header(msg.get("From", ""))
        frm = email.utils.parseaddr(frm_raw)[1].lower()
        if frm == secrets["login"].lower():
            return  # защита от петель: свои письма
        if msg.get("Auto-Submitted"):
            return
        if msg.get("List-Id") or "mailer-daemon" in frm:
            return
        if frm.endswith("@accounts.google.com") or frm.endswith("@google.com"):
            # системные письма Google — в метку «Служебные», из входящих убираем
            sys_subject = decode_header(msg.get("Subject", "(без темы)"))
            if not args.dry_run:
                imap.store(mid, "+X-GM-LABELS", f'("{encode_utf7(LABEL_SYSTEM)}")')
                imap.store(mid, "+FLAGS", "\\Seen")
            log_lines.append(f"\n## SYSTEM {frm}\n- Тема: {sys_subject}\n- Системное письмо — метка «Служебные».")
            return

        raw_subject = decode_header(msg.get("Subject", ""))
        subject = raw_subject or "(без темы)"

        body_text = ""
        if msg.is_multipart():
            for part in msg.walk():
                ctype = part.get_content_type()
                if ctype == "text/plain" and part.get_content_disposition() != "attachment":
                    payload = part.get_payload(decode=True) or b""
                    body_text += payload.decode(part.get_content_charset() or "utf-8",
                                                errors="replace")
        else:
            payload = msg.get_payload(decode=True) or b""
            body_text = payload.decode(msg.get_content_charset() or "utf-8", errors="replace")
        if not body_text.strip():
            # попробуем HTML-часть, вырезав теги — вдруг текст только там
            html = ""
            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == "text/html":
                        payload = part.get_payload(decode=True) or b""
                        html = payload.decode(part.get_content_charset() or "utf-8",
                                              errors="replace")
                        break
            body_text = re.sub(r"<[^>]+>", " ", html)
        elif "<" in body_text and ">" in body_text and re.search(r"<[a-z!/][^>]*>",
                                                                body_text, re.I):
            # письмо целиком в HTML без текстовой части — тоже чистим теги
            body_text = re.sub(r"<[^>]+>", " ", body_text)

        cat = classify(subject + "\n" + body_text, templates["categories"])
        cat_id = cat["id"] if cat else "fallback"

        # Чистая благодарность (короткая, без вопроса) — не отвечаем шаблоном,
        # чтобы человек не получал «ответим в течение 48 часов» на «спасибо».
        low_body = body_text.strip().lower()
        is_thanks = (len(low_body) < 200 and "?" not in body_text
                     and "?" not in subject and re.match(
                         r"^(спасибо|благодарю|спс|большое спасибо|спасибо большое|всё работает|все работает)",
                         low_body))

        if is_thanks:
            if not args.dry_run:
                imap.store(mid, "+X-GM-LABELS", f'("{encode_utf7(LABEL_RESOLVED)}")')
            log_lines.append(f"\n## THANKS {frm}\n- Папка: {folder}\n- Тема: {subject}"
                             f"\n- Короткая благодарность без вопроса — ответ не отправляем.")
        else:
            out, tpl, text = build_reply(cat, templates["fallback"],
                                         templates["signature"], raw_subject, msg_id)
            out["To"] = frm

            status_mark = "DRY" if args.dry_run else "SENT"
            log_lines.append(f"\n## {status_mark} {frm}\n- Папка: {folder}\n- Тема: {subject}"
                             f"\n- Категория: {cat_id}"
                             f"{', эскалация' if tpl.get('escalate') else ''}\n- Текст:\n\n{text}")

            # Метка-статус
            if cat_id == "reading_strange":
                label = encode_utf7(LABEL_BACKLOG)
            elif tpl.get("escalate"):
                label = encode_utf7(LABEL_ESCALATION)
            else:
                label = encode_utf7(LABEL_RESOLVED)
            if not args.dry_run:
                imap.store(mid, "+X-GM-LABELS", f'("{label}")')

            if not args.dry_run:
                if smtp is None:
                    smtp = smtplib.SMTP_SSL(secrets["smtp_host"], secrets["smtp_port"])
                    smtp.login(secrets["login"], secrets["app_password"].replace(" ", ""))
                smtp.send_message(out)
                sent += 1

            if tpl.get("escalate"):
                escalations_added.append((frm, subject, cat_id, body_text.strip()[:500]))

        if not args.dry_run:
            imap.store(mid, "+FLAGS", "\\Seen")
            if folder != "INBOX":
                imap.copy(mid, "INBOX")
                imap.store(mid, "+FLAGS", "\\Deleted")

    for folder in FOLDERS:
        imap.select(folder)
        # Берём все свежие письма и отсекаем уже обработанные по processed.json —
        # Google иногда доставляет письма сразу прочитанными, и поиск только
        # по непрочитанным их пропускает.
        since = (datetime.date.today() - datetime.timedelta(days=30)).strftime("%d-%b-%Y")
        status, data = imap.search(None, "SINCE", since)
        ids = data[0].split()
        print(f"{folder}: к проверке {len(ids)}")
        for mid in ids:
            handle(mid, folder)
        if folder != "INBOX":
            imap.expunge()

    if not args.dry_run:
        auto_close_escalations(imap, log_lines)

    if smtp is not None:
        smtp.quit()
    imap.close()
    imap.logout()

    processed["ids"] = list(done_ids)[-2000:]
    save_json(PROCESSED, processed)

    with open(log_path, "a", encoding="utf-8") as f:
        f.write("\n\n".join(log_lines) + "\n\n")

    if escalations_added:
        with open(ESCALATIONS, "a", encoding="utf-8") as f:
            f.write(f"\n\n## {today} {datetime.datetime.now().isoformat(timespec='seconds')}\n")
            for frm, subj, cid, body in escalations_added:
                f.write(f"\n### От: {frm} — [{cid}]\n**Тема:** {subj}\n\n{body}\n\n---\n")

    print(f"Отправлено ответов: {sent}, эскалаций: {len(escalations_added)}")
    print(f"Лог: {log_path}")


if __name__ == "__main__":
    main()
