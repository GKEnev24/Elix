"""Assistant conversations."""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.orm import Session, selectinload

from app.models import ChatMessage, Conversation

from ._common import NotFound, as_uuid


def create_conversation(session: Session, user_id, *, title: str | None = None) -> Conversation:
    conversation = Conversation(user_id=as_uuid(user_id), title=title)
    session.add(conversation)
    session.flush()
    return conversation


def get_conversation(session: Session, user_id, conversation_id) -> Conversation:
    """With its messages, oldest first."""
    conversation = session.scalar(
        sa.select(Conversation)
        .options(selectinload(Conversation.messages))
        .where(
            Conversation.id == as_uuid(conversation_id),
            Conversation.user_id == as_uuid(user_id),
        )
    )
    if conversation is None:
        raise NotFound("conversation")
    return conversation


def list_conversations(session: Session, user_id, *, limit: int = 50) -> list[Conversation]:
    """Most recently used first, without messages."""
    return list(
        session.scalars(
            sa.select(Conversation)
            .where(Conversation.user_id == as_uuid(user_id))
            .order_by(Conversation.updated_at.desc())
            .limit(limit)
        )
    )


def conversation_summaries(
    session: Session, user_id, *, limit: int = 50
) -> list[tuple[Conversation, int]]:
    """(conversation, message count), most recently used first, in one query.

    For the conversation list: it never loads the messages themselves.
    """
    # counted per conversation through its index, so other users' messages are never read
    count = (
        sa.select(sa.func.count())
        .where(ChatMessage.conversation_id == Conversation.id)
        .correlate(Conversation)
        .scalar_subquery()
    )
    rows = session.execute(
        sa.select(Conversation, count)
        .where(Conversation.user_id == as_uuid(user_id))
        .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
        .limit(limit)
    )
    return [(conversation, int(n)) for conversation, n in rows]


def add_message(
    session: Session,
    user_id,
    conversation_id,
    *,
    role: str,
    content: str,
    crisis: bool = False,
    log: dict | None = None,
) -> ChatMessage:
    """`log` is what the assistant noted (assistant messages only), stored as JSON."""
    if log is not None and role != "assistant":
        raise ValueError("only assistant messages carry a log")
    conversation = get_conversation(session, user_id, conversation_id)
    message = ChatMessage(role=role, content=content, crisis=crisis, log=log)
    conversation.messages.append(message)
    # moves the conversation to the top of the list
    conversation.updated_at = sa.func.now()
    if conversation.title is None and role == "user":
        conversation.title = content.strip()[:60] or None
    session.flush()
    return message


def recent_messages(
    session: Session, user_id, conversation_id, limit: int = 20
) -> list[ChatMessage]:
    """The last messages, oldest first, to give the model as history."""
    get_conversation(session, user_id, conversation_id)
    rows = list(
        session.scalars(
            sa.select(ChatMessage)
            .where(ChatMessage.conversation_id == as_uuid(conversation_id))
            .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
            .limit(limit)
        )
    )
    return rows[::-1]


def delete_conversation(session: Session, user_id, conversation_id) -> None:
    session.delete(get_conversation(session, user_id, conversation_id))
    session.flush()
