
"""
EnglishCard - Приложение для изучения английского языка.
Курсовая работа по курсу «Базы данных».
"""

import os
import random
import pandas as pd
import psycopg2
from psycopg2.extras import RealDictCursor
import streamlit as st

st.set_page_config(
    page_title="EnglishCard - Изучение английского",
    page_icon="📚",
    layout="wide",
)

INITIAL_WORDS = [
    ("красный", "red"),
    ("синий", "blue"),
    ("зелёный", "green"),
    ("жёлтый", "yellow"),
    ("чёрный", "black"),
    ("белый", "white"),
    ("я", "I"),
    ("ты", "you"),
    ("он", "he"),
    ("она", "she"),
    ("мы", "we"),
    ("они", "they"),
]

FALLBACK_WORDS = [
    "apple", "book", "sun", "water", "house",
    "tree", "cat", "dog", "sky", "time",
]


def get_db_connection():
    """Создает и возвращает подключение к PostgreSQL."""
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        database=os.getenv("DB_NAME", "english_card"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", "0921w356512"),
    )


def init_database():
    """Создает таблицы в БД и заполняет common_words начальными словами."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id SERIAL PRIMARY KEY,
                    username VARCHAR(100) UNIQUE NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS common_words (
                    id SERIAL PRIMARY KEY,
                    russian_word VARCHAR(100) NOT NULL,
                    english_word VARCHAR(100) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE (russian_word, english_word)
                );
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS user_words (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    russian_word VARCHAR(100) NOT NULL,
                    english_word VARCHAR(100) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE (user_id, russian_word, english_word)
                );
                """
            )
            cur.execute(
                """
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
                """
            )
            cur.execute("SELECT COUNT(*) FROM common_words;")
            if cur.fetchone() == 0:
                cur.executemany(
                    """
                    INSERT INTO common_words (russian_word, english_word)
                    VALUES (%s, %s) ON CONFLICT DO NOTHING;
                    """,
                    INITIAL_WORDS,
                )
        conn.commit()


def login_user(username):
    """Возвращает id существующего пользователя или создает нового."""
    clean_name = username.strip()
    if not clean_name:
        return None
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id FROM users WHERE LOWER(username) = LOWER(%s);",
                (clean_name,),
            )
            row = cur.fetchone()
            if row:
                return row
            cur.execute(
                "INSERT INTO users (username) VALUES (%s) RETURNING id;",
                (clean_name,),
            )
            new_id = cur.fetchone()
        conn.commit()
        return new_id


def get_user_words(user_id):
    """Возвращает общий и персональный словарь пользователя."""
    words = []
    with get_db_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, russian_word, english_word, 'common' AS word_type
                FROM common_words ORDER BY id;
                """
            )
            words.extend([dict(row) for row in cur.fetchall()])
            cur.execute(
                """
                SELECT id, russian_word, english_word, 'personal' AS word_type
                FROM user_words WHERE user_id = %s ORDER BY id;
                """,
                (user_id,),
            )
            words.extend([dict(row) for row in cur.fetchall()])
    return words


def add_personal_word(user_id, russian_word, english_word):
    """Добавляет персональное слово для пользователя."""
    ru_word = russian_word.strip().lower()
    en_word = english_word.strip().lower()
    if not ru_word or not en_word:
        return False
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT 1 FROM common_words
                WHERE LOWER(russian_word) = %s AND LOWER(english_word) = %s;
                """,
                (ru_word, en_word),
            )
            if cur.fetchone():
                return False
            cur.execute(
                """
                SELECT 1 FROM user_words
                WHERE user_id = %s
                  AND LOWER(russian_word) = %s
                  AND LOWER(english_word) = %s;
                """,
                (user_id, ru_word, en_word),
            )
            if cur.fetchone():
                return False
            cur.execute(
                """
                INSERT INTO user_words (user_id, russian_word, english_word)
                VALUES (%s, %s, %s);
                """,
                (user_id, ru_word, en_word),
            )
        conn.commit()
    return True


def delete_personal_word(user_id, word_id):
    """Удаляет персональное слово пользователя."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                DELETE FROM learning_stats
                WHERE user_id = %s AND word_id = %s AND word_type = 'personal';
                """,
                (user_id, word_id),
            )
            cur.execute(
                "DELETE FROM user_words WHERE id = %s AND user_id = %s;",
                (word_id, user_id),
            )
            deleted = cur.rowcount > 0
        conn.commit()
    return deleted


