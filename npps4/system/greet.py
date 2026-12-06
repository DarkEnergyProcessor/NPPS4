import sqlalchemy

from .. import idol
from ..db import main

PAGE_SIZE = 40


async def send(
    context: idol.BasicSchoolIdolContext,
    /,
    current_user: main.User,
    target_user: main.User,
    message: str,
    replied_notice_id: int | None,
) -> bool:
    if replied_notice_id is not None:
        q = sqlalchemy.select(main.Greeting).where(
            main.Greeting.id == replied_notice_id,
            main.Greeting.sender_id == target_user.id,
            main.Greeting.recipient_id == current_user.id,
            main.Greeting.recipient_deleted == False,
        )
        parent = await context.db.main.scalar(q)
        if parent is None:
            return False
        parent.replied = True

    context.db.main.add(
        main.Greeting(
            sender_id=current_user.id,
            recipient_id=target_user.id,
            message=message,
            replied_notice_id=replied_notice_id,
        )
    )
    return True


async def delete(
    context: idol.BasicSchoolIdolContext, /, current_user: main.User, mail_notice_id: int, is_send_mail: bool
) -> bool:
    owner_field = main.Greeting.sender_id if is_send_mail else main.Greeting.recipient_id
    q = sqlalchemy.select(main.Greeting).where(main.Greeting.id == mail_notice_id, owner_field == current_user.id)
    greeting = await context.db.main.scalar(q)
    if greeting is None:
        return False

    if is_send_mail:
        greeting.sender_deleted = True
    else:
        greeting.recipient_deleted = True

    if greeting.sender_deleted and greeting.recipient_deleted:
        # For privacy
        greeting.message = None

    return True


async def inbox(context: idol.BasicSchoolIdolContext, /, current_user: main.User, next_id: int):
    q = (
        sqlalchemy.select(main.Greeting, main.User)
        .join(main.User, main.User.id == main.Greeting.sender_id)
        .where(main.Greeting.recipient_id == current_user.id, main.Greeting.recipient_deleted == False)
    )
    if next_id:
        q = q.where(main.Greeting.id <= next_id)

    q = q.order_by(main.Greeting.id.desc()).limit(PAGE_SIZE + 1)

    rows = (await context.db.main.execute(q)).all()
    page: list[tuple[main.Greeting, main.User, bool]] = []
    for row, player in rows[:PAGE_SIZE]:
        page.append((row, player, row.readed))
        row.readed = True

    return page, rows[PAGE_SIZE][0].id if len(rows) > PAGE_SIZE else 0


async def sent(
    context: idol.BasicSchoolIdolContext, /, current_user: main.User, notice_id: int | None, is_previous: bool
):
    q = (
        sqlalchemy.select(sqlalchemy.func.count())
        .select_from(main.Greeting)
        .where(main.Greeting.sender_id == current_user.id, main.Greeting.sender_deleted == False)
    )
    total = await context.db.main.scalar(q) or 0

    q = (
        sqlalchemy.select(main.Greeting, main.User)
        .join(main.User, main.User.id == main.Greeting.recipient_id)
        .where(main.Greeting.sender_id == current_user.id, main.Greeting.sender_deleted == False)
    )
    newer = notice_id is not None and not is_previous
    if notice_id is not None:
        q = q.where(main.Greeting.id > notice_id if newer else main.Greeting.id < notice_id)
    q = q.order_by(main.Greeting.id.asc() if newer else main.Greeting.id.desc()).limit(PAGE_SIZE + 1)

    rows = (await context.db.main.execute(q)).all()
    page = [(row, player) for row, player in rows[:PAGE_SIZE]]
    if newer:
        page.reverse()

    return page, len(rows) > PAGE_SIZE, total or 0


async def count_unread(context: idol.BasicSchoolIdolContext, /, current_user: main.User) -> int:
    q = (
        sqlalchemy.select(sqlalchemy.func.count())
        .select_from(main.Greeting)
        .where(
            main.Greeting.recipient_id == current_user.id,
            main.Greeting.recipient_deleted == False,
            main.Greeting.readed == False,
        )
    )
    return (await context.db.main.scalar(q)) or 0
