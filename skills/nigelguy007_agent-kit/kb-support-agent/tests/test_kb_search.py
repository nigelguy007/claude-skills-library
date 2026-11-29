import sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import kb_search as kb  # noqa: E402


def make_kb(files):
    root = Path(tempfile.mkdtemp())
    for name, text in files.items():
        (root / name).write_text(text)
    return root


KB = {
    "refund-policy.md": "# Refund Policy\n\n## Digital products\nRefunds are available within 14 days of purchase if the files were not downloaded.\n\n## Courses\nCourses can be refunded within 7 days.\n",
    "access.md": "# Accessing your purchase\n\nAfter checkout you get an email with a download link. Log in at the members area to download your files again.\n",
    "notes.txt": "Support hours are Monday to Friday, 9am to 5pm.\n",
}


class ChunkingTests(unittest.TestCase):
    def test_splits_markdown_by_headings_and_keeps_doc_and_heading(self):
        chunks = kb.load_chunks(make_kb(KB))
        headings = {(c["doc"], c["heading"]) for c in chunks}
        self.assertIn(("refund-policy.md", "Refund Policy > Digital products"), headings)
        self.assertIn(("refund-policy.md", "Refund Policy > Courses"), headings)

    def test_plain_text_file_becomes_a_chunk(self):
        chunks = kb.load_chunks(make_kb(KB))
        self.assertTrue(any(c["doc"] == "notes.txt" and "Monday" in c["text"] for c in chunks))

    def test_ignores_non_text_files(self):
        root = make_kb(KB)
        (root / "logo.png").write_bytes(b"\x89PNG")
        self.assertFalse(any(c["doc"] == "logo.png" for c in kb.load_chunks(root)))

    def test_empty_folder_raises_clear_error(self):
        with self.assertRaises(kb.KnowledgeBaseError):
            kb.load_chunks(Path(tempfile.mkdtemp()))


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.chunks = kb.load_chunks(make_kb(KB))

    def test_finds_the_right_section(self):
        result = kb.search(self.chunks, "Can I get a refund on a digital product?")
        self.assertTrue(result["confident"])
        self.assertEqual(result["matches"][0]["heading"], "Refund Policy > Digital products")

    def test_word_forms_still_match(self):
        result = kb.search(self.chunks, "how do I download my files")
        self.assertEqual(result["matches"][0]["doc"], "access.md")

    def test_unrelated_question_is_not_confident(self):
        result = kb.search(self.chunks, "Do you ship to Canada by express courier?")
        self.assertFalse(result["confident"])

    def test_top_k_is_respected(self):
        self.assertLessEqual(len(kb.search(self.chunks, "refund", k=1)["matches"]), 1)


class EscalationTests(unittest.TestCase):
    def test_detects_chargeback_and_human_request(self):
        reasons = kb.escalation_reasons("I will file a chargeback unless I can talk to a human")
        self.assertIn("payment_dispute", reasons)
        self.assertIn("asked_for_human", reasons)

    def test_detects_account_security(self):
        self.assertIn("account_security", kb.escalation_reasons("I think my account was hacked"))

    def test_normal_question_has_no_reasons(self):
        self.assertEqual(kb.escalation_reasons("How do I access my purchase?"), [])


class RedactionTests(unittest.TestCase):
    def test_redacts_valid_card_number(self):
        text, found = kb.redact("my card is 4111 1111 1111 1111 thanks")
        self.assertNotIn("4111 1111 1111 1111", text)
        self.assertIn("card_number", found)

    def test_keeps_numbers_that_are_not_cards(self):
        text, found = kb.redact("order 1234567890123 was late")
        self.assertIn("1234567890123", text)
        self.assertEqual(found, [])

    def test_redacts_password(self):
        text, found = kb.redact("password: hunter22 please reset")
        self.assertNotIn("hunter22", text)
        self.assertIn("password", found)


class AnswerPacketTests(unittest.TestCase):
    def test_packet_forces_handoff_when_not_confident_or_escalated(self):
        chunks = kb.load_chunks(make_kb(KB))
        packet = kb.build_packet(chunks, "my account was hacked, what is your refund policy")
        self.assertEqual(packet["action"], "handoff")
        packet = kb.build_packet(chunks, "Can I get a refund on a digital product?")
        self.assertEqual(packet["action"], "answer")
        self.assertIn('<kb doc="refund-policy.md"', packet["context"])


class ParaphraseTests(unittest.TestCase):
    def setUp(self):
        self.chunks = kb.load_chunks(make_kb(KB))

    def test_everyday_wording_finds_the_policy(self):
        packet = kb.build_packet(self.chunks, "Can I get my money back for the course I bought last week?")
        self.assertEqual(packet["action"], "answer")
        self.assertEqual(packet["sources"][0]["section"], "Refund Policy > Courses")

    def test_one_shared_word_is_not_enough(self):
        self.assertEqual(kb.build_packet(self.chunks, "refund on my car insurance")["action"], "handoff")

    def test_plural_and_singular_stem_the_same(self):
        self.assertEqual(kb.stem("courses"), kb.stem("course"))
        self.assertEqual(kb.stem("policies"), kb.stem("policy"))


class EvalTests(unittest.TestCase):
    def test_eval_scores_expected_docs_and_handoffs(self):
        chunks = kb.load_chunks(make_kb(KB))
        cases = [
            {"question": "refund for a course?", "expect": "refund-policy.md"},
            {"question": "someone hacked my account", "expect": "handoff"},
            {"question": "what are support hours", "expect": "access.md"},
        ]
        report = kb.evaluate(chunks, cases)
        self.assertEqual(report["passed"], 2)
        self.assertEqual(report["total"], 3)
        self.assertEqual(report["failures"][0]["question"], "what are support hours")


if __name__ == "__main__":
    unittest.main()
