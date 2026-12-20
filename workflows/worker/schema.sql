CREATE TABLE IF NOT EXISTS topics (
  guild TEXT NOT NULL,
  channel TEXT NOT NULL,
  topic TEXT NOT NULL,
  question TEXT,
  decision TEXT,
  source TEXT,
  version TEXT NOT NULL,
  PRIMARY KEY (guild, channel, topic)
);

CREATE TABLE IF NOT EXISTS polls (
  id TEXT PRIMARY KEY,
  guild TEXT NOT NULL,
  channel TEXT NOT NULL,
  topic TEXT NOT NULL,
  choices TEXT NOT NULL,
  winner INTEGER,
  source TEXT,
  closed_version TEXT
);

CREATE TABLE IF NOT EXISTS ballots (
  poll TEXT NOT NULL REFERENCES polls(id),
  voter TEXT NOT NULL,
  choice INTEGER NOT NULL,
  version TEXT NOT NULL,
  PRIMARY KEY (poll, voter)
);

CREATE TRIGGER IF NOT EXISTS save_poll_decision
AFTER UPDATE OF winner ON polls
WHEN OLD.winner IS NULL AND NEW.winner IS NOT NULL
BEGIN
  INSERT INTO topics (guild, channel, topic, decision, source, version)
  VALUES (NEW.guild, NEW.channel, NEW.topic,
          json_extract(NEW.choices, '$[' || NEW.winner || ']'), NEW.source, NEW.closed_version)
  ON CONFLICT (guild, channel, topic) DO UPDATE SET
    decision = excluded.decision, source = excluded.source, version = excluded.version
  WHERE excluded.version > topics.version;
END;
