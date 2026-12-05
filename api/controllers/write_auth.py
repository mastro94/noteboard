import logging
import os

import jwt
from fastapi import HTTPException
from passlib.hash import pbkdf2_sha256
from sqlalchemy.orm import Session

from schemas.board import Board
from schemas.user import User
from security.jwt_auth import make_token

log = logging.getLogger(__name__)

PROJECT_ID = os.environ.get("FIREBASE_PROJECT_ID", "noteboard-dac65")
# chiavi pubbliche di Firebase Auth: niente service account (firebase-admin la pretende anche solo per verificare)
_jwks = jwt.PyJWKClient("https://www.googleapis.com/service_accounts/v1/jwk/securetoken@system.gserviceaccount.com")


def verify_firebase_token(id_token: str) -> dict:
    """Verifica di un ID token Firebase come da documentazione: RS256, aud = project, iss = securetoken."""
    key = _jwks.get_signing_key_from_jwt(id_token).key
    claims = jwt.decode(id_token, key, algorithms=["RS256"], audience=PROJECT_ID,
                        issuer=f"https://securetoken.google.com/{PROJECT_ID}",
                        options={"require": ["exp", "iat", "sub"]})
    if not claims["sub"]:
        raise jwt.InvalidTokenError("empty sub")
    return claims


def _unique_username(db: Session, base: str) -> str:
    base = base[:45] or "user"
    name, n = base, 1
    while db.query(User).filter(User.username == name).first():
        n += 1
        name = f"{base}{n}"
    return name


def firebase_login(db: Session, id_token: str):
    try:
        decoded = verify_firebase_token(id_token)
    except Exception as e:
        log.warning("firebase token rejected: %s", e)
        raise HTTPException(401, "invalid firebase token")
    email = (decoded.get("email") or "").lower()
    if not email:
        raise HTTPException(400, "email missing in firebase token")
    if not decoded.get("email_verified"):  # senza verifica chiunque potrebbe usare l'email di un altro
        raise HTTPException(403, "email not verified")

    u = db.query(User).filter(User.email == email).first()
    if not u:
        u = User(
            email=email,
            username=_unique_username(db, decoded.get("name") or email.split("@")[0]),
            password_hash=pbkdf2_sha256.hash(os.urandom(16).hex()),  # colonna NOT NULL, login solo via Firebase
            is_verified=True,
        )
        db.add(u)
        db.flush()
        db.add(Board(user_id=u.id, title="My Board"))  # il FE non crea board se la lista è vuota
        db.commit()
    return {"token": make_token(u.id),
            "user": {"id": u.id, "email": u.email, "username": u.username, "is_verified": u.is_verified}}
