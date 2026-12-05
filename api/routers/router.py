from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from controllers import (read_boards, read_invites, read_tags, read_tasks, write_auth, write_boards,
                         write_invites, write_tags, write_tasks)
from schemas.board import BoardCreateIn, BoardOut, BoardRenameIn
from schemas.invite import InviteCreateIn, InviteCreateOut
from schemas.tag import TagCreateIn, TagOut, TagUpdateIn
from schemas.task import ReorderIn, TaskCreateIn, TaskOut, TaskUpdateIn
from security.jwt_auth import get_current_user
from services.db_service import get_db

router = APIRouter()


class FirebaseIn(BaseModel):
    id_token: str


@router.get("/health")
def health():
    return {"status": "ok"}


@router.post("/auth/firebase")
def auth_firebase(body: FirebaseIn, db: Session = Depends(get_db)):
    return write_auth.firebase_login(db, body.id_token)


@router.get("/me")
def me(u=Depends(get_current_user)):
    return {"id": u.id, "email": u.email, "username": u.username, "is_verified": u.is_verified}


# ---------- boards ----------
@router.get("/boards", response_model=list[BoardOut])
def list_boards(db: Session = Depends(get_db), u=Depends(get_current_user)):
    return read_boards.list_boards(db, u.id)


@router.post("/boards", response_model=BoardOut, status_code=201)
def create_board(body: BoardCreateIn, db: Session = Depends(get_db), u=Depends(get_current_user)):
    return write_boards.create_board(db, u.id, body.title)


@router.patch("/boards/{board_id}", response_model=BoardOut)
def rename_board(board_id: int, body: BoardRenameIn, db: Session = Depends(get_db), u=Depends(get_current_user)):
    return write_boards.rename_board(db, u.id, board_id, body.title)


@router.delete("/boards/{board_id}", status_code=204)
def delete_board(board_id: int, db: Session = Depends(get_db), u=Depends(get_current_user)):
    write_boards.delete_board(db, u.id, board_id)


@router.get("/boards/{board_id}/my-role")
def my_role(board_id: int, db: Session = Depends(get_db), u=Depends(get_current_user)):
    return {"role": read_boards.my_role(db, board_id, u.id)}


@router.get("/boards/{board_id}/users")
def board_users(board_id: int, db: Session = Depends(get_db), u=Depends(get_current_user)):
    return read_boards.board_users(db, board_id, u.id)


# ---------- invites ----------
@router.post("/boards/{board_id}/invites", response_model=InviteCreateOut)
def create_inv(board_id: int, body: InviteCreateIn, db: Session = Depends(get_db), u=Depends(get_current_user)):
    return write_invites.create_invite(db, board_id, u.id, body.email, body.role)


@router.get("/invites/{token}")
def preview_inv(token: str, db: Session = Depends(get_db)):
    return read_invites.preview_invite(db, token)


@router.post("/invites/{token}/accept")
def accept_inv(token: str, db: Session = Depends(get_db), u=Depends(get_current_user)):
    return write_invites.accept_invite(db, token, u.id, u.email)


# ---------- tags ----------
@router.get("/tags", response_model=list[TagOut])
def list_tags(board_id: int, db: Session = Depends(get_db), u=Depends(get_current_user)):
    return read_tags.list_tags(db, u.id, board_id)


@router.post("/tags", response_model=TagOut, status_code=201)
def create_tag(body: TagCreateIn, db: Session = Depends(get_db), u=Depends(get_current_user)):
    return write_tags.create_tag(db, u.id, body.board_id, body.name, body.color)


@router.patch("/tags/{tag_id}", response_model=TagOut)
def update_tag(tag_id: int, board_id: int, body: TagUpdateIn,
               db: Session = Depends(get_db), u=Depends(get_current_user)):
    return write_tags.update_tag(db, u.id, board_id, tag_id, body)


@router.delete("/tags/{tag_id}", status_code=204)
def delete_tag(tag_id: int, board_id: int, db: Session = Depends(get_db), u=Depends(get_current_user)):
    write_tags.delete_tag(db, u.id, board_id, tag_id)


# ---------- tasks ----------
@router.get("/tasks", response_model=list[TaskOut])
def list_tasks(board_id: int, status: str | None = None,
               db: Session = Depends(get_db), u=Depends(get_current_user)):
    return read_tasks.list_tasks(db, u.id, board_id, status)


@router.post("/tasks", response_model=TaskOut, status_code=201)
def create_task(body: TaskCreateIn, db: Session = Depends(get_db), u=Depends(get_current_user)):
    return write_tasks.create_task(db, u.id, body.board_id, body)


@router.patch("/tasks/{task_id}", response_model=TaskOut)
def update_task(task_id: int, board_id: int, body: TaskUpdateIn,
                db: Session = Depends(get_db), u=Depends(get_current_user)):
    return write_tasks.update_task(db, u.id, board_id, task_id, body)


@router.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: int, board_id: int, db: Session = Depends(get_db), u=Depends(get_current_user)):
    write_tasks.delete_task(db, u.id, board_id, task_id)


@router.post("/tasks/reorder")
def reorder(body: ReorderIn, db: Session = Depends(get_db), u=Depends(get_current_user)):
    return write_tasks.reorder_tasks(db, u.id, body.board_id, body.status, body.ordered_ids)
