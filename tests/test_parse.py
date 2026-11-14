import copy, json, unittest
from investadvisor.parse import parse_request
from investadvisor.schema import EXAMPLE, ParseError


class FakeMsg:
    def __init__(self, text):
        self.content = [type("B", (), {"type": "text", "text": text})()]
        self.stop_reason = "end_turn"


class FakeClient:
    def __init__(self, text):
        self.text = text
        self.messages = self

    def stream(self, **kw):
        self.kw = kw
        outer = self
        class S:
            def __enter__(s): return s
            def __exit__(s, *a): return False
            def get_final_message(s): return FakeMsg(outer.text)
        return S()


EXAMPLE_REQUEST = (
    "Хочу паркінг на 40 машин біля Нової Седлиці, "
    "маю 120 000 євро, коштуватиме 180 тисяч"
)


def run(data, prompt=EXAMPLE_REQUEST):
    return parse_request(prompt, client=FakeClient(json.dumps(data, ensure_ascii=False)))


class T(unittest.TestCase):
    def test_cost_is_not_required_or_asked_from_user(self):
        d = copy.deepcopy(EXAMPLE)
        d["parameters"]["total_cost_eur"] = {"value": None, "quote": None}
        d["missing_fields"] = ["total_cost_eur"]
        d["clarifying_questions"] = [{"field": "total_cost_eur", "question": "What does it cost?"}]
        result = run(d)
        self.assertTrue(result["ready_for_analysis"])
        self.assertNotIn("total_cost_eur", result["missing_fields"])
        self.assertEqual(result["clarifying_questions"], [])

    def test_full_request(self):
        r = run(EXAMPLE)
        self.assertEqual(r["topic"], "parking")
        self.assertEqual(r["parameters"]["budget_eur"]["value"], 120000)
        self.assertTrue(r["ready_for_analysis"])

    def test_missing_budget_detected_by_code(self):
        d = copy.deepcopy(EXAMPLE)
        d["parameters"]["budget_eur"] = {"value": None, "quote": None}
        d["missing_fields"] = []
        r = run(d)
        self.assertIn("budget_eur", r["missing_fields"])
        self.assertFalse(r["ready_for_analysis"])

    def test_unsupported_topic(self):
        d = copy.deepcopy(EXAMPLE)
        d.update(topic=None, topic_supported=False, unsupported_reason="hotel")
        r = run(d)
        self.assertFalse(r["ready_for_analysis"])
        self.assertIn("topic", r["missing_fields"])

    def test_fourth_topic_rejected(self):
        d = copy.deepcopy(EXAMPLE); d["topic"] = "hotel"
        with self.assertRaises(ParseError): run(d)

    def test_value_without_quote_rejected(self):
        d = copy.deepcopy(EXAMPLE); d["parameters"]["budget_eur"]["quote"] = None
        with self.assertRaises(ParseError): run(d)

    def test_example_amounts_rejected_when_request_has_unknown_budget(self):
        with self.assertRaises(ParseError):
            run(EXAMPLE, "Chcem parkovisko. Rozpočet ani náklady nepoznám.")

    def test_fabricated_budget_quote_rejected(self):
        d = copy.deepcopy(EXAMPLE)
        d["parameters"]["budget_eur"]["quote"] = "маю 999 000 євро"
        with self.assertRaises(ParseError):
            run(d)

    def test_populated_parameter_requires_nonempty_string_quote(self):
        for quote in (120000, True, ["маю 120 000 євро"], {"text": "маю 120 000 євро"}, "", " "):
            d = copy.deepcopy(EXAMPLE)
            d["parameters"]["budget_eur"]["quote"] = quote
            with self.subTest(quote=quote), self.assertRaises(ParseError):
                run(d)

    def test_optional_parameter_quote_must_also_come_from_request(self):
        d = copy.deepcopy(EXAMPLE)
        d["parameters"]["funding_source"] = {"value": "EU grant", "quote": "grant EÚ"}
        with self.assertRaises(ParseError):
            run(d)

    def test_negative_money_rejected(self):
        d = copy.deepcopy(EXAMPLE); d["parameters"]["total_cost_eur"]["value"] = -5
        with self.assertRaises(ParseError): run(d)

    def test_broken_json(self):
        with self.assertRaises(ParseError):
            parse_request("x", client=FakeClient("Sorry, here is text"))

    def test_fenced_json_accepted(self):
        r = parse_request(EXAMPLE_REQUEST, client=FakeClient("```json\n" + json.dumps(EXAMPLE) + "\n```"))
        self.assertEqual(r["topic"], "parking")

    def test_prompt_sent_as_user_message(self):
        c = FakeClient(json.dumps(EXAMPLE))
        parse_request(EXAMPLE_REQUEST, client=c)
        self.assertEqual(c.kw["messages"][0]["content"], EXAMPLE_REQUEST)
        self.assertIn("lookout_tower", c.kw["system"])
        self.assertNotIn("tools", c.kw)
        self.assertNotIn("functions", c.kw)


if __name__ == "__main__":
    unittest.main()
