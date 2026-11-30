import unittest

from crm_merge.normalize import normalize_email, normalize_phone


class NormalizePhoneTests(unittest.TestCase):
    def test_russian_formats(self):
        self.assertEqual(normalize_phone("8 999 123 45 67"), "+79991234567")
        self.assertEqual(normalize_phone("+7 (999) 123-45-67"), "+79991234567")
        self.assertEqual(normalize_phone("+79160000001"), "+79160000001")
        self.assertEqual(normalize_phone("8 (916) 445 56 67"), "+79164455667")
        self.assertEqual(normalize_phone("+7 926 777 88 99"), "+79267778899")
        self.assertEqual(normalize_phone("9005551212"), "+79005551212")

    def test_invalid_phones_are_dropped(self):
        for raw in ("123", "не указан", "abc", "", None, "123456789012"):
            self.assertIsNone(normalize_phone(raw), raw)


class NormalizeEmailTests(unittest.TestCase):
    def test_trim_and_lowercase(self):
        self.assertEqual(normalize_email("  BOB@site.ru "), "bob@site.ru")

    def test_invalid_emails_are_dropped(self):
        for raw in ("", "   ", "not-an-email", None, 12):
            self.assertIsNone(normalize_email(raw), raw)


if __name__ == "__main__":
    unittest.main()
