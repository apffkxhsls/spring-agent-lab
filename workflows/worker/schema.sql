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
