import asyncio
import os
from types import SimpleNamespace as NS

os.environ["BOT_USER_EMAIL"] = "anna@x.it"

from test_api import auth, client  # noqa: F401  fixture e login condivisi

import bot.main as m


def labels(kb):
    return [[b.text for b in row] for row in kb.inline_keyboard]


def T(id, title, status="todo", priority="LOW"):
    return NS(id=id, title=title, status=status, priority=priority)


def test_new_task_keyboard():
    boards = [NS(id=2, title="Casa"), NS(id=1, title="Lavoro")]
    tags = [NS(id=5, name="spesa"), NS(id=6, name="urgente")]
    kb = m.new_task_keyboard({"board_id": 1, "priority": "HIGH", "tag_ids": {6}}, boards, tags)
    assert labels(kb) == [["Casa", "✓ Lavoro"], ["bassa", "media", "✓ alta", "urgente"],
                          ["#spesa", "✓ #urgente"], ["✅ Crea", "✖ Annulla"]]
    assert labels(m.new_task_keyboard({"board_id": 1, "priority": "LOW", "tag_ids": set()}, boards[:1], []))[0][0] == "✓ bassa"


def test_board_text_e_tastiera():
    tasks = [T(1, "Spesa", priority="HIGH"), T(2, "Report", "in_progress"), T(3, "Vecchio", "done")]
    assert m.board_text(NS(title="Casa"), tasks) == (
        "🗂 Casa\n\n📋 Da fare\n• Spesa (alta)\n\n⏳ In corso\n• Report\n\n✅ Fatto: 1")
    kb = m.board_keyboard(7, [NS(id=7, title="Casa")], tasks)
    assert labels(kb) == [["▶ Spesa", "🗑"], ["✓ Report", "🗑"]]
    assert kb.inline_keyboard[0][0].callback_data == "nb:mv:7:1"


def test_digest():
    assert m.digest_text([(NS(title="Casa"), [T(3, "x", "done")])]) == "☀️ Nessun task aperto."
    assert m.digest_text([(NS(title="Casa"), [T(1, "Spesa"), T(2, "Report", "in_progress")])]) == (
        "☀️ Task aperti\n\n🗂 Casa\n• Spesa\n⏳ Report")


class Q:
    def __init__(self, data):
        self.data, self.calls = data, []
        self.message = NS(message_id=9, chat_id=1)

    async def answer(self, text=None, show_alert=False):
        self.calls.append(("answer", text))

    async def edit_message_text(self, text, reply_markup=None):
        self.calls.append(("text", text))

    async def edit_message_reply_markup(self, kb):
        self.calls.append(("markup", kb))


def press(data, ctx):
    q = Q(data)
    asyncio.run(m.on_button(NS(callback_query=q), ctx))
    return q.calls


def test_flusso_crea_e_sposta(client, monkeypatch):  # noqa: F811
    h, bid = auth(client, monkeypatch, "anna@x.it")
    ctx = NS(bot_data={"chat_id": 1},
             user_data={"pending": {9: {"title": "Spesa", "board_id": bid, "priority": "LOW", "tag_ids": set()}}})
    press("nb:np:HIGH", ctx)
    assert press("nb:ok", ctx)[-1] == ("text", "✅ Spesa → My Board")
    t = client.get(f"/tasks?board_id={bid}", headers=h).json()[0]
    assert (t["title"], t["priority"], t["status"]) == ("Spesa", "HIGH", "todo")
    press(f"nb:mv:{bid}:{t['id']}", ctx)
    press(f"nb:mv:{bid}:{t['id']}", ctx)
    assert client.get(f"/tasks?board_id={bid}", headers=h).json()[0]["status"] == "done"
    press(f"nb:rm:{bid}:{t['id']}", ctx)
    assert client.get(f"/tasks?board_id={bid}", headers=h).json() == []
    assert press(f"nb:rm:{bid}:{t['id']}", ctx)[0] == ("answer", "⚠️ task not found")
    assert press("nb:ok", ctx)[0] == ("answer", "Richiesta scaduta, riscrivi il task.")
