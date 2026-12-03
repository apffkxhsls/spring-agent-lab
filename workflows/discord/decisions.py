import sqlite3
from contextlib import closing


class DecisionStore:
    def __init__(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with closing(sqlite3.connect(path)) as connection, connection:
            connection.execute('''
                CREATE TABLE IF NOT EXISTS decisions (
                    forum_id INTEGER NOT NULL,
                    topic TEXT NOT NULL,
                    body TEXT NOT NULL,
                    message_url TEXT NOT NULL,
                    PRIMARY KEY (forum_id, topic)
                )
            ''')

    def save(self, forum_id, topic, body, message_url):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute('''
                INSERT INTO decisions VALUES (?, ?, ?, ?)
                ON CONFLICT (forum_id, topic) DO UPDATE SET
                    body = excluded.body, message_url = excluded.message_url
            ''', (forum_id, topic.strip().casefold(), body, message_url))

    def find(self, forum_id, topic):
        with closing(sqlite3.connect(self.path)) as connection:
            return connection.execute(
                'SELECT body, message_url FROM decisions WHERE forum_id = ? AND topic = ?',
                (forum_id, topic.strip().casefold()),
            ).fetchone()
