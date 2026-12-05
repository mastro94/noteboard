"""Bot Telegram di noteboard: agisce come l'utente BOT_USER_EMAIL usando gli stessi controller (e permessi) dell'API."""
import os
import sys
from datetime import time
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "api"))

from fastapi import HTTPException  # noqa: E402
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update  # noqa: E402
from telegram.error import BadRequest  # noqa: E402
from telegram.ext import (Application, CallbackQueryHandler, CommandHandler, ContextTypes,  # noqa: E402
                          MessageHandler, filters)

import schemas.invite, schemas.tag  # noqa: E401,E402,F401  registra le tabelle
from controllers import read_boards, read_tags, read_tasks, write_tasks  # noqa: E402
from schemas.task import TaskCreateIn, TaskUpdateIn  # noqa: E402
from schemas.user import User  # noqa: E402
from services.db_service import Base, SessionLocal, engine  # noqa: E402

TZ = ZoneInfo("Europe/Rome")
PRIOS = [("LOW", "bassa"), ("MEDIUM", "media"), ("HIGH", "alta"), ("HIGHEST", "urgente")]
STATUS = {"todo": "📋 Da fare", "in_progress": "⏳ In corso", "done": "✅ Fatto"}
NEXT = {"todo": "in_progress", "in_progress": "done"}
HELP = ("Scrivi il titolo di un task per aggiungerlo, poi scegli board, priorità e tag con i pulsanti.\n"
        "/board per vedere e spostare i task, ogni mattina alle 8 il riepilogo dei task aperti.")


def _b(text: str, data: str = "nb:-") -> InlineKeyboardButton:
    return InlineKeyboardButton(text, callback_data=data)


# ---------- testi e tastiere (puri, testati) ----------
def new_task_text(title: str) -> str:
    return f"🆕 {title}\nScegli board, priorità e tag:"


def new_task_keyboard(state: dict, boards: list, tags: list) -> InlineKeyboardMarkup:
    mark = lambda on, label: ("✓ " if on else "") + label
    rows = []
    if len(boards) > 1:
        rows.append([_b(mark(b.id == state["board_id"], b.title), f"nb:nb:{b.id}") for b in boards])
    rows.append([_b(mark(p == state["priority"], label), f"nb:np:{p}") for p, label in PRIOS])
    tag_btns = [_b(mark(t.id in state["tag_ids"], f"#{t.name}"), f"nb:nt:{t.id}") for t in tags]
    rows += [tag_btns[i:i + 3] for i in range(0, len(tag_btns), 3)]
    rows.append([_b("✅ Crea", "nb:ok"), _b("✖ Annulla", "nb:no")])
    return InlineKeyboardMarkup(rows)


def board_text(board, tasks: list) -> str:
    lines = [f"🗂 {board.title}"]
    for st, label in STATUS.items():
        items = [t for t in tasks if t.status == st]
        if st == "done":
            if items:
                lines.append(f"\n{label}: {len(items)}")
            continue
        lines.append(f"\n{label}")
        lines += [f"• {t.title}" + ("" if t.priority == "LOW" else f" ({dict(PRIOS)[t.priority]})") for t in items]
        if not items:
            lines.append("—")
    return "\n".join(lines)


def board_keyboard(board_id: int, boards: list, tasks: list) -> InlineKeyboardMarkup:
    rows = []
    if len(boards) > 1:
        rows.append([_b(("✓ " if b.id == board_id else "") + b.title, f"nb:v:{b.id}") for b in boards])
    for t in tasks:
        if t.status in NEXT:
            arrow = "▶" if t.status == "todo" else "✓"
            rows.append([_b(f"{arrow} {t.title}", f"nb:mv:{board_id}:{t.id}"),
                         _b("🗑", f"nb:rm:{board_id}:{t.id}")])
    return InlineKeyboardMarkup(rows)


def digest_text(per_board: list[tuple]) -> str:
    """per_board: [(board, tasks)]; solo i task non fatti."""
    parts = []
    for board, tasks in per_board:
        open_ = [t for t in tasks if t.status != "done"]
        if open_:
            parts.append(f"🗂 {board.title}\n" + "\n".join(
                f"{'⏳' if t.status == 'in_progress' else '•'} {t.title}" for t in open_))
    return "☀️ Task aperti\n\n" + "\n\n".join(parts) if parts else "☀️ Nessun task aperto."


# ---------- accesso al DB come utente del bot ----------
def _user_id(db) -> int:
    u = db.query(User).filter(User.email == os.environ["BOT_USER_EMAIL"].lower()).first()
    if not u:
        raise HTTPException(404, "utente non trovato: accedi una volta al sito con BOT_USER_EMAIL")
    return u.id


def _err(e: Exception) -> str:
    return f"⚠️ {e.detail}" if isinstance(e, HTTPException) else f"⚠️ Errore: {e}"


async def _edit(coro):
    try:
        await coro
    except BadRequest as e:  # pulsante già selezionato: Telegram rifiuta un messaggio identico
        if "not modified" not in str(e):
            raise


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(HELP)


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    title = update.message.text.strip()[:200]
    with SessionLocal() as db:
        try:
            uid = _user_id(db)
            boards = read_boards.list_boards(db, uid)
            if not boards:
                raise HTTPException(404, "nessuna board")
            last = context.user_data.get("last_board")
            bid = last if any(b.id == last for b in boards) else boards[-1].id  # la più vecchia
            state = {"title": title, "board_id": bid, "priority": "LOW", "tag_ids": set()}
            tags = read_tags.list_tags(db, uid, bid)
        except Exception as e:
            await update.message.reply_text(_err(e))
            return
        msg = await update.message.reply_text(new_task_text(title), reply_markup=new_task_keyboard(state, boards, tags))
    context.user_data.setdefault("pending", {})[msg.message_id] = state


