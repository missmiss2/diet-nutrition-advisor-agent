from uuid import uuid4

from utils.db import db_cursor, query_db

def new_conversation_id():
    return uuid4().hex


def latest_conversation(user_id):
    row = query_db(
        """SELECT COALESCE(conversation_id, 'legacy') AS id FROM chat_history
        WHERE user_id=%s ORDER BY id DESC LIMIT 1""",
        (user_id,), fetch_one=True,
    )
    return row["id"] if row else new_conversation_id()


def load_messages(user_id, conversation_id):
    if conversation_id == "legacy":
        criteria = "(conversation_id IS NULL OR conversation_id=%s)"
    else:
        criteria = "conversation_id=%s"
    rows = query_db(
        f"""SELECT role, content FROM chat_history WHERE user_id=%s AND {criteria}
        ORDER BY id""",
        (user_id, conversation_id),
    )
    return list(rows)


def list_conversations(user_id):
    return query_db(
        """WITH recent AS (
            SELECT COALESCE(conversation_id,'legacy') AS id, COUNT(*) AS message_count,
                   MAX(chat_history.id) AS latest_id,
                   MIN(CASE WHEN role='user' THEN chat_history.id END) AS first_user_message
            FROM chat_history WHERE user_id=%s
            GROUP BY COALESCE(conversation_id,'legacy')
        )
        SELECT recent.id, recent.message_count, recent.latest_id,
               COALESCE(LEFT(first_message.content, 60), '未命名对话') AS title,
               latest_message.created_at AS updated
        FROM recent
        LEFT JOIN chat_history AS first_message ON first_message.id=recent.first_user_message
        JOIN chat_history AS latest_message ON latest_message.id=recent.latest_id
        ORDER BY recent.latest_id DESC""",
        (user_id,),
    )


def save_exchange(user_id, conversation_id, question, answer):
    with db_cursor(write=True) as cursor:
        cursor.executemany(
            "INSERT INTO chat_history (user_id, conversation_id, role, content) VALUES (%s,%s,%s,%s)",
            [(user_id, conversation_id, "user", question), (user_id, conversation_id, "assistant", answer)],
        )
