import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.pop("OPENAI_API_KEY", None)  # mock mode: no keys needed

from app.agent import FrontDeskAgent, detect_lang
from app.server import sentences, twiml


class TestBookingFlow(unittest.TestCase):
    def test_english_booking_end_to_end(self):
        a = FrontDeskAgent()
        self.assertIn("haircut", a.greeting())
        self.assertIn("$35", a.reply("How much is a haircut?"))
        self.assertIn("day and time",
                      a.reply("I'd like a haircut"))
        self.assertIn("name", a.reply("Tomorrow at 3 pm"))
        out = a.reply("My name is Wei")
        self.assertIn("booked", out)
        b = a.s.booking()
        self.assertEqual(b["service"], "Haircut")
        self.assertEqual(b["name"], "Wei")
        self.assertIn("tomorrow", b["when"].lower())

    def test_chinese_booking_and_language_switch(self):
        a = FrontDeskAgent()
        self.assertIn("剪发", a.reply("我想预约剪发"))
        self.assertIn("称呼", a.reply("明天3点"))
        out = a.reply("我叫小伟")
        self.assertIn("已为您预约", out)
        self.assertEqual(a.s.booking()["lang"], "zh")

    def test_handoff_and_cancel(self):
        a = FrontDeskAgent()
        a.reply("haircut tomorrow at 3 pm")
        self.assertIn("human", a.reply("Can I talk to a human?"))
        self.assertTrue(a.s.handoff)
        b = FrontDeskAgent()
        b.reply("我想订桌")
        self.assertIn("取消", b.reply("算了，取消吧"))
        self.assertIsNone(b.s.service)

    def test_faq_does_not_lose_slots(self):
        a = FrontDeskAgent()
        a.reply("I'd like a checkup")
        self.assertIn("open", a.reply("What are your hours?"))
        self.assertEqual(a.s.service, "checkup")

    def test_detect_lang(self):
        self.assertEqual(detect_lang("hello"), "en")
        self.assertEqual(detect_lang("你好"), "zh")


class TestTransport(unittest.TestCase):
    def test_twiml_points_at_relay(self):
        x = twiml("wss://example.com/ws")
        self.assertIn("<ConversationRelay", x)
        self.assertIn('url="wss://example.com/ws"', x)
        self.assertIn("welcomeGreeting", x)

    def test_sentence_chunking(self):
        self.assertEqual(sentences("One. Two! 三。"),
                         ["One.", "Two!", "三。"])


if __name__ == "__main__":
    unittest.main()