async def show_board(update: Update, context: ContextTypes.DEFAULT_TYPE, board_id: int | None = None):
    q = update.callback_query
    with SessionLocal() as db:
        try:
            uid = _user_id(db)
            boards = read_boards.list_boards(db, uid)
            bid = board_id or context.user_data.get("last_board")
            board = next((b for b in boards if b.id == bid), boards[-1] if boards else None)
            if board is None:
                raise HTTPException(404, "nessuna board")
            tasks = read_tasks.list_tasks(db, uid, board.id, None)
            text, kb = board_text(board, tasks), board_keyboard(board.id, boards, tasks)
        except Exception as e:
            text, kb = _err(e), None
    if q:
        await _edit(q.edit_message_text(text, reply_markup=kb))
    else:
        await update.message.reply_text(text, reply_markup=kb)


async def board_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await show_board(update, context)


async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if q.message.chat_id != context.bot_data["chat_id"]:
        await q.answer()
        return
    _, action, *args = q.data.split(":")
    if action == "-":
        await q.answer()
        return
    if action in ("v", "mv", "rm"):
        board_id, note = int(args[0]), None
        if action != "v":
            with SessionLocal() as db:
                try:
                    uid = _user_id(db)
                    if action == "rm":
                        write_tasks.delete_task(db, uid, board_id, int(args[1]))
                    else:
                        t = next(t for t in read_tasks.list_tasks(db, uid, board_id, None) if t.id == int(args[1]))
                        write_tasks.update_task(db, uid, board_id, t.id, TaskUpdateIn(status=NEXT.get(t.status, "done")))
                except StopIteration:  # già cancellato da un altro messaggio o dal sito
                    note = "Task non trovato."
                except Exception as e:
                    await q.answer(_err(e)[:200], show_alert=True)
                    return
        context.user_data["last_board"] = board_id
        await q.answer(note)
        await show_board(update, context, board_id)
        return

    pending = context.user_data.setdefault("pending", {})
    state = pending.get(q.message.message_id)
    if state is None:  # es. bot riavviato: lo stato è solo in memoria
        await q.answer("Richiesta scaduta, riscrivi il task.")
        await q.edit_message_reply_markup(None)
        return
    if action == "no":
        del pending[q.message.message_id]
        await q.answer()
        await q.edit_message_text(f"✖ Annullato: {state['title']}")
        return
    with SessionLocal() as db:
        try:
            uid = _user_id(db)
            if action == "ok":
                write_tasks.create_task(db, uid, state["board_id"], TaskCreateIn(
                    board_id=state["board_id"], title=state["title"], priority=state["priority"],
                    tag_ids=sorted(state["tag_ids"])))
                board = next(b for b in read_boards.list_boards(db, uid) if b.id == state["board_id"])
                del pending[q.message.message_id]
                context.user_data["last_board"] = state["board_id"]
                await q.answer()
                await q.edit_message_text(f"✅ {state['title']} → {board.title}")
                return
            if action == "nb":
                state["board_id"], state["tag_ids"] = int(args[0]), set()  # i tag sono per board
            elif action == "np":
                state["priority"] = args[0]
            elif action == "nt":
                state["tag_ids"] ^= {int(args[0])}
            boards = read_boards.list_boards(db, uid)
            tags = read_tags.list_tags(db, uid, state["board_id"])
        except Exception as e:  # es. viewer sulla board scelta: i pulsanti restano per cambiare scelta
            await q.answer(_err(e)[:200], show_alert=True)
            return
    await q.answer()
    await _edit(q.edit_message_reply_markup(new_task_keyboard(state, boards, tags)))


async def daily_job(context: ContextTypes.DEFAULT_TYPE):
    try:
        with SessionLocal() as db:
            uid = _user_id(db)
            text = digest_text([(b, read_tasks.list_tasks(db, uid, b.id, None))
                                for b in read_boards.list_boards(db, uid)])
    except Exception as e:  # il job non deve mai morire; notifica l'errore
        text = _err(e)
    await context.bot.send_message(context.job.chat_id, text)


def main():
    Base.metadata.create_all(bind=engine)
    chat_id = int(os.environ["ALLOWED_CHAT_ID"])
    app = Application.builder().token(os.environ["TELEGRAM_TOKEN"]).build()
    app.bot_data["chat_id"] = chat_id
    only = filters.Chat(chat_id=chat_id) & filters.UpdateType.MESSAGE
    app.add_handler(CommandHandler(["start", "aiuto"], help_cmd, filters=only))
    app.add_handler(CommandHandler("board", board_cmd, filters=only))
    app.add_handler(MessageHandler(only & filters.TEXT & ~filters.COMMAND, on_text))
    app.add_handler(CallbackQueryHandler(on_button, pattern=r"^nb:"))
    app.job_queue.run_daily(daily_job, time=time(8, 0, tzinfo=TZ), chat_id=chat_id)
    app.run_polling()


if __name__ == "__main__":
    main()
