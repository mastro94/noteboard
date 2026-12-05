from datetime import datetime

from fastapi import HTTPException
from sqlalchemy.orm import Session

from controllers._board_acl import get_role_on_board
from schemas.tag import Tag, TaskTag


def _admin_tag(db: Session, user_id: int, board_id: int, tag_id: int) -> Tag:
    if get_role_on_board(db, board_id, user_id) != "admin":
        raise HTTPException(403, "forbidden")
    t = db.query(Tag).filter_by(id=tag_id, board_id=board_id).first()
    if not t:
        raise HTTPException(404, "tag not found")
    return t


def _check_name(db: Session, board_id: int, name: str, exclude_id: int | None = None) -> str:
    name = (name or "").strip()
    if not name or len(name) > 50:
        raise HTTPException(400, "invalid name")
    q = db.query(Tag).filter(Tag.board_id == board_id, Tag.name == name)
    if exclude_id is not None:
        q = q.filter(Tag.id != exclude_id)
    if q.first():
        raise HTTPException(409, "tag already exists")
    return name


def create_tag(db: Session, user_id: int, board_id: int, name: str, color: str | None):
    if get_role_on_board(db, board_id, user_id) != "admin":
        raise HTTPException(403, "forbidden")
    t = Tag(user_id=user_id, board_id=board_id, name=_check_name(db, board_id, name),
            color=(color or "").strip()[:7] or None)
    db.add(t); db.commit(); db.refresh(t)
    return t


def update_tag(db: Session, user_id: int, board_id: int, tag_id: int, body):
    t = _admin_tag(db, user_id, board_id, tag_id)
    if body.name is not None:
        t.name = _check_name(db, board_id, body.name, exclude_id=t.id)
    if "color" in body.model_fields_set:
        t.color = (body.color or "").strip()[:7] or None
    t.updated_at = datetime.utcnow()
    db.commit(); db.refresh(t)
    return t


def delete_tag(db: Session, user_id: int, board_id: int, tag_id: int):
    t = _admin_tag(db, user_id, board_id, tag_id)
    db.query(TaskTag).filter(TaskTag.tag_id == t.id).delete(synchronize_session=False)
    db.delete(t)
    db.commit()
