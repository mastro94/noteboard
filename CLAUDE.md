# noteboard

Kanban multi-board (task, tag, priorità, assegnatari, inviti con ruoli viewer/editor/admin) con bot Telegram. Repo **pubblico** `github.com/mastro94/noteboard`: mai segreti nel repo, stanno solo nel `.env` della Pi.

## Struttura
- `api/`: backend FastAPI (si importa con `api/` nel path: `from controllers import ...`). `routers/router.py` → `controllers/` (logica + permessi per board: `_board_acl.py`) → `schemas/` (modelli SQLAlchemy + DTO Pydantic nello stesso file). `main.py` crea le tabelle, mappa gli errori in `{"message": ...}` (il FE legge `message`) e serve la build del FE da `STATIC_DIR`.
- Auth: solo Firebase. `POST /auth/firebase` verifica l'ID token con PyJWT sulle chiavi pubbliche di Google (niente firebase-admin/service account), rifiuta email non verificate, crea utente + board "My Board" al primo accesso, restituisce un JWT HS256 (`JWT_SECRET` obbligatoria).
- `bot/main.py`: bot Telegram (python-telegram-bot), agisce come `BOT_USER_EMAIL` chiamando direttamente i controller (stessi permessi del sito). Testo = nuovo task con pulsanti board/priorità/tag (`nb:nb|np|nt|ok|no`), `/board` con pulsanti sposta (`nb:mv`) / elimina (`nb:rm`) / cambia board (`nb:v`), riepilogo task aperti alle 8:00 Europe/Rome. Stato dei messaggi in `user_data` (solo memoria), solo `ALLOWED_CHAT_ID`.
- `FE/`: React 18 + Vite 5, base `/`, `VITE_API_BASE` vuoto in produzione (stessa origine), `http://localhost:8000` in dev. `App.jsx` monolitico.
- SQLite in WAL su `/data/noteboard.db` (volume `./data`), condiviso da API e bot.
- `BE/` (vecchio Flask per PythonAnywhere) e `docs/` (vecchia build GitHub Pages) sono obsoleti.

## Comandi
- Test: `.venv/bin/pytest -q tests` (setup: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`)
- API locale: `JWT_SECRET=dev .venv/bin/uvicorn main:app --app-dir api --reload` (serve anche `FE/dist` se esiste)
- FE dev: `cd FE && npm install && npm run dev` (API su :8000)
- Bot locale: `TELEGRAM_TOKEN=... ALLOWED_CHAT_ID=... BOT_USER_EMAIL=... JWT_SECRET=dev .venv/bin/python -m bot.main`

## Deploy (Pi, `~/Desktop/PiProjects/noteboard`, clone git)
- Aggiornare: `git push` poi `ssh pi '~/Desktop/PiProjects/noteboard/scripts/update.sh'`
- Container: `web` (127.0.0.1:8086) e `bot`; `.env` sulla Pi (vedi `.env.example`), `JWT_SECRET` generato sulla Pi.
- Accesso solo tailnet: `tailscale serve --bg --https=10000 http://127.0.0.1:8086` → `https://francesco-desktop.tail25f2c7.ts.net:10000`. Il dominio va negli Authorized domains di Firebase Auth.
