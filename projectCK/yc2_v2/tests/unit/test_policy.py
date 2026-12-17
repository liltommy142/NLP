import tempfile
import time
import unittest
from pathlib import Path

from yc2_v2.policy import AccessPolicy, AuthenticationRequired, BudgetExhausted, RateLimited
from yc2_v2.storage import Store


class PolicyTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.store = Store(Path(temporary.name) / "db.sqlite3", "322453387859386")
        self.addCleanup(self.store.close)
        self.policy = AccessPolicy(self.store, 5, 15)

    def test_authentication_stops_immediately(self):
        with self.assertRaises(AuthenticationRequired):
            self.policy.inspect_response(403, {})

    def test_rate_limit_persists_cooldown(self):
        with self.assertRaises(RateLimited):
            self.policy.inspect_response(429, {"retry-after": "60"})
        self.assertGreater(float(self.store.meta("cooldown_until")), time.time())
        with self.assertRaises(ValueError):
            self.store.check_cooldown()

    def test_completed_chunk_rate_error_persists_cooldown(self):
        with self.assertRaises(RateLimited):
            self.policy.inspect_payload({"completed": [{"errors": [{"code": "1675004"}]}]})
        with self.assertRaises(ValueError):
            self.store.check_cooldown()

    def test_last_allowed_page_can_finish_before_next_budget_check(self):
        policy = AccessPolicy(self.store, 1, 15)
        policy.committed_page()
        with self.assertRaises(BudgetExhausted):
            policy.check_budget()


if __name__ == "__main__":
    unittest.main()
