import dataclasses

import sqlalchemy

from .. import db
from .. import idol
from ..db import main
from ..db import unit


@dataclasses.dataclass
class Increment:
    value: int


async def update(
    context: idol.BasicSchoolIdolContext,
    user: main.User,
    /,
    unit_id: int,
    rank_max: bool = False,
    love_max: bool = False,
    rank_level_max: bool = False,
    highest_love: int | Increment = 0,
    favorite_point: int | Increment = 0,
    sign_flag: bool = False,
    *,
    flush: bool = True,
):
    q = sqlalchemy.select(main.Album).where(main.Album.user_id == user.id, main.Album.unit_id == unit_id)
    result = await context.db.main.execute(q)
    album = result.scalar()

    if album is None:
        album = main.Album(user_id=user.id, unit_id=unit_id)
        context.db.main.add(album)

    album.rank_max_flag = rank_max or album.rank_max_flag
    album.love_max_flag = love_max or album.love_max_flag
    album.rank_level_max_flag = rank_level_max or album.rank_level_max_flag
    album.sign_flag = sign_flag or album.sign_flag

    if isinstance(highest_love, Increment):
        album.highest_love_per_unit = album.highest_love_per_unit + highest_love.value
    else:
        album.highest_love_per_unit = max(album.highest_love_per_unit, highest_love)
    if isinstance(favorite_point, Increment):
        album.favorite_point = album.favorite_point + favorite_point.value
    else:
        album.favorite_point = max(album.favorite_point, favorite_point)

    if flush:
        await context.db.main.flush()


async def all(context: idol.BasicSchoolIdolContext, user: main.User):
    q = sqlalchemy.select(main.Album).where(main.Album.user_id == user.id)
    result = await context.db.main.execute(q)
    return list(result.scalars())


async def all_ranking(context: idol.BasicSchoolIdolContext, user: main.User):
    card_limit = 50
    member_limit = 3
    q = (
        sqlalchemy.select(main.Album)
        .where(main.Album.user_id == user.id)
        .order_by(main.Album.favorite_point.desc(), main.Album.id.desc())
    )
    result = await context.db.main.execute(q.limit(card_limit))
    cards = list(result.scalars())
    if len(cards) < card_limit:
        return cards

    # Keep the top cards and the highest-ranked representative of each member.
    member_ids: set[int] = set()
    representatives: set[int] = set()
    for index, card in enumerate(cards):
        info = await db.get_decrypted_row(context.db.unit, unit.Unit, card.unit_id)
        if info is not None and info.unit_type_id not in member_ids:
            representatives.add(index)
            member_ids.add(info.unit_type_id)
            if len(member_ids) == member_limit:
                return cards

    # The client always draws three member icons. Fill missing slots from the rest of the album.
    result = await context.db.main.execute(q.where(main.Album.id.not_in([card.id for card in cards])))
    extra_cards: list[main.Album] = []
    for card in result.scalars():
        info = await db.get_decrypted_row(context.db.unit, unit.Unit, card.unit_id)
        if info is not None and info.unit_type_id not in member_ids:
            extra_cards.append(card)
            member_ids.add(info.unit_type_id)
            if len(member_ids) == member_limit:
                break

    client_order = sorted(range(card_limit), key=lambda index: (-cards[index].favorite_point, cards[index].unit_id))
    protected_indices = representatives.union(client_order[:member_limit])
    replaceable_indices = (index for index in reversed(range(card_limit)) if index not in protected_indices)
    for _ in extra_cards:
        del cards[next(replaceable_indices)]
    return cards + extra_cards


async def all_series(context: idol.BasicSchoolIdolContext):
    q = sqlalchemy.select(unit.AlbumSeries)
    result = await context.db.unit.execute(q)
    return {i.album_series_id: list() for i in result.scalars()}


async def count_album_with(
    context: idol.BasicSchoolIdolContext, user: main.User, *criteria: sqlalchemy.ColumnElement[bool]
):
    q = (
        sqlalchemy.select(sqlalchemy.func.count())
        .select_from(main.Album)
        .where(main.Album.user_id == user.id, *criteria)
    )
    qc = await context.db.main.execute(q)
    return qc.scalar() or 0


async def has_ever_got_unit(context: idol.BasicSchoolIdolContext, user: main.User, unit_id: int):
    q = sqlalchemy.select(main.Album).where(main.Album.user_id == user.id, main.Album.unit_id == unit_id)
    result = await context.db.main.execute(q)
    return result.scalar() is not None