def update_stats(user_id, word_id, word_type, is_correct):
    """Обновляет статистику изучения слова."""
    inc_correct = 1 if is_correct else 0
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO learning_stats (
                    user_id, word_id, word_type, correct_answers, total_attempts, last_reviewed
                )
                VALUES (%s, %s, %s, %s, 1, CURRENT_TIMESTAMP)
                ON CONFLICT (user_id, word_id, word_type)
                DO UPDATE SET
                    correct_answers = learning_stats.correct_answers + EXCLUDED.correct_answers,
                    total_attempts = learning_stats.total_attempts + 1,
                    last_reviewed = CURRENT_TIMESTAMP;
                """,
                (user_id, word_id, word_type, inc_correct),
            )
        conn.commit()


def get_statistics(user_id):
    """Возвращает статистику и историю попыток пользователя."""
    with get_db_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT
                    COUNT(*) AS studied_words,
                    COALESCE(SUM(correct_answers), 0) AS total_correct,
                    COALESCE(SUM(total_attempts), 0) AS total_attempts
                FROM learning_stats WHERE user_id = %s;
                """,
                (user_id,),
            )
            summary = dict(cur.fetchone())
            cur.execute(
                """
                SELECT
                    COALESCE(cw.russian_word, uw.russian_word) AS russian_word,
                    COALESCE(cw.english_word, uw.english_word) AS english_word,
                    ls.word_type, ls.correct_answers, ls.total_attempts, ls.last_reviewed
                FROM learning_stats ls
                LEFT JOIN common_words cw ON ls.word_type = 'common' AND ls.word_id = cw.id
                LEFT JOIN user_words uw ON ls.word_type = 'personal' AND ls.word_id = uw.id
                WHERE ls.user_id = %s
                ORDER BY ls.last_reviewed DESC LIMIT 20;
                """,
                (user_id,),
            )
            history = [dict(row) for row in cur.fetchall()]

    total_attempts = summary["total_attempts"]
    total_correct = summary["total_correct"]
    accuracy = round((total_correct / total_attempts) * 100, 1) if total_attempts > 0 else 0.0
    return {
        "studied_words": summary["studied_words"],
        "total_correct": total_correct,
        "total_attempts": total_attempts,
        "accuracy": accuracy,
        "history": history,
    }


def generate_options(correct_word, all_words):
    """Генерирует 4 варианта ответа."""
    target = correct_word["english_word"]
    distractors = list({w["english_word"] for w in all_words if w["english_word"].lower() != target.lower()})
    random.shuffle(distractors)
    options = [target] + distractors[:3]
    if len(options) < 4:
        extra = [w for w in FALLBACK_WORDS if w not in options]
        random.shuffle(extra)
        options.extend(extra[: 4 - len(options)])
    random.shuffle(options)
    return options


def pick_new_question(words):
    """Выбирает новое слово для тренировки."""
    if not words:
        st.session_state.current_word = None
        st.session_state.current_options = []
        return
    current = st.session_state.get("current_word")
    candidates = words
    if current and len(words) > 1:
        filtered = [w for w in words if not (w["id"] == current["id"] and w["word_type"] == current["word_type"])]
        if filtered:
            candidates = filtered
    chosen = random.choice(candidates)
    st.session_state.current_word = chosen
    st.session_state.current_options = generate_options(chosen, words)
    st.session_state.answer_feedback = None
    st.session_state.is_answered_correctly = False


def render_sidebar():
    """Боковая панель авторизации."""
    with st.sidebar:
        st.header("👤 Профиль пользователя")
        if st.session_state.user_id is None:
            username_input = st.text_input("Введите ваше имя:", placeholder="Например, Анна")
            if st.button("Войти / Зарегистрироваться", use_container_width=True):
                if username_input.strip():
                    user_id = login_user(username_input)
                    st.session_state.user_id = user_id
                    st.session_state.username = username_input.strip()
                    st.session_state.current_word = None
                    st.rerun()
                else:
                    st.warning("Пожалуйста, введите имя.")
        else:
            st.success(f"Привет, **{st.session_state.username}**!")
            if st.button("Выйти из аккаунта", use_container_width=True):
                st.session_state.user_id = None
                st.session_state.username = None
                st.session_state.current_word = None
                st.session_state.current_options = []
                st.session_state.answer_feedback = None
                st.session_state.is_answered_correctly = False
                st.rerun()


def render_study_tab(words):
    """Вкладка изучения слов."""
    st.subheader("🎯 Угадай перевод слова")
    if not words:
        st.info("Словарь пока пуст. Добавьте слова на вкладке «➕ Добавить слово».")
        return
    if st.session_state.current_word is None:
        pick_new_question(words)
    word = st.session_state.current_word
    options = st.session_state.current_options
    st.markdown(f"### Переведите слово: **{word['russian_word']}**")
    badge = "Персональное слово" if word["word_type"] == "personal" else "Общий словарь"
    st.caption(f"Категория: {badge}")
    cols = st.columns(2)
    for idx, option in enumerate(options):
        with cols[idx % 2]:
            if st.button(
                option,
                key=f"opt_{word['word_type']}_{word['id']}_{idx}",
                use_container_width=True,
                disabled=st.session_state.is_answered_correctly,
            ):
                is_correct = option == word["english_word"]
                update_stats(st.session_state.user_id, word["id"], word["word_type"], is_correct)
                if is_correct:
                    st.session_state.answer_feedback = (
                        "success",
                        f"Отлично! «{word['russian_word']}» переводится как «{word['english_word']}».",
                    )
                    st.session_state.is_answered_correctly = True
                else:
                    st.session_state.answer_feedback = (
                        "error",
                        f"Неверно («{option}»). Попробуйте ещё раз!",
                    )
                st.rerun()
    if st.session_state.answer_feedback:
        msg_type, msg_text = st.session_state.answer_feedback
        if msg_type == "success":
            st.success(msg_text)
        else:
            st.error(msg_text)
    st.divider()
    if st.button("Следующее слово ➡️", type="primary"):
        pick_new_question(words)
        st.rerun()


