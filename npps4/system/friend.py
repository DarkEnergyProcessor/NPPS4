import collections.abc
import enum

import sqlalchemy

from . import achievement
from . import advanced
from . import unit
from .. import const
from .. import idol
from ..db import main


class FriendQueryType(enum.IntEnum):
    FRIEND = 0
    PENDING = 1
    APPROVAL_WAIT = 2


class FriendSortBy(enum.IntEnum):
    PLAYER_LEVEL_ASC = 1
    PLAYER_LEVEL_DESC = 2
    SMILE_ASC = 3
    SMILE_DESC = 4
    COOL_ASC = 5
    COOL_DESC = 6
    PURE_ASC = 7
    PURE_DESC = 8
    LAST_LOGIN_ASC = 9
    LAST_LOGIN_DESC = 10


DESCENDING = set[FriendSortBy](
    (
        FriendSortBy.PLAYER_LEVEL_DESC,
        FriendSortBy.SMILE_DESC,
        FriendSortBy.COOL_DESC,
        FriendSortBy.PURE_DESC,
        FriendSortBy.LAST_LOGIN_DESC,
    )
)


async def _get_friend_object(context: idol.BasicSchoolIdolContext, /, uid1: int, uid2: int):
    q = sqlalchemy.select(main.Friends).where(
        ((main.Friends.requester_id == uid1) & (main.Friends.accepter_id == uid2))
        | ((main.Friends.requester_id == uid2) & (main.Friends.accepter_id == uid1))
    )
    result = await context.db.main.execute(q)
    return result.scalar()


async def status(
    context: idol.BasicSchoolIdolContext, /, current_user: main.User, target_user: main.User
) -> const.FRIEND_STATUS:
    if current_user.id == target_user.id:
        # huh
        return const.FRIEND_STATUS.FRIEND

    friend = await _get_friend_object(context, current_user.id, target_user.id)

    if friend is not None:
        if friend.accepted:
            return const.FRIEND_STATUS.FRIEND
        elif friend.accepter_id == current_user.id:
            return const.FRIEND_STATUS.APPROVAL_WAIT
        elif friend.requester_id == current_user.id:
            return const.FRIEND_STATUS.PENDING

    return const.FRIEND_STATUS.OTHER


async def send_request(context: idol.BasicSchoolIdolContext, /, current_user: main.User, target_user: main.User):
    if current_user.id == target_user.id:
        raise ValueError("cannot send friend request to yourself")
    if await status(context, current_user, target_user) != const.FRIEND_STATUS.OTHER:
        raise ValueError("friend request already sent")

    friend = main.Friends(requester_id=current_user.id, accepter_id=target_user.id, accepted=False)
    context.db.main.add(friend)
    await context.db.main.flush()


async def count_friends(context: idol.BasicSchoolIdolContext, /, player: main.User) -> int:
    query = (
        sqlalchemy.select(sqlalchemy.func.count())
        .select_from(main.Friends)
        .where(
            main.Friends.accepted,
            (main.Friends.requester_id == player.id) | (main.Friends.accepter_id == player.id),
        )
    )
    return (await context.db.main.execute(query)).scalar_one()


async def is_new_friends(
    context: idol.BasicSchoolIdolContext, /, current_user: main.User, user_ids: collections.abc.Sequence[int]
) -> list[bool]:
    if not user_ids:
        return []
    result = await context.db.main.scalars(
        sqlalchemy.select(main.NewFriends.accepter_id).where(
            main.NewFriends.requester_id == current_user.id, main.NewFriends.accepter_id.in_(user_ids)
        )
    )
    marked_ids = set(result)
    return [user_id in marked_ids for user_id in user_ids]


async def prune_new_friends_mark(
    context: idol.BasicSchoolIdolContext, /, current_user: main.User, user_ids: set[int]
) -> None:
    if user_ids:
        await context.db.main.execute(
            sqlalchemy.delete(main.NewFriends).where(
                main.NewFriends.requester_id == current_user.id, main.NewFriends.accepter_id.in_(user_ids)
            )
        )


def _friend_list_query(current_user: main.User, filter_type: FriendQueryType):
    outgoing = sqlalchemy.select(main.Friends.accepter_id).where(main.Friends.requester_id == current_user.id)
    incoming = sqlalchemy.select(main.Friends.requester_id).where(main.Friends.accepter_id == current_user.id)
    if filter_type == FriendQueryType.FRIEND:
        other_ids = outgoing.where(main.Friends.accepted).union(incoming.where(main.Friends.accepted))
    elif filter_type == FriendQueryType.PENDING:
        other_ids = outgoing.where(~main.Friends.accepted)
    else:
        other_ids = incoming.where(~main.Friends.accepted)

    has_center = (
        sqlalchemy.select(main.Unit.id)
        .where(main.Unit.id == main.User.center_unit_owning_user_id, main.Unit.user_id == main.User.id)
        .correlate(main.User)
        .exists()
    )
    return sqlalchemy.select(main.User).where(main.User.id.in_(other_ids), has_center)


async def count_friend_notifications(
    context: idol.BasicSchoolIdolContext, /, current_user: main.User
) -> tuple[int, int, int]:
    """Return the counts of new friends, incoming requests, and outgoing requests."""
    new_friend_ids = sqlalchemy.select(main.NewFriends.accepter_id).where(
        main.NewFriends.requester_id == current_user.id
    )
    new_friends = _friend_list_query(current_user, FriendQueryType.FRIEND).where(main.User.id.in_(new_friend_ids))
    incoming = _friend_list_query(current_user, FriendQueryType.APPROVAL_WAIT)
    outgoing = _friend_list_query(current_user, FriendQueryType.PENDING)
    counts = sqlalchemy.select(
        sqlalchemy.select(sqlalchemy.func.count()).select_from(new_friends.subquery()).scalar_subquery(),
        sqlalchemy.select(sqlalchemy.func.count()).select_from(incoming.subquery()).scalar_subquery(),
        sqlalchemy.select(sqlalchemy.func.count()).select_from(outgoing.subquery()).scalar_subquery(),
    )
    new_count, incoming_count, outgoing_count = (await context.db.main.execute(counts)).one()
    return new_count, incoming_count, outgoing_count


