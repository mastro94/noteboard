import os
from datetime import datetime, timedelta

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from schemas.user import User
from services.db_service import get_db

JWT_SECRET = os.environ["JWT_SECRET"]  # obbligatorio: con un default pubblico chiunque firma token validi
JWT_EXPIRE_HOURS = int(os.environ.get("JWT_EXPIRE_HOURS", "72"))
security = HTTPBearer(auto_error=False)


def make_token(user_id: int) -> str:
    exp = datetime.utcnow() + timedelta(hours=JWT_EXPIRE_HOURS)
    return jwt.encode({"uid": user_id, "exp": exp}, JWT_SECRET, algorithm="HS256")


def get_current_user(
    cred: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
):
    if not cred or cred.scheme.lower() != "bearer":
        raise HTTPException(401, "Unauthorized")
    try:
        payload = jwt.decode(cred.credentials, JWT_SECRET, algorithms=["HS256"])
    except Exception:
        raise HTTPException(401, "Unauthorized")
    uid = payload.get("uid")
    u = db.get(User, uid) if uid else None
    if not u:
        raise HTTPException(401, "Unauthorized")
    return u