def render_add_word_tab():
    # Вкладка добавления персонального слова
    st.subheader("➕ Добавить новое слово в личный словарь")
    st.write("Добавленные слова будут видны только вам и не появятся у других пользователей.")
    with st.form("add_word_form", clear_on_submit=True):
        ru_word = st.text_input("Слово на русском языке:", placeholder="например, солнце")
        en_word = st.text_input("Перевод на английский язык:", placeholder="например, sun")
        submitted = st.form_submit_button("Добавить слово")
        if submitted:
            if not ru_word.strip() or not en_word.strip():
                st.warning("Заполните оба поля: русское слово и его перевод.")
            else:
                if add_personal_word(st.session_state.user_id, ru_word, en_word):
                    updated_words = get_user_words(st.session_state.user_id)
                    personal_count = sum(1 for w in updated_words if w["word_type"] == "personal")
                    st.success(
                        f"Слово «{ru_word.strip()} — {en_word.strip()}» добавлено! "
                        f"Всего слов в обучении: **{len(updated_words)}** (персональных: **{personal_count}**)."
                    )
                else:
                    st.error("Такое слово уже есть в общем или вашем личном словаре.")


def render_delete_word_tab(words):
    # Вкладка удаления персонального слова
    st.subheader("🗑️ Удалить слово из личного словаря")
    personal_words = [w for w in words if w["word_type"] == "personal"]
    if not personal_words:
        st.info("У вас пока нет персональных слов для удаления.")
        return
    options_map = {f"{w['russian_word']} — {w['english_word']} (ID: {w['id']})": w["id"] for w in personal_words}
    selected_label = st.selectbox("Выберите слово для удаления:", list(options_map.keys()))
    if st.button("Удалить выбранное слово", type="primary"):
        word_id = options_map[selected_label]
        if delete_personal_word(st.session_state.user_id, word_id):
            if (
                st.session_state.current_word
                and st.session_state.current_word["word_type"] == "personal"
                and st.session_state.current_word["id"] == word_id
            ):
                st.session_state.current_word = None
            st.success(f"Слово «{selected_label}» удалено.")
            st.rerun()


def render_statistics_tab(user_id):
    # Вкладка статистики
    st.subheader("📊 Ваша статистика обучения")
    stats = get_statistics(user_id)
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Изучалось слов", stats["studied_words"])
    col2.metric("Всего попыток", stats["total_attempts"])
    col3.metric("Правильных ответов", stats["total_correct"])
    col4.metric("Точность", f"{stats['accuracy']}%")
    st.divider()
    if stats["history"]:
        df = pd.DataFrame(stats["history"])
        df["word_type"] = df["word_type"].map({"common": "Общий словарь", "personal": "Личный словарь"})
        df = df.rename(
            columns={
                "russian_word": "Русское слово",
                "english_word": "Английский перевод",
                "word_type": "Тип словаря",
                "correct_answers": "Верных ответов",
                "total_attempts": "Всего попыток",
                "last_reviewed": "Последняя попытка",
            }
        )
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("Статистика пока пуста.")


def render_schema():
    # Вкладка схемы БД
    st.subheader("🗄️ Схема базы данных PostgreSQL (english_card)")
    st.markdown("База состоит из **4 таблиц**: `users`, `common_words`, `user_words`, `learning_stats`.")
    st.code("[users] 1 --- N [user_words]\n[users] 1 --- N [learning_stats]\n[common_words] (общий словарь)", language="text")


def main():
    # Главная функция приложения
    st.title("📚 EnglishCard — Изучай английский с удовольствием!")
    defaults = {
        "user_id": None,
        "username": None,
        "current_word": None,
        "current_options": [],
        "answer_feedback": None,
        "is_answered_correctly": False,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val

    try:
        init_database()
    except psycopg2.Error as err:
        st.error(f"Ошибка подключения к PostgreSQL: {err}")
        return

    render_sidebar()

    if st.session_state.user_id:
        words = get_user_words(st.session_state.user_id)
        tab1, tab2, tab3, tab4, tab5 = st.tabs(
            ["📖 Изучение", "➕ Добавить слово", "🗑️ Удалить слово", "📊 Статистика", "🗄️ Схема БД"]
        )
        with tab1:
            render_study_tab(words)
        with tab2:
            render_add_word_tab()
        with tab3:
            render_delete_word_tab(words)
        with tab4:
            render_statistics_tab(st.session_state.user_id)
        with tab5:
            render_schema()
    else:
        st.info("👋 **Добро пожаловать в EnglishCard!** Введите ваше имя в меню слева, чтобы начать обучение.")
        render_schema()


if __name__ == "__main__":
    main()

