# noteboard

Kanban multi-board (task, tag, priorità, assegnatari, inviti con ruoli viewer/editor/admin). Repo **pubblico** `github.com/mastro94/noteboard`.

## Struttura
- `FE/`: React 18 + Vite 5. `src/App.jsx` (monolite ~1000 righe), `components/`, `services/` (`storageApi.js` REST, `storageLocal.js` localStorage, scelto da `VITE_MODE`), login Firebase (`services/firebaseAuth.js`) scambiato con un JWT del backend (`POST /auth/firebase`).
- `docs/`: build di produzione servita da GitHub Pages su `https://mastro94.github.io/noteboard/` (base `/noteboard/`).
- `BE/`: backend Flask in uso (`app.py`, unico file: modelli SQLAlchemy, auth JWT HS256, ACL per board). Deploy su PythonAnywhere (`noteboard_pythonanywhere_com_wsgi.py`, MySQL). Env obbligatoria `JWT_SECRET` (nessun default). Auth solo via Firebase con email verificata: `/auth/register` e `/auth/login` rimossi (account takeover).
- `migrationBE_fastAPI/`: porting FastAPI incompleto (mancano tag e `/auth/firebase`; poetry in `src/docker_entity`).
- `postmanCollection.json`: chiamate API.

## Comandi
- FE dev: `cd FE && npm install && npm run dev`
- FE build per Pages: `cd FE && npm run build:docs` (scrive in `../docs`, aggiunge `.nojekyll` e `404.html`)
- BE locale: `cd BE && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && JWT_SECRET=... .venv/bin/python app.py`
- BE test: `cd BE && .venv/bin/pytest -q`
- FastAPI: `cd migrationBE_fastAPI/src/docker_entity && ./startup.sh`

## Stato (2026-12-05)
- Backend PythonAnywhere spento ("Coming Soon"): il FE su Pages non funziona in modalità api.
- Test solo sull'auth del backend (`BE/test_app.py`).
- La password MySQL di PythonAnywhere è nella cronologia git pubblica (commit `6b8dd16`): considerarla compromessa.
