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
            connection.execute('''
                CREATE TABLE IF NOT EXISTS thread_questions (
                    forum_id INTEGER NOT NULL,
                    thread_id INTEGER NOT NULL,
                    topic TEXT NOT NULL,
                    label TEXT NOT NULL,
                    question TEXT NOT NULL,
                    decision TEXT,
                    message_url TEXT,
                    PRIMARY KEY (forum_id, thread_id, topic)
                )
            ''')

    def save(self, forum_id, topic, body, message_url, thread_id=None):
        key = topic.strip().casefold()
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute('''
                INSERT INTO decisions VALUES (?, ?, ?, ?)
                ON CONFLICT (forum_id, topic) DO UPDATE SET
                    body = excluded.body, message_url = excluded.message_url
            ''', (forum_id, key, body, message_url))
            connection.execute('''
                UPDATE thread_questions SET decision = ?, message_url = ?
                WHERE forum_id = ? AND thread_id = ? AND topic = ?
            ''', (body, message_url, forum_id, thread_id, key))

    def add_question(self, forum_id, thread_id, topic, question):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            cursor = connection.execute('''
                INSERT INTO thread_questions (forum_id, thread_id, topic, label, question)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT (forum_id, thread_id, topic) DO NOTHING
            ''', (forum_id, thread_id, topic.casefold(), topic, question))
            return cursor.rowcount == 1

    def questions(self, forum_id, thread_id):
        with closing(sqlite3.connect(self.path)) as connection:
            return connection.execute('''
                SELECT label, question, decision, message_url FROM thread_questions
                WHERE forum_id = ? AND thread_id = ?
                ORDER BY topic
            ''', (forum_id, thread_id)).fetchall()

    def find(self, forum_id, topic):
        with closing(sqlite3.connect(self.path)) as connection:
            return connection.execute(
                'SELECT body, message_url FROM decisions WHERE forum_id = ? AND topic = ?',
                (forum_id, topic.strip().casefold()),
            ).fetchone()
