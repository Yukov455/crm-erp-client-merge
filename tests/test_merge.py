import json
import unittest
from pathlib import Path

from crm_merge.cluster import find_service_contacts
from crm_merge.merge import merge_clients
from crm_merge.records import parse_crm, parse_erp

FIXTURES = Path(__file__).parent / "fixtures"
SERVICE_CONTACTS = frozenset({"+74951234567", "info@bestcompany.ru"})


def load_result():
    crm = json.loads((FIXTURES / "crm.json").read_text(encoding="utf-8"))
    erp = json.loads((FIXTURES / "erp.json").read_text(encoding="utf-8"))
    return merge_clients(crm, erp)


def by_name(result):
    return {client["name"]: client for client in result["clients"]}


class FixtureMergeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = load_result()
        cls.clients = by_name(cls.result)

    def test_stats(self):
        self.assertEqual(
            self.result["stats"],
            {
                "crm_fetched": 17,
                "erp_fetched": 11,
                "records_dropped": 5,
                "duplicates_merged": 7,
                "unique_clients": 9,
            },
        )
        self.assertEqual(len(self.result["clients"]), 9)
        self.assertTrue(all(client["amount"] >= 200 for client in self.result["clients"]))

    def test_small_merged_amounts_are_omitted(self):
        for name in (
            "Гость 1",
            "Гость 2",
            "Гость 3",
            "Сотрудник A",
            "Сотрудник B",
            "Сотрудник C",
            "Сотрудник D",
        ):
            self.assertNotIn(name, self.clients)
        self.assertEqual(
            {name: client["amount"] for name, client in self.clients.items()},
            {
                "Анна (рабочий)": 1900,
                "Иван Петров (актуальн)": 1650,
                "Морозова Е.": 1500,
                "Пётр (CRM)": 1400,
                "Сайтов Б.": 1000,
                "Павел Орлов": 500,
                "Олег Эрпов": 450,
                "Мария Эрпова": 300,
                "Сергей Зайцев": 250,
            },
        )

    def test_service_contacts_are_absent_and_do_not_merge_people(self):
        kept = _kept_records()
        self.assertEqual(find_service_contacts(kept), SERVICE_CONTACTS)
        for client in self.result["clients"]:
            self.assertFalse(set(client["phones"]) & SERVICE_CONTACTS)
            self.assertFalse(set(client["emails"]) & SERVICE_CONTACTS)

    def test_transitive_people_and_conflict_resolution(self):
        ivan = self.clients["Иван Петров (актуальн)"]
        self.assertEqual(ivan["amount"], 1650)
        self.assertEqual(ivan["phones"], ["+79991234567"])
        self.assertEqual(ivan["emails"], ["ivan@x.ru"])
        self.assertEqual(ivan["sources"], ["crm", "erp"])

        anna = self.clients["Анна (рабочий)"]
        self.assertEqual(anna["amount"], 1900)
        self.assertEqual(anna["phones"], ["+79160000001", "+79165550000"])
        self.assertEqual(anna["emails"], ["anna.work@corp.ru", "anna@mail.ru"])

        self.assertEqual(self.clients["Сайтов Б."]["amount"], 1000)
        self.assertEqual(self.clients["Сайтов Б."]["phones"], ["+79031112233"])
        self.assertEqual(self.clients["Морозова Е."]["amount"], 1500)
        self.assertEqual(self.clients["Пётр (CRM)"]["amount"], 1400)
        self.assertEqual(self.clients["Пётр (CRM)"]["emails"], ["petr@erp.ru"])
        self.assertEqual(self.clients["Павел Орлов"]["phones"], ["+79005551212"])

    def test_spam_and_contactless_records_are_excluded(self):
        names = set(self.clients)
        for name in ("Без контактов", "Мусор", "Битый клиент", "Акция Выгода", "Розыгрыш призов"):
            self.assertNotIn(name, names)
        blob = json.dumps(self.result, ensure_ascii=False)
        for contact in ("+79995550077", "promo@spam-forms.ru", "win@spam-forms.ru"):
            self.assertNotIn(contact, blob)

    def test_amounts_are_conserved_and_reruns_match(self):
        total = sum(client["amount"] for client in self.result["clients"])
        self.assertEqual(total, 8950)
        self.assertEqual(load_result(), self.result)

    def test_schema_keys(self):
        for client in self.result["clients"]:
            self.assertEqual(list(client.keys()), ["name", "phones", "emails", "amount", "sources"])
        self.assertEqual(
            list(self.result["stats"].keys()),
            ["crm_fetched", "erp_fetched", "records_dropped", "duplicates_merged", "unique_clients"],
        )


