import os
import unittest
from unittest.mock import patch

from psycopg2.extensions import parse_dsn

from data.database import get_conn_string


class DatabaseTests(unittest.TestCase):
    settings = {
        "DATABASE_NAME": "example",
        "DATABASE_USER": "reader",
        "DATABASE_PASSWORD": "dummy ' with \\ spaces",
        "DATABASE_HOST": "localhost",
        "DATABASE_PORT": "5433",
    }

    def test_password_round_trips_through_libpq(self):
        with patch.dict(os.environ, self.settings, clear=True):
            params = parse_dsn(get_conn_string())
        self.assertEqual(params, {
            "dbname": "example", "user": "reader", "host": "localhost",
            "port": "5433", "password": self.settings["DATABASE_PASSWORD"],
        })

    def test_missing_or_empty_settings_fail_before_connecting(self):
        for key in self.settings:
            for value in (None, ""):
                with self.subTest(key=key, value=value), patch.dict(os.environ, self.settings, clear=True):
                    if value is None:
                        del os.environ[key]
                    else:
                        os.environ[key] = value
                    with self.assertRaisesRegex(ValueError, key) as error:
                        get_conn_string()
                    self.assertNotIn(self.settings["DATABASE_PASSWORD"], str(error.exception))
