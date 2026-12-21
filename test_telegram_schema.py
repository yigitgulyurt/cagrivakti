import sqlite3
import tempfile
import unittest
from pathlib import Path

from bots.telegram_bot import TelegramDB


class TelegramSchemaTests(unittest.TestCase):
    def test_upgrade_preserves_users_and_preferences(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / 'bot.db')
            with sqlite3.connect(path) as db:
                db.execute('CREATE TABLE users(user_id INTEGER PRIMARY KEY, sehir TEXT, bildirim_aktif INTEGER)')
                db.execute("INSERT INTO users VALUES(1,'Ankara',1)")
                db.execute("INSERT INTO users VALUES(2,'Izmir',0)")
            bot = TelegramDB(path)
            user, = bot.get_active_users()
            self.assertEqual(user['sehir'], 'Ankara')
            self.assertEqual(user['preferred_vakitler'], 'imsak,gunes,ogle,ikindi,aksam,yatsi')
            bot.update_user(1, preferred_vakitler='aksam', last_active='2026-12-20')
            bot = TelegramDB(path)
            self.assertEqual(bot.get_user(1)['preferred_vakitler'], 'aksam')
            self.assertEqual(bot.get_user(1)['last_active'], '2026-12-20')
            self.assertEqual(bot.get_user(2)['bildirim_aktif'], 0)
