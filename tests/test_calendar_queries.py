import unittest

from somi.calendar.queries import Query, parse


class ParseTests(unittest.TestCase):
    def check(self, query, kind, day, period, minutes=None):
        self.assertIsInstance(query, Query)
        self.assertEqual(query.kind, kind)
        self.assertEqual(query.day, day)
        self.assertEqual(query.period, period)
        if minutes is not None:
            self.assertEqual(query.minutes, minutes)

    def test_schedule_today_with_apostrophe(self):
        q = parse("What's on my calendar today")
        self.check(q, "schedule", "today", "")

    def test_conversational_schedule(self):
        for text in ("Do I have anything going on tomorrow?", "How busy am I tomorrow?",
                     "What's tomorrow looking like?", "Anything planned tomorrow?",
                     "What does tomorrow look like?"):
            with self.subTest(text=text):
                self.check(parse(text), "schedule", "tomorrow", "")

    def test_next_appointment(self):
        q = parse("When is my next appointment")
        self.check(q, "next", "", "")

    def test_free_tomorrow_afternoon(self):
        q = parse("Am I free tomorrow afternoon")
        self.check(q, "free", "tomorrow", "afternoon")

    def test_free_hour_this_week(self):
        q = parse("Find me a free hour this week")
        self.check(q, "slot", "this week", "", minutes=60)

    def test_friday_without_previous(self):
        q = parse("What about Friday")
        self.assertIsNone(q)

    def test_friday_inherits_period_from_free_query(self):
        prev = parse("Am I free tomorrow afternoon")
        self.check(prev, "free", "tomorrow", "afternoon")
        q = parse("What about Friday", previous=prev)
        self.check(q, "free", "friday", "afternoon")

    def test_unrelated_commands_return_none(self):
        self.assertIsNone(parse("What's the weather tomorrow?"))
        self.assertIsNone(parse("Set a timer for 5 minutes"))
        self.assertIsNone(parse("What do I have to do to learn French?"))

    def test_common_whisper_variations(self):
        self.check(parse("Can you please find me a free 30-minute slot tomorrow?"),
                   "slot", "tomorrow", "", minutes=30)
        self.check(parse("What does my day look like?"), "schedule", "today", "")
        self.check(parse("What’s next on my schedule?"), "next", "", "")

    def test_month_follow_ups_need_context_and_keep_requested_duration(self):
        self.assertIsNone(parse("Can you check for next month?"))
        previous = parse("Find me a free hour this month")
        self.check(parse("Could you check next month?", previous), "slot", "next month", "", 60)
        self.assertIsNone(parse("Can you check the weather next week?", previous))
        self.check(parse("What was on my calendar next month?"), "schedule", "next month", "")

    def test_invalid_time_does_not_broaden_to_full_day(self):
        self.assertEqual(parse("Am I free tomorrow at three?").kind, "help")
        self.assertEqual(parse("Cancel my meeting with Alex").kind, "help")


if __name__ == "__main__":
    unittest.main()