async def get_friends(
    context: idol.BasicSchoolIdolContext,
    /,
    current_user: main.User,
    filter_type: FriendQueryType,
    sort_type: FriendSortBy,
    page: int,
    max_pages: int | None = 40,
    prune_new_list: bool = False,
):
    """Return the total and matching users with their new-friend flags before optional pruning.

    Set max_pages to None with page=0 to return all matches.
    """
    if max_pages is None and page != 0:
        raise ValueError("none max pages must set page to 0")

    if page < 0 or (max_pages is not None and max_pages < 1):
        raise ValueError("page must be nonnegative and page size must be positive")

    query = _friend_list_query(current_user, filter_type)
    offset = page * max_pages if max_pages is not None else 0
    descending = sort_type in DESCENDING

    sort_key = None
    attribute = None
    match sort_type:
        case FriendSortBy.PLAYER_LEVEL_ASC | FriendSortBy.PLAYER_LEVEL_DESC:
            sort_key = main.User.level
        case FriendSortBy.LAST_LOGIN_ASC | FriendSortBy.LAST_LOGIN_DESC:
            # TODO: Track user last login time at DB level
            sort_key = main.User.id
        case FriendSortBy.SMILE_ASC | FriendSortBy.SMILE_DESC:
            attribute = "smile"
        case FriendSortBy.COOL_ASC | FriendSortBy.COOL_DESC:
            attribute = "cool"
        case FriendSortBy.PURE_ASC | FriendSortBy.PURE_DESC:
            attribute = "pure"
        case _:
            raise ValueError(f"Unknown friend sort type: {sort_type}")

    if sort_key is None:
        # Center stats depend on level-up patterns in the separate unit master database.
        centers = query.add_columns(main.Unit).outerjoin(
            main.Unit, main.Unit.id == main.User.center_unit_owning_user_id
        )
        ranked: list[tuple[int, main.User]] = []
        for other, center in await context.db.main.execute(centers):
            value = 0
            if center is not None:
                key = unit.UnitStatsCalculationID.from_unit_data(center)
                stats = await unit.get_unit_stats_from_unit_data(context, key)

                match attribute:
                    case "smile":
                        value = stats.smile
                    case "pure":
                        value = stats.pure
                    case "cool":
                        value = stats.cool
                    case _:
                        raise ValueError("Unknown attribute")

            ranked.append((-value if descending else value, other))
        ranked.sort(key=lambda entry: (entry[0], entry[1].id))
        count = len(ranked)
        end = offset + max_pages if max_pages is not None else None
        users = [other for _, other in ranked[offset:end]]
    else:
        count = await context.db.main.scalar(sqlalchemy.select(sqlalchemy.func.count()).select_from(query.subquery()))
        query = query.order_by(sort_key.desc() if descending else sort_key.asc(), main.User.id)
        if max_pages is not None:
            query = query.offset(offset).limit(max_pages)
        users = list(await context.db.main.scalars(query))

    if filter_type == FriendQueryType.FRIEND:
        flags = await is_new_friends(context, current_user, [other.id for other in users])
        if prune_new_list:
            new_ids = {other.id for other, is_new in zip(users, flags, strict=True) if is_new}
            await prune_new_friends_mark(context, current_user, new_ids)
    else:
        flags = [False] * len(users)

    return count or 0, list(zip(users, flags, strict=True))


async def accept(context: idol.BasicSchoolIdolContext, /, current_user: main.User, target_user: main.User) -> None:
    friend = await _get_friend_object(context, current_user.id, target_user.id)
    if friend is None:
        raise ValueError("no pending friend request from target user")
    if friend.accepter_id != current_user.id:
        raise ValueError("cannot accept as requester")

    if friend.accepted:
        raise ValueError("friend request already accepted")

    friend.accepted = True
    context.db.main.add(main.NewFriends(requester_id=target_user.id, accepter_id=current_user.id))
    await context.db.main.flush()

    for player in (current_user, target_user):
        achievements = await achievement.check(context, player)
        rewards = [await achievement.get_achievement_rewards(context, ach) for ach in achievements.accomplished]
        rewards = await advanced.fixup_achievement_reward(context, player, rewards)
        await achievement.process_achievement_reward(context, player, achievements.accomplished, rewards)


async def unfriend(context: idol.BasicSchoolIdolContext, /, current_user: main.User, target_user: main.User) -> None:
    friend = await _get_friend_object(context, current_user.id, target_user.id)
    if friend is None:
        raise ValueError("target user is not a friend")

    await prune_new_friends_mark(context, current_user, {target_user.id})
    await prune_new_friends_mark(context, target_user, {current_user.id})
    await context.db.main.delete(friend)
    await context.db.main.flush()


async def cancel(context: idol.BasicSchoolIdolContext, /, current_user: main.User, target_user: main.User) -> None:
    friend = await _get_friend_object(context, current_user.id, target_user.id)
    if friend is None:
        raise ValueError("no pending friend request to target user")
    if friend.requester_id != current_user.id:
        raise ValueError("cannot cancel as requester")

    await context.db.main.delete(friend)
    await context.db.main.flush()
