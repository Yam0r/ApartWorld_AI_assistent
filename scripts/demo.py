"""Readable end-to-end demo: incoming email -> what the assistant did.

    python -m uv run python scripts/demo.py                 # built-in sample email
    python -m uv run python scripts/demo.py "your email text"

Uses the real LLM from .env and the test apartments; nothing is stored.
"""

import sys
from datetime import datetime

from apartworld_ai_assistent.inventory import load_inventory
from apartworld_ai_assistent.llm import LlmError, OpenAiCompatibleClient
from apartworld_ai_assistent.pipeline import RequestStatus, handle_email

SAMPLE = ("Здравствуйте! Нас будет 2-3 человека, нам нужно жильё с 10 по 13 марта, "
          "желательно район Смихов или что-то рядом.")

# The test calendars in data/units.json were "updated" at this moment.
DEMO_NOW = datetime(2026, 11, 19, 12, 0)

STATUS = {
    RequestStatus.READY: "Готов ответ клиенту с проверенными вариантами",
    RequestStatus.NEEDS_INFO: "Не хватает данных: ассистент задаёт вопрос клиенту",
    RequestStatus.NO_OPTIONS: "Свободных вариантов нет: вежливый ответ клиенту",
    RequestStatus.MANUAL_REVIEW: "Передано сотруднику",
}
REASONS = {
    "large_group": "большая группа — нужен пакет из нескольких квартир",
    "only_unverified_options": "подходят только квартиры, которые надо проверить вручную",
}
PROXIMITY = {"requested": "запрошенный район", "nearby": "рядом", "other": "другой район"}


def line(title: str) -> None:
    print(f"\n━━━ {title} " + "━" * max(0, 60 - len(title)))


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    email = sys.argv[1] if len(sys.argv) > 1 else SAMPLE
    try:
        llm = OpenAiCompatibleClient.from_env()
    except LlmError as e:
        print(f"Config error: {e}")
        return 1

    line("Письмо клиента")
    print(email)

    result = handle_email(email, llm, load_inventory(), today=DEMO_NOW.date(), now=DEMO_NOW)

    if result.request:
        r = result.request
        line("Что понял ассистент")
        print(f"Даты:     {r.check_in:%d.%m.%Y} – {r.check_out:%d.%m.%Y}")
        print(f"Гостей:   {r.guests}")
        print(f"Язык:     {r.language}")
        if r.preferences:
            print(f"Пожелания: {', '.join(r.preferences)}")
        if r.client_name:
            print(f"Имя:      {r.client_name}")

    line("Результат")
    print(STATUS[result.status])
    if result.reason:
        print(f"Причина: {REASONS.get(result.reason, result.reason)}")
    if result.missing:
        print("Не хватает: " + ", ".join(result.missing))

    if result.status == RequestStatus.MANUAL_REVIEW and result.offers:
        line("Для сотрудника: свободные квартиры")
        for o in result.offers:
            where = PROXIMITY.get(o.proximity or "", "")
            print(f"  мест: {o.max_guests:>2}   {o.name} — {o.district}  ({where})")
        guests = result.request.guests if result.request else 0
        total = sum(o.max_guests or 0 for o in result.offers)
        close = sum(o.max_guests or 0 for o in result.offers if o.proximity in ("requested", "nearby"))
        print(f"\nПодсказка: группа — {guests} чел.; свободных квартир: {len(result.offers)}, "
              f"мест всего: {total} ({'хватит' if total >= guests else 'НЕ хватит'}).")
        if any(o.proximity for o in result.offers):
            print(f"В запрошенном районе и рядом мест: {close} "
                  f"({'хватит' if close >= guests else 'нужен ещё район'}).")

    if result.reply_text:
        title = "Черновик ответа клиенту" if result.status == RequestStatus.MANUAL_REVIEW else "Ответ клиенту"
        line(title)
        print(result.reply_text)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
