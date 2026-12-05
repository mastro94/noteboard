from sqlalchemy.orm import Session

from controllers._board_acl import get_role_on_board
from schemas.tag import Tag


def list_tags(db: Session, user_id: int, board_id: int):
    get_role_on_board(db, board_id, user_id)
    return db.query(Tag).filter_by(board_id=board_id).order_by(Tag.name.asc()).all()
