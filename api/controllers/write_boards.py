from fastapi import HTTPException
from sqlalchemy.orm import Session
from schemas.board import Board, BoardMember
from schemas.invite import BoardInvite
from schemas.tag import Tag, TaskTag
from schemas.task import Task

PROTECT_LAST_BOARD = True

def create_board(db: Session, user_id: int, title: str) -> Board:
    title = (title or "").strip()
    if not title:
        raise HTTPException(400, "title required")
    if len(title) > 100:
        raise HTTPException(400, "title too long (max 100)")
    b = Board(user_id=user_id, title=title)
    db.add(b); db.commit(); db.refresh(b)
    return b

def rename_board(db: Session, user_id: int, board_id: int, title: str) -> Board:
    title = (title or "").strip()
    if not title:
        raise HTTPException(400, "title required")
    if len(title) > 100:
        raise HTTPException(400, "title too long (max 100)")

    b = db.query(Board).filter_by(id=board_id).first()
    if not b:
        raise HTTPException(404, "board not found")
    if b.user_id != user_id:
        raise HTTPException(403, "only owner can rename board")

    b.title = title
    db.commit(); db.refresh(b)
    return b

def delete_board(db: Session, user_id: int, board_id: int) -> None:
    b = db.query(Board).filter_by(id=board_id).first()
    if not b:
        raise HTTPException(404, "board not found")
    if b.user_id != user_id:
        raise HTTPException(403, "only owner can delete board")

    if PROTECT_LAST_BOARD:
        count = db.query(Board).filter_by(user_id=user_id).count()
        if count <= 1:
            raise HTTPException(400, "cannot delete the last board")

    # SQLite non applica le foreign key: si cancella a mano tutto ciò che appartiene alla board
    task_ids = db.query(Task.id).filter(Task.board_id == b.id)
    db.query(TaskTag).filter(TaskTag.task_id.in_(task_ids)).delete(synchronize_session=False)
    db.query(Task).filter(Task.board_id == b.id).delete(synchronize_session=False)
    db.query(Tag).filter(Tag.board_id == b.id).delete(synchronize_session=False)
    db.query(BoardMember).filter(BoardMember.board_id == b.id).delete(synchronize_session=False)
    db.query(BoardInvite).filter(BoardInvite.board_id == b.id).delete(synchronize_session=False)

    db.delete(b)
    db.commit()
