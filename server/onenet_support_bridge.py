import html
import sqlite3
from pathlib import Path

DB_PATH = Path("/opt/onenet-api/data/onenet.db")
_STATES = {}


def _connect():
    if not DB_PATH.exists():
        raise RuntimeError("OneNet DB unavailable")
    conn = sqlite3.connect(str(DB_PATH), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=10000")
    return conn


def _user(tg_user, create=False):
    conn = _connect()
    try:
        row = conn.execute(
            "SELECT id,telegram_id,username,full_name,role,is_active FROM users WHERE telegram_id=?",
            (int(tg_user.id),),
        ).fetchone()
        if row is None and create:
            name = " ".join(x for x in (tg_user.first_name, tg_user.last_name) if x).strip()
            conn.execute(
                "INSERT INTO users(telegram_id,username,full_name,role) VALUES(?,?,?,'customer')",
                (int(tg_user.id), tg_user.username or None, name or None),
            )
            conn.commit()
            row = conn.execute(
                "SELECT id,telegram_id,username,full_name,role,is_active FROM users WHERE telegram_id=?",
                (int(tg_user.id),),
            ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def start_support(bot, chat_id, tg_user):
    try:
        user = _user(tg_user, create=True)
        if not user or not user["is_active"]:
            bot.send_message(chat_id, "دسترسی حساب شما به پشتیبانی فعال نیست.")
            return
        conn = _connect()
        try:
            if user["role"] in ("owner", "admin"):
                rows = conn.execute(
                    """SELECT t.id,t.status,u.full_name,u.username,
                       (SELECT message FROM support_messages m WHERE m.thread_id=t.id ORDER BY m.id DESC LIMIT 1) last_message
                       FROM support_threads t JOIN users u ON u.id=t.user_id
                       ORDER BY t.updated_at DESC,t.id DESC LIMIT 15"""
                ).fetchall()
                lines = ["💬 <b>صندوق پشتیبانی OneNet</b>"]
                for r in rows:
                    name = html.escape(r["full_name"] or r["username"] or "کاربر")
                    preview = html.escape((r["last_message"] or "")[:100])
                    status = {"open":"جدید","waiting":"در انتظار مشتری","closed":"بسته"}.get(r["status"],r["status"])
                    lines.append(f"#{r['id']} · <b>{name}</b> · {status}\n{preview}\n<code>/reply {r['id']} متن پاسخ</code>")
                if not rows:
                    lines.append("هنوز گفت‌وگویی ثبت نشده است.")
                lines.append("\nبازگشایی گفتگو: <code>/reopen_support thread_id</code>")
                bot.send_message(chat_id, "\n\n".join(lines), parse_mode="HTML")
                return
            if user["role"] not in ("customer", "reseller"):
                bot.send_message(chat_id, "این حساب اجازه استفاده از پشتیبانی مشتریان را ندارد.")
                return
            row = conn.execute(
                """SELECT id FROM support_threads WHERE user_id=? AND status IN ('open','waiting')
                   ORDER BY updated_at DESC,id DESC LIMIT 1""", (user["id"],)
            ).fetchone()
            if row:
                thread_id = int(row["id"])
            else:
                cur = conn.execute("INSERT INTO support_threads(user_id,status) VALUES(?,'open')",(user["id"],))
                thread_id = int(cur.lastrowid)
                conn.commit()
        finally:
            conn.close()
        _STATES[int(tg_user.id)] = thread_id
        bot.send_message(
            chat_id,
            f"💬 <b>گفت‌وگوی خصوصی با پشتیبانی</b>\n\nشماره گفتگو: <code>#{thread_id}</code>\nپیام خود را همین‌جا بفرستید؛ فقط Owner و Admin آن را می‌بینند.\nپایان گفتگو: <code>/support_end</code>",
            parse_mode="HTML",
        )
    except Exception as exc:
        print("Support open error:", type(exc).__name__)
        bot.send_message(chat_id, "فعلاً اتصال به پشتیبانی ممکن نیست. کمی بعد دوباره تلاش کنید.")


def handle_support_text(bot, message):
    text = (message.text or "").strip()
    tg_id = int(message.from_user.id)

    if text.startswith("/reply"):
        try:
            user = _user(message.from_user)
            if not user or not user["is_active"] or user["role"] not in ("owner","admin"):
                bot.send_message(message.chat.id, "⛔ فقط Owner و Admin اجازه پاسخ دارند.")
                return True
            parts = text.split(maxsplit=2)
            if len(parts) != 3 or not parts[1].isdigit() or not parts[2].strip():
                bot.send_message(message.chat.id, "فرمت: <code>/reply thread_id متن پاسخ</code>", parse_mode="HTML")
                return True
            thread_id, reply = int(parts[1]), parts[2].strip()
            if len(reply) > 4000:
                bot.send_message(message.chat.id, "حداکثر طول پیام ۴۰۰۰ کاراکتر است.")
                return True
            conn = _connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                thread = conn.execute(
                    """SELECT t.status,u.telegram_id FROM support_threads t
                       JOIN users u ON u.id=t.user_id WHERE t.id=?""",(thread_id,)
                ).fetchone()
                if not thread:
                    conn.rollback()
                    bot.send_message(message.chat.id, "گفتگو پیدا نشد.")
                    return True
                if thread["status"] == "closed":
                    conn.rollback()
                    bot.send_message(message.chat.id, "گفتگو بسته است؛ ابتدا /reopen_support را اجرا کنید.")
                    return True
                conn.execute(
                    "INSERT INTO support_messages(thread_id,sender_id,message) VALUES(?,?,?)",
                    (thread_id,user["id"],reply),
                )
                conn.execute(
                    "UPDATE support_threads SET status='waiting',updated_at=CURRENT_TIMESTAMP WHERE id=?",
                    (thread_id,),
                )
                conn.execute(
                    """INSERT INTO audit_logs(admin_id,action,entity_type,entity_id,details)
                       VALUES(?,'support_reply','support_thread',?,'Telegram bot reply')""",
                    (user["id"],thread_id),
                )
                conn.commit()
                customer_id = int(thread["telegram_id"])
            finally:
                conn.close()
            try:
                bot.send_message(customer_id,"💬 <b>پاسخ پشتیبانی OneNet</b>\n\n"+html.escape(reply),parse_mode="HTML")
                bot.send_message(message.chat.id,f"✅ پاسخ گفتگوی #{thread_id} ارسال شد.")
            except Exception:
                bot.send_message(message.chat.id,"پاسخ ثبت شد، اما ارسال تلگرامی به مشتری ناموفق بود.")
            return True
        except Exception as exc:
            print("Support reply error:",type(exc).__name__)
            bot.send_message(message.chat.id,"ثبت پاسخ ناموفق بود.")
            return True

    if text.startswith("/reopen_support"):
        try:
            user = _user(message.from_user)
            if not user or not user["is_active"] or user["role"] not in ("owner","admin"):
                bot.send_message(message.chat.id,"⛔ فقط Owner و Admin اجازه بازگشایی دارند.")
                return True
            parts=text.split()
            if len(parts)!=2 or not parts[1].isdigit():
                bot.send_message(message.chat.id,"فرمت: <code>/reopen_support thread_id</code>",parse_mode="HTML")
                return True
            thread_id=int(parts[1])
            conn=_connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                if not conn.execute("SELECT id FROM support_threads WHERE id=?",(thread_id,)).fetchone():
                    conn.rollback()
                    bot.send_message(message.chat.id,"گفتگو پیدا نشد.")
                    return True
                conn.execute("UPDATE support_threads SET status='open',updated_at=CURRENT_TIMESTAMP WHERE id=?",(thread_id,))
                conn.execute(
                    """INSERT INTO audit_logs(admin_id,action,entity_type,entity_id,details)
                       VALUES(?,'support_status','support_thread',?,'Reopened via Telegram bot')""",
                    (user["id"],thread_id),
                )
                conn.commit()
            finally:
                conn.close()
            bot.send_message(message.chat.id,f"✅ گفتگوی #{thread_id} بازگشایی شد.")
            return True
        except Exception as exc:
            print("Support reopen error:",type(exc).__name__)
            bot.send_message(message.chat.id,"بازگشایی گفتگو ناموفق بود.")
            return True

    if text == "/support_end":
        _STATES.pop(tg_id,None)
        bot.send_message(message.chat.id,"حالت پشتیبانی پایان یافت. برای شروع دوباره /support را بفرست.")
        return True

    thread_id=_STATES.get(tg_id)
    if not thread_id or text.startswith("/"):
        return False
    try:
        user=_user(message.from_user)
        if not user or not user["is_active"] or user["role"] not in ("customer","reseller"):
            _STATES.pop(tg_id,None)
            bot.send_message(message.chat.id,"برای شروع دوباره /support را بفرست.")
            return True
        if not text:
            return True
        if len(text)>4000:
            bot.send_message(message.chat.id,"حداکثر طول پیام ۴۰۰۰ کاراکتر است.")
            return True
        conn=_connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            thread=conn.execute(
                "SELECT status FROM support_threads WHERE id=? AND user_id=?",(thread_id,user["id"])
            ).fetchone()
            if not thread:
                conn.rollback()
                _STATES.pop(tg_id,None)
                bot.send_message(message.chat.id,"گفتگوی فعال پیدا نشد؛ دوباره /support را بفرست.")
                return True
            if thread["status"]=="closed":
                conn.rollback()
                _STATES.pop(tg_id,None)
                bot.send_message(message.chat.id,"این گفتگو بسته شده؛ برای گفتگوی جدید /support را بفرست.")
                return True
            conn.execute(
                "INSERT INTO support_messages(thread_id,sender_id,message) VALUES(?,?,?)",
                (thread_id,user["id"],text),
            )
            conn.execute(
                "UPDATE support_threads SET status='open',updated_at=CURRENT_TIMESTAMP WHERE id=?",(thread_id,)
            )
            admins=conn.execute(
                "SELECT telegram_id FROM users WHERE role IN ('owner','admin') AND is_active=1"
            ).fetchall()
            conn.commit()
            admin_ids=[int(r["telegram_id"]) for r in admins]
        finally:
            conn.close()
        bot.send_message(message.chat.id,"✅ پیام شما برای پشتیبانی ثبت شد.")
        name=html.escape(user["full_name"] or user["username"] or str(tg_id))
        preview=html.escape(text[:160])
        notice=f"📩 <b>پیام جدید پشتیبانی</b>\nگفتگو: <code>#{thread_id}</code>\nکاربر: {name} (<code>{tg_id}</code>)\n\n{preview}\n\n<code>/reply {thread_id} متن پاسخ</code>"
        for admin_id in admin_ids:
            try:
                bot.send_message(admin_id,notice,parse_mode="HTML")
            except Exception:
                pass
        return True
    except Exception as exc:
        print("Support message error:",type(exc).__name__)
        bot.send_message(message.chat.id,"ثبت پیام انجام نشد. دوباره تلاش کنید.")
        return True
