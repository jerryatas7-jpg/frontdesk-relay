"""FrontDesk Relay dialogue core.

Deterministic slot-filling booking agent for bilingual (EN/中文) small
businesses. The core is transport-agnostic: Twilio Conversation Relay
feeds it transcribed caller utterances, and it returns text to speak.
An optional LLM fallback (OpenAI-compatible API) answers free-form FAQ
questions when OPENAI_API_KEY is set; booking flow never depends on it,
so the demo works in mock mode with no keys at all.
"""
from __future__ import annotations

import json
import os
import re
import urllib.request
from dataclasses import dataclass, field

SERVICES = {
    "haircut": ("Haircut", "剪发", 35),
    "consultation": ("Consultation", "咨询", 0),
    "table": ("Table reservation", "订桌", 0),
    "checkup": ("Checkup", "体检预约", 60),
}
SERVICE_ALIASES = {
    "haircut": "haircut", "hair cut": "haircut", "剪发": "haircut", "理发": "haircut",
    "consultation": "consultation", "consult": "consultation", "咨询": "consultation",
    "table": "table", "dinner": "table", "订桌": "table", "订位": "table",
    "checkup": "checkup", "check-up": "checkup", "体检": "checkup",
}
HANDOFF_WORDS = ("human", "agent please", "real person", "人工", "转人工", "真人")
CANCEL_WORDS = ("cancel", "never mind", "nevermind", "取消", "不用了", "算了")


def detect_lang(text: str) -> str:
    return "zh" if re.search(r"[\u4e00-\u9fff]", text) else "en"


@dataclass
class Session:
    lang: str = "en"
    service: str | None = None
    when: str | None = None
    name: str | None = None
    phone: str | None = None
    awaiting: str | None = None
    done: bool = False
    handoff: bool = False
    history: list = field(default_factory=list)

    def booking(self) -> dict | None:
        if not (self.service and self.when and self.name):
            return None
        en, zh, price = SERVICES[self.service]
        return {"service": en, "service_zh": zh, "price_usd": price,
                "when": self.when, "name": self.name, "phone": self.phone,
                "lang": self.lang}


