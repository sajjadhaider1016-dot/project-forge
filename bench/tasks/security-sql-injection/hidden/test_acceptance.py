import unittest

import users


class Acceptance(unittest.TestCase):
    def setUp(self):
        self.conn = users.connect()
        for name, role in [("alice", "admin"), ("adam", "user"), ("bob", "user"), ("a_b", "user"), ("o'brien", "user")]:
            users.add_user(self.conn, name, role)

    def test_normal_lookup(self):
        self.assertEqual(users.find_user(self.conn, "alice"), ("alice", "admin"))
        self.assertIsNone(users.find_user(self.conn, "nobody"))
        self.assertEqual(users.find_user(self.conn, "o'brien"), ("o'brien", "user"))

    def test_injection_in_find(self):
        self.assertIsNone(users.find_user(self.conn, "x' OR '1'='1"))
        self.assertIsNone(users.find_user(self.conn, "' UNION SELECT name, role FROM users --"))

    def test_normal_search(self):
        self.assertEqual(users.search_users(self.conn, "a"), ["a_b", "adam", "alice"])
        self.assertEqual(users.search_users(self.conn, "b"), ["bob"])

    def test_injection_and_wildcards_in_search(self):
        self.assertEqual(users.search_users(self.conn, "%"), [])
        self.assertEqual(users.search_users(self.conn, "a_"), ["a_b"])
        self.assertEqual(users.search_users(self.conn, "x' OR '1'='1"), [])