class RuleTests(unittest.TestCase):
    def test_personal_email_repeated_on_duplicates_still_merges(self):
        crm = [
            _crm("a", "A", "+79990000001", "a@person.ru", 100, "2026-01-01T00:00:00Z"),
            _crm("b", "A2", "", "a@person.ru", 50, "2026-01-02T00:00:00Z"),
            _crm("c", "A3", "+79990000001", "a@person.ru", 50, "2026-01-03T00:00:00Z"),
        ]
        result = merge_clients(crm, [])
        self.assertEqual(result["stats"]["unique_clients"], 1)
        self.assertEqual(result["stats"]["duplicates_merged"], 2)
        self.assertEqual(result["clients"][0]["emails"], ["a@person.ru"])
        self.assertEqual(result["clients"][0]["amount"], 200)
        self.assertEqual(result["clients"][0]["name"], "A3")

    def test_shared_phone_of_three_people_is_not_a_merge_key(self):
        crm = [
            _crm("a", "A", "+74950000000", "a@x.ru", 200, "2026-01-01T00:00:00Z"),
            _crm("b", "B", "+74950000000", "b@x.ru", 200, "2026-01-02T00:00:00Z"),
            _crm("c", "C", "+74950000000", "c@x.ru", 200, "2026-01-03T00:00:00Z"),
        ]
        result = merge_clients(crm, [])
        self.assertEqual(result["stats"]["unique_clients"], 3)
        self.assertEqual(result["stats"]["duplicates_merged"], 0)
        self.assertTrue(all(client["phones"] == [] for client in result["clients"]))

    def test_amount_floor_drops_unrelated_clients_under_200(self):
        crm = [
            _crm("a", "Малый", "+79990000011", "small@x.ru", 100, "2026-01-01T00:00:00Z"),
            _crm("b", "Порог", "+79990000012", "edge@x.ru", 200, "2026-01-02T00:00:00Z"),
            _crm("c", "Крошка", "+79990000013", "tiny@x.ru", 50, "2026-01-03T00:00:00Z"),
        ]
        result = merge_clients(crm, [])
        self.assertEqual(result["stats"]["records_dropped"], 0)
        self.assertEqual(result["stats"]["duplicates_merged"], 0)
        self.assertEqual(result["stats"]["unique_clients"], 1)
        self.assertEqual(
            [(client["name"], client["amount"]) for client in result["clients"]],
            [("Порог", 200)],
        )

    def test_spam_is_dropped_even_with_a_valid_phone(self):
        crm = [
            _crm("ok", "Живой", "+79991112233", "live@x.ru", 200, "2026-01-01T00:00:00Z"),
            _crm("bad", "Бот", "+79991112233", "bot@x.ru", 99, "2026-01-02T00:00:00Z", status="spam"),
        ]
        result = merge_clients(crm, [])
        self.assertEqual(result["stats"]["records_dropped"], 1)
        self.assertEqual(result["stats"]["unique_clients"], 1)
        self.assertEqual(result["clients"][0]["name"], "Живой")
        self.assertEqual(result["clients"][0]["amount"], 200)
        self.assertEqual(result["clients"][0]["emails"], ["live@x.ru"])


def _crm(record_id, name, phone, email, amount, updated_at, status="active"):
    return {
        "id": record_id,
        "name": name,
        "phone": phone,
        "email": email,
        "amount": amount,
        "updated_at": updated_at,
        "status": status,
    }


def _kept_records():
    crm = json.loads((FIXTURES / "crm.json").read_text(encoding="utf-8"))
    erp = json.loads((FIXTURES / "erp.json").read_text(encoding="utf-8"))
    records = [parse_crm(item) for item in crm]
    records.extend(parse_erp(item) for item in erp)
    return [record for record in records if not record.is_spam and record.has_contact]


if __name__ == "__main__":
    unittest.main()
