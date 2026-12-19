import unittest


class Acceptance(unittest.TestCase):
    def test_package_imports(self):
        import app

        self.assertTrue(hasattr(app, "User"))

    def test_behaviour(self):
        from app import User
        from app.validation import validate_email, validate_user

        u = User("  Ada@Example.COM ")
        self.assertEqual(u.email, "ada@example.com")
        self.assertTrue(validate_user(u))
        with self.assertRaises(ValueError):
            User("not-an-email")
        self.assertEqual(validate_email("x@y"), "x@y")
