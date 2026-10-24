-- Synthetic schema proposal; this text fixture is not an implemented database connector.
CREATE TABLE reading_catalogue (id INTEGER PRIMARY KEY, title TEXT NOT NULL, topic TEXT NOT NULL);
INSERT INTO reading_catalogue VALUES (1, 'Local source permissions', 'security');
INSERT INTO reading_catalogue VALUES (2, 'Evidence and provenance', 'retrieval');
