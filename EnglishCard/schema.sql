CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(100) UNIQUE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS common_words (
    id SERIAL PRIMARY KEY,
    russian_word VARCHAR(100) NOT NULL,
    english_word VARCHAR(100) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (russian_word, english_word)
);

CREATE TABLE IF NOT EXISTS user_words (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    russian_word VARCHAR(100) NOT NULL,
    english_word VARCHAR(100) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, russian_word, english_word)
);

CREATE TABLE IF NOT EXISTS learning_stats (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    word_id INTEGER NOT NULL,
    word_type VARCHAR(20) NOT NULL CHECK (word_type IN ('common', 'personal')),
    correct_answers INTEGER DEFAULT 0,
    total_attempts INTEGER DEFAULT 0,
    last_reviewed TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, word_id, word_type)
);

INSERT INTO common_words (russian_word, english_word) VALUES
    ('красный', 'red'),
    ('синий', 'blue'),
    ('зелёный', 'green'),
    ('жёлтый', 'yellow'),
    ('чёрный', 'black'),
    ('белый', 'white'),
    ('я', 'I'),
    ('ты', 'you'),
    ('он', 'he'),
    ('она', 'she')
ON CONFLICT DO NOTHING;