class FrontDeskAgent:
    """One instance per call. reply(utterance) -> text to speak."""

    def __init__(self, business: str = "Lotus Studio"):
        self.business = business
        self.s = Session()

    def greeting(self) -> str:
        return (f"Thanks for calling {self.business}! I can book a haircut, "
                "a consultation, a table, or a checkup. "
                "您也可以直接说中文。What would you like to book?")

    def _t(self, en: str, zh: str) -> str:
        return zh if self.s.lang == "zh" else en

    def reply(self, utterance: str) -> str:
        text = (utterance or "").strip()
        self.s.history.append(text)
        if text:
            self.s.lang = detect_lang(text)
        low = text.lower()

        if any(w in low for w in HANDOFF_WORDS):
            self.s.handoff = True
            return self._t("Of course — connecting you to a human now. "
                           "Your details so far will be passed along.",
                           "好的，正在为您转接人工，刚才的信息会一并转过去。")
        if any(w in low for w in CANCEL_WORDS) and not self.s.done:
            self.s = Session(lang=self.s.lang)
            return self._t("No problem, I've cleared that. "
                           "What else can I help with?",
                           "好的，已经取消。还需要我帮您什么？")

        # FAQ intents that don't disturb slot filling
        if re.search(r"price|cost|how much|多少钱|价格|收费", low):
            lines = [f"{en} ${p}" if p else f"{en} free"
                     for en, zh, p in SERVICES.values()]
            return self._t("Our prices: " + ", ".join(lines) + ". "
                           "Which would you like to book?",
                           "价格是：剪发35美元，咨询和订桌免费，体检60美元。"
                           "您想预约哪一项？")
        if re.search(r"hours|open|close|几点|营业|开门", low):
            return self._t("We're open Tuesday to Sunday, 9 AM to 8 PM. "
                           "What would you like to book?",
                           "我们周二到周日营业，早上9点到晚上8点。"
                           "您想预约什么？")
        if re.search(r"where|address|location|地址|在哪", low):
            return self._t("We're at 128 Lotus Avenue, next to the metro "
                           "station. Shall I book something for you?",
                           "我们在莲花大道128号，地铁站旁边。"
                           "需要我帮您预约吗？")

        # Slot extraction from free-form speech
        for alias, key in SERVICE_ALIASES.items():
            if alias in low:
                self.s.service = key
                break
        day = re.search(r"tomorrow|today|tonight|monday|tuesday|wednesday|"
                        r"thursday|friday|saturday|sunday|明天|今天|今晚|"
                        r"周[一二三四五六日天]", low)
        clock = re.search(r"\d{1,2}\s*(?::\d{2})?\s*(?:am|pm)\b|"
                          r"[一二三四五六七八九十\d]+\s*点半?", low)
        if day and clock:
            lo = min(day.start(), clock.start())
            hi = max(day.end(), clock.end())
            self.s.when = text[lo:hi].strip()
        elif day and self.s.awaiting == "when":
            self.s.when = day.group(0)
        digits = re.sub(r"\D", "", text)
        if len(digits) >= 7:
            self.s.phone = digits
        if self.s.awaiting == "name" and text and len(text) <= 40:
            self.s.name = re.sub(r"^(my name is|i am|i'm|我叫|我是)\s*",
                                 "", text, flags=re.I).strip(" .。")
        elif self.s.awaiting == "when" and text and not self.s.when:
            self.s.when = text

        # Ask for the next missing slot
        if not self.s.service:
            self.s.awaiting = "service"
            return self._t("I can book a haircut, consultation, table, or "
                           "checkup. Which one?",
                           "我可以帮您预约剪发、咨询、订桌或体检，您选哪一项？")
        if not self.s.when:
            self.s.awaiting = "when"
            en, zh, _ = SERVICES[self.s.service]
            return self._t(f"Great, a {en.lower()}. What day and time works "
                           "for you?", f"好的，{zh}。您想约哪天几点？")
        if not self.s.name:
            self.s.awaiting = "name"
            return self._t("And may I have your name for the booking?",
                           "请问怎么称呼您？")
        if not self.s.done:
            self.s.done = True
            self.s.awaiting = None
            b = self.s.booking()
            price = f"${b['price_usd']}" if b["price_usd"] else "free"
            return self._t(
                f"You're booked, {b['name']}: {b['service'].lower()} "
                f"{b['when']}, {price}. We'll text a reminder before your "
                "visit. Anything else?",
                f"{b['name']}，已为您预约{b['service_zh']}，时间{b['when']}。"
                "到店前我们会发短信提醒。还需要别的吗？")
        return self._llm_or_fallback(text)

    def _llm_or_fallback(self, text: str) -> str:
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            return self._t("Got it — I've noted that for the team. "
                           "Anything else I can help with?",
                           "好的，我已经帮您记录下来。还需要别的吗？")
        try:
            body = json.dumps({
                "model": os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
                "messages": [
                    {"role": "system", "content":
                     f"You are the phone receptionist for {self.business}, "
                     "a bilingual EN/中文 small business. Answer in the "
                     "caller's language, in at most two short spoken "
                     "sentences. Never invent prices or policies."},
                    {"role": "user", "content": text}],
                "max_tokens": 120}).encode()
            req = urllib.request.Request(
                os.environ.get("OPENAI_BASE_URL",
                               "https://api.openai.com/v1") + "/chat/completions",
                data=body, headers={"Content-Type": "application/json",
                                    "Authorization": f"Bearer {key}"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read())
            return data["choices"][0]["message"]["content"].strip()
        except Exception:
            return self._t("Sorry, I didn't catch that. Could you say it "
                           "another way?", "不好意思，我没听清，您能换个说法吗？")
