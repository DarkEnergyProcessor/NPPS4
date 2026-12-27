import binascii
import collections.abc
import dataclasses
import gzip
import hashlib
import itertools
import json

import sqlalchemy
import pydantic

from . import common
from . import item
from . import live_model
from .. import const
from .. import data
from .. import db
from .. import idol
from .. import util
from ..config import config
from ..data import schema
from ..db import main
from ..db import live

from typing import Any, Literal, cast, overload


@dataclasses.dataclass(kw_only=True)
class LimitedLiveSchedule:
    start_time: int
    end_time: int | None


async def unlock_normal_live(context: idol.BasicSchoolIdolContext, user: main.User, live_track_id: int):
    q = sqlalchemy.select(main.NormalLiveUnlock).where(
        main.NormalLiveUnlock.user_id == user.id, main.NormalLiveUnlock.live_track_id == live_track_id
    )
    result = await context.db.main.execute(q)
    if result.scalar() is None:
        context.db.main.add(main.NormalLiveUnlock(user_id=user.id, live_track_id=live_track_id))
        await context.db.main.flush()
        return True
    return False


async def init(context: idol.BasicSchoolIdolContext, user: main.User):
    await unlock_normal_live(context, user, 1)  # Bokura no LIVE Kimi to no LIFE

    # Unlock the rest of the live shows.
    unlocked: set[int] = set()
    q = sqlalchemy.select(live.NormalLive).where(live.NormalLive.default_unlocked_flag == 1)
    result = await context.db.live.execute(q)

    for normallive in result.scalars():
        setting_data = await context.db.live.get(live.LiveSetting, normallive.live_setting_id)
        assert setting_data is not None
        if setting_data.live_track_id not in unlocked:
            if await unlock_normal_live(context, user, setting_data.live_track_id):
                unlocked.add(setting_data.live_track_id)

    await context.db.main.flush()


@overload
async def get_live_clear_data(
    context: idol.BasicSchoolIdolContext, /, user: main.User, live_difficulty_id: int, ensure: Literal[False] = False
) -> main.LiveClear | None: ...
@overload
async def get_live_clear_data(
    context: idol.BasicSchoolIdolContext, /, user: main.User, live_difficulty_id: int, ensure: Literal[True]
) -> main.LiveClear: ...


async def get_live_clear_data(
    context: idol.BasicSchoolIdolContext, /, user: main.User, live_difficulty_id: int, ensure: bool = False
):
    q = sqlalchemy.select(main.LiveClear).where(
        main.LiveClear.user_id == user.id, main.LiveClear.live_difficulty_id == live_difficulty_id
    )
    result = await context.db.main.execute(q)
    live_clear = result.scalar()

    if ensure and live_clear is None:
        live_setting_info = await get_live_setting_from_difficulty_id(context, live_difficulty_id)
        if live_setting_info is None:
            raise ValueError("invalid live_difficulty_id")

        live_clear = main.LiveClear(
            user_id=user.id, live_difficulty_id=live_difficulty_id, difficulty=live_setting_info.difficulty
        )
        context.db.main.add(live_clear)
        await context.db.main.flush()

    return live_clear


async def get_all_live_clear_data(
    context: idol.BasicSchoolIdolContext, user: main.User, /
) -> collections.abc.Iterable[main.LiveClear]:
    q = sqlalchemy.select(main.LiveClear).where(main.LiveClear.user_id == user.id)
    result = await context.db.main.execute(q)
    return result.scalars()


async def live_status_from_live_clear(
    context: idol.BasicSchoolIdolContext,
    live_difficulty_id: int,
    /,
    live_clear: main.LiveClear | None,
    *,
    missing_status: int = 1,
):
    if live_clear is None:
        return live_model.LiveStatus(
            live_difficulty_id=live_difficulty_id,
            status=missing_status,
            hi_score=0,
            hi_combo_count=0,
            clear_cnt=0,
            achieved_goal_id_list=[],
        )
    else:
        return live_model.LiveStatus(
            live_difficulty_id=live_difficulty_id,
            status=1 + (live_clear.clear_cnt > 0),
            hi_score=live_clear.hi_score,
            hi_combo_count=live_clear.hi_combo_cnt,
            clear_cnt=live_clear.clear_cnt,
            achieved_goal_id_list=await get_achieved_goal_id_list(context, live_clear),
        )


async def _preload_live_info(context: idol.BasicSchoolIdolContext, live_difficulty_ids: collections.abc.Iterable[int]):
    missing_ids = [i for i in live_difficulty_ids if context.get_cache(get_live_info_table.__name__, i) is None]
    live_setting_ids: set[int] = set()

    for batch in itertools.batched(missing_ids, 500):
        # Special live is queried last because get_live_info_table picks it over normal live.
        for live_table in (live.NormalLive, live.SpecialLive):
            q = sqlalchemy.select(live_table).where(live_table.live_difficulty_id.in_(batch))
            for live_info in await context.db.live.scalars(q):
                context.set_cache(get_live_info_table.__name__, live_info.live_difficulty_id, live_info)
                live_setting_ids.add(live_info.live_setting_id)

        goal_lists: dict[int, list[live.LiveGoalReward]] = {live_difficulty_id: [] for live_difficulty_id in batch}
        q = sqlalchemy.select(live.LiveGoalReward).where(live.LiveGoalReward.live_difficulty_id.in_(batch))
        for goal in await context.db.live.scalars(q):
            goal_lists[goal.live_difficulty_id].append(goal)

        for live_difficulty_id, goal_list in goal_lists.items():
            context.set_cache(get_goal_list_by_live_difficulty_id.__name__, live_difficulty_id, goal_list)

    for batch in itertools.batched(live_setting_ids, 500):
        q = sqlalchemy.select(live.LiveSetting).where(live.LiveSetting.live_setting_id.in_(batch))
        for row in list(await context.db.live.scalars(q)):
            # We have to decrypt manually since we're querying the live.LiveSetting table directly.
            live_setting = db.decrypt_row(context.db.live, row)
            if live_setting is not None:
                context.set_cache(get_live_setting.__name__, live_setting.live_setting_id, live_setting)


async def _get_live_status_list(
    context: idol.BasicSchoolIdolContext, user: main.User, live_difficulty_ids: collections.abc.Collection[int]
) -> list[live_model.LiveStatus]:
    if not live_difficulty_ids:
        return []

    clears = {clear.live_difficulty_id: clear for clear in await get_all_live_clear_data(context, user)}
    await _preload_live_info(context, clears.keys() & set(live_difficulty_ids))
    return [
        await live_status_from_live_clear(context, live_difficulty_id, clears.get(live_difficulty_id))
        for live_difficulty_id in live_difficulty_ids
    ]


async def _get_normal_live_difficulty_ids(
    context: idol.BasicSchoolIdolContext, live_track_ids: collections.abc.Collection[int]
):
    result: dict[int, list[int]] = {live_track_id: [] for live_track_id in live_track_ids}

    for batch in itertools.batched(result, 500):
        q = (
            sqlalchemy.select(live.LiveSetting.live_track_id, live.NormalLive.live_difficulty_id)
            .join(live.NormalLive, live.NormalLive.live_setting_id == live.LiveSetting.live_setting_id)
            .where(live.LiveSetting.live_track_id.in_(batch))
            .order_by(live.NormalLive.live_difficulty_id)
        )
        for live_track_id, live_difficulty_id in await context.db.live.execute(q):
            result[live_track_id].append(live_difficulty_id)

    return result


async def get_normal_live_clear_status(context: idol.BasicSchoolIdolContext, user: main.User):
    q = sqlalchemy.select(main.NormalLiveUnlock.live_track_id).where(main.NormalLiveUnlock.user_id == user.id)
    unlocked_tracks = list(await context.db.main.scalars(q))
    live_difficulty_ids = await _get_normal_live_difficulty_ids(context, unlocked_tracks)
    return await _get_live_status_list(
        context, user, [i for live_track_id in unlocked_tracks for i in live_difficulty_ids[live_track_id]]
    )


async def get_normal_live_clear_status_of_track(
    context: idol.BasicSchoolIdolContext, user: main.User, live_track_id: int
):
    live_status_result: list[live_model.LiveStatus] = []
    live_setting_ids = await get_live_setting_ids_from_track_id(context, live_track_id)

    q = sqlalchemy.select(live.NormalLive.live_difficulty_id).where(
        live.NormalLive.live_setting_id.in_(live_setting_ids)
    )
    result = await context.db.live.execute(q)
    live_difficulty_ids = list(result.scalars())

    for live_difficulty_id in live_difficulty_ids:
        live_clear = await get_live_clear_data(context, user, live_difficulty_id)
        live_status_result.append(await live_status_from_live_clear(context, live_difficulty_id, live_clear))

    return live_status_result


@common.context_cacheable()
async def get_live_info_table(context: idol.BasicSchoolIdolContext, live_difficulty_id: int, /):
    live_info = await context.db.live.get(live.SpecialLive, live_difficulty_id)
    if live_info is None:
        live_info = await context.db.live.get(live.NormalLive, live_difficulty_id)
    return live_info


@common.context_cacheable()
async def get_live_setting(context: idol.BasicSchoolIdolContext, live_setting_id: int, /):
    return await db.get_decrypted_row(context.db.live, live.LiveSetting, live_setting_id)


@common.context_cacheable("live_capital_value")
async def get_live_lp(context: idol.BasicSchoolIdolContext, live_difficulty_id: int, /):
    live_info = await get_live_info_table(context, live_difficulty_id)
    if live_info is None:
        return None

    return live_info.capital_value


@common.context_cacheable("live_setting_from_difficulty")
async def get_live_setting_from_difficulty_id(context: idol.BasicSchoolIdolContext, live_difficulty_id: int, /):
    live_info = await get_live_info_table(context, live_difficulty_id)
    if live_info is None:
        return None

    return await get_live_setting(context, live_info.live_setting_id)


async def get_live_info(context: idol.BasicSchoolIdolContext, live_difficulty_id: int, live_setting: live.LiveSetting):
    beatmap_protocol = config.get_beatmap_provider_protocol()
    beatmap_data = await beatmap_protocol.get_beatmap_data(live_setting.notes_setting_asset, context)
    if beatmap_data is None:
        return None

    # TODO: Randomize
    return live_model.LiveInfoWithNotes(
        live_difficulty_id=live_difficulty_id,
        ac_flag=live_setting.ac_flag,
        swing_flag=live_setting.swing_flag,
        notes_list=[
            live_model.LiveNote(
                timing_sec=l.timing_sec,
                notes_attribute=l.notes_attribute,
                notes_level=l.notes_level,
                effect=l.effect,
                effect_value=l.effect_value,
                position=l.position,
                speed=l.speed,
                vanish=l.vanish,
            )
            for l in beatmap_data
        ],
    )


async def get_live_info_without_notes(
    context: idol.BasicSchoolIdolContext, live_difficulty_id: int, live_setting: live.LiveSetting
):
    return live_model.LiveInfo(
        live_difficulty_id=live_difficulty_id,
        ac_flag=live_setting.ac_flag,
        swing_flag=live_setting.swing_flag,
    )


@common.context_cacheable()
async def get_goal_list_by_live_difficulty_id(context: idol.BasicSchoolIdolContext, live_difficulty_id: int, /):
    q = sqlalchemy.select(live.LiveGoalReward).where(live.LiveGoalReward.live_difficulty_id == live_difficulty_id)
    result = await context.db.live.execute(q)
    return list(result.scalars())


@common.context_cacheable("live_goal_reward_common")
async def get_common_goal_list(context: idol.BasicSchoolIdolContext, criterion: tuple[const.LIVE_TYPE, int], /):
    q = sqlalchemy.select(live.LiveGoalRewardCommon).where(
        live.LiveGoalRewardCommon.live_type == criterion[0],
        live.LiveGoalRewardCommon.difficulty == criterion[1],
    )
    result_by_goal_type: dict[const.LIVE_GOAL_TYPE, list[live.LiveGoalRewardCommon]] = {}

    for common_goal in await context.db.live.scalars(q):
        if common_goal.live_goal_type not in result_by_goal_type:
            result_by_goal_type[common_goal.live_goal_type] = []
        result_by_goal_type[common_goal.live_goal_type].append(common_goal)

    def sorter(k: live.LiveGoalRewardCommon):
        return k.rank

    for v in result_by_goal_type.values():
        v.sort(key=sorter)

    return result_by_goal_type


MAX_INT = 2147483647


def make_rank_range(live_info: live.CommonLive, live_setting: live.LiveSetting):
    return {
        # Note: The ranges are in reverse order
        const.LIVE_GOAL_TYPE.SCORE: [
            range(live_setting.s_rank_score, MAX_INT),
            range(live_setting.a_rank_score, live_setting.s_rank_score),
            range(live_setting.b_rank_score, live_setting.a_rank_score),
            range(live_setting.c_rank_score, live_setting.b_rank_score),
        ],
        const.LIVE_GOAL_TYPE.COMBO: [
            range(live_setting.s_rank_combo, MAX_INT),
            range(live_setting.a_rank_combo, live_setting.s_rank_combo),
            range(live_setting.b_rank_combo, live_setting.a_rank_combo),
            range(live_setting.c_rank_combo, live_setting.b_rank_combo),
        ],
        const.LIVE_GOAL_TYPE.CLEAR: [
            range(live_info.s_rank_complete, MAX_INT),
            range(live_info.a_rank_complete, live_info.s_rank_complete),
            range(live_info.b_rank_complete, live_info.a_rank_complete),
            range(live_info.c_rank_complete, live_info.b_rank_complete),
        ],
    }


def get_index_of_range(
    value: int, seq: collections.abc.Iterable[collections.abc.Sequence[int]], start: int = 0, default: int = -1
):
    for i, r in enumerate(seq, start):
        if value in r:
            return i

    return default


LIVE_GOAL_TYPES = (const.LIVE_GOAL_TYPE.SCORE, const.LIVE_GOAL_TYPE.COMBO, const.LIVE_GOAL_TYPE.CLEAR)


def get_live_ranks(live_info: live.CommonLive, live_setting: live.LiveSetting, score: int, combo: int, clears: int):
    rank_ranges = make_rank_range(live_info, live_setting)
    score_rank = get_index_of_range(score, rank_ranges[const.LIVE_GOAL_TYPE.SCORE], 1, 5)
    combo_rank = get_index_of_range(combo, rank_ranges[const.LIVE_GOAL_TYPE.COMBO], 1, 5)
    clear_rank = get_index_of_range(clears, rank_ranges[const.LIVE_GOAL_TYPE.CLEAR], 1, 5)
    return score_rank, combo_rank, clear_rank


def compute_common_goal_id(live_difficulty_id: int, live_goal_type: const.LIVE_GOAL_TYPE, rank: int):
    return live_difficulty_id * 10000 + int(live_goal_type) * 10 + rank


def extract_common_goal_id(common_goal_id: int):
    live_difficulty_id = common_goal_id // 10000
    live_goal_type = const.LIVE_GOAL_TYPE((common_goal_id // 10) % 10)
    rank = common_goal_id % 10
    return live_difficulty_id, live_goal_type, rank


async def get_common_goal_live_type(
    context: idol.BasicSchoolIdolContext, live_difficulty_id: int, live_setting: live.LiveSetting, /
) -> const.LIVE_TYPE:
    # These values are specific to live_goal_reward_common_m.
    if live_setting.ac_flag == 1:
        return const.LIVE_TYPE.MARATHON

    rotating_ids = await get_rotating_special_live_difficulty_ids(context)
    return const.LIVE_TYPE.SPECIAL if live_difficulty_id in rotating_ids else const.LIVE_TYPE.NORMAL


async def get_achieved_goal_id_list(context: idol.BasicSchoolIdolContext, clear_info: main.LiveClear):
    live_info = await get_live_info_table(context, clear_info.live_difficulty_id)
    result: list[int] = []
    if live_info is not None:
        live_setting = await get_live_setting(context, live_info.live_setting_id)
        if live_setting is not None:
            # Sort out the goal rewards
            goal_list = await get_goal_list_by_live_difficulty_id(context, clear_info.live_difficulty_id)

            if len(goal_list) == 0:
                live_type = await get_common_goal_live_type(context, clear_info.live_difficulty_id, live_setting)
                common_goal_list = await get_common_goal_list(context, (live_type, live_setting.difficulty))
                score_rank, combo_rank, clear_rank = get_live_ranks(
                    live_info, live_setting, clear_info.hi_score, clear_info.hi_combo_cnt, clear_info.clear_cnt
                )
                result.extend(
                    compute_common_goal_id(clear_info.live_difficulty_id, const.LIVE_GOAL_TYPE.SCORE, g.rank)
                    for g in common_goal_list.get(const.LIVE_GOAL_TYPE.SCORE, ())
                    if score_rank <= g.rank
                )
                result.extend(
                    compute_common_goal_id(clear_info.live_difficulty_id, const.LIVE_GOAL_TYPE.COMBO, g.rank)
                    for g in common_goal_list.get(const.LIVE_GOAL_TYPE.COMBO, ())
                    if combo_rank <= g.rank
                )
                result.extend(
                    compute_common_goal_id(clear_info.live_difficulty_id, const.LIVE_GOAL_TYPE.CLEAR, g.rank)
                    for g in common_goal_list.get(const.LIVE_GOAL_TYPE.CLEAR, ())
                    if clear_rank <= g.rank
                )
            else:
                goal_list_by_type = dict(
                    (
                        i,
                        sorted(
                            filter(lambda g: g.live_goal_type == i, goal_list),
                            key=lambda g: g.rank,
                        ),
                    )
                    for i in const.LIVE_GOAL_TYPE
                )
                score_rank, combo_rank, clear_rank = get_live_ranks(
                    live_info, live_setting, clear_info.hi_score, clear_info.hi_combo_cnt, clear_info.clear_cnt
                )
                result.extend(
                    g.live_goal_reward_id for g in goal_list_by_type[const.LIVE_GOAL_TYPE.SCORE] if score_rank <= g.rank
                )
                result.extend(
                    g.live_goal_reward_id for g in goal_list_by_type[const.LIVE_GOAL_TYPE.COMBO] if combo_rank <= g.rank
                )
                result.extend(
                    g.live_goal_reward_id for g in goal_list_by_type[const.LIVE_GOAL_TYPE.CLEAR] if clear_rank <= g.rank
                )

    return result


async def get_goal_rewards(context: idol.BasicSchoolIdolContext, goal_ids: list[int]) -> list[item.item_model.Item]:
    if not goal_ids:
        # fast path
        return []

    goal_list_set = set(goal_ids)

    q = sqlalchemy.select(live.LiveGoalReward).where(live.LiveGoalReward.live_goal_reward_id.in_(goal_ids))
    live_goal_rewards = list(await context.db.live.scalars(q))
    live_goal_id_set = set(lg.live_goal_reward_id for lg in live_goal_rewards)
    live_common_goal_id_set = goal_list_set - live_goal_id_set

    rewards: list[live.LiveGoalReward | live.LiveGoalRewardCommon] = list(live_goal_rewards)

    common_goal_by_live_difficulty_id: dict[int, list[tuple[const.LIVE_GOAL_TYPE, int]]] = {}
    for common_goal_id in live_common_goal_id_set:
        try:
            live_difficulty_id, live_goal_type, rank = extract_common_goal_id(common_goal_id)
        except ValueError:
            continue

        if live_difficulty_id not in common_goal_by_live_difficulty_id:
            common_goal_by_live_difficulty_id[live_difficulty_id] = []

        common_goal_by_live_difficulty_id[live_difficulty_id].append((live_goal_type, rank))

    for live_difficulty_id, common_goal_list in common_goal_by_live_difficulty_id.items():
        live_info = await get_live_info_table(context, live_difficulty_id)
        if live_info is None:
            continue

        live_setting = await get_live_setting(context, live_info.live_setting_id)
        if live_setting is None:
            continue

        live_type = await get_common_goal_live_type(context, live_difficulty_id, live_setting)
        common_goals = await get_common_goal_list(context, (live_type, live_setting.difficulty))
        for goal_type, rank in common_goal_list:
            rewards.extend(goal for goal in common_goals.get(goal_type, ()) if goal.rank == rank)

    return [
        item.item_model.Item(
            add_type=reward.add_type,
            item_id=reward.item_id,
            amount=reward.amount,
            item_category_id=reward.item_category_id or 0,
            reward_box_flag=False,
        )
        for reward in rewards
    ]


@common.context_cacheable("live_setting_ids_from_track")
async def get_live_setting_ids_from_track_id(context: idol.BasicSchoolIdolContext, live_track_id: int, /):
    q = sqlalchemy.select(live.LiveSetting.live_setting_id).where(live.LiveSetting.live_track_id == live_track_id)
    result = await context.db.live.execute(q)
    return list(result.scalars())


async def has_normal_live_unlock(context: idol.BasicSchoolIdolContext, user: main.User, live_track_id: int):
    q = sqlalchemy.select(main.NormalLiveUnlock).where(
        main.NormalLiveUnlock.user_id == user.id, main.NormalLiveUnlock.live_track_id == live_track_id
    )
    result = await context.db.main.execute(q)
    return result.scalar() is not None


async def get_all_normal_live_unlock(
    context: idol.BasicSchoolIdolContext, user: main.User, /
) -> collections.abc.Iterable[int]:
    q = sqlalchemy.select(main.NormalLiveUnlock.live_track_id).where(main.NormalLiveUnlock.user_id == user.id)
    result = await context.db.main.execute(q)
    return result.scalars()


async def get_live_in_progress(context: idol.BasicSchoolIdolContext, user: main.User):
    q = sqlalchemy.select(main.LiveInProgress).where(main.LiveInProgress.user_id == user.id)
    result = await context.db.main.execute(q)
    return result.scalar()


async def clean_live_in_progress(context: idol.BasicSchoolIdolContext, user: main.User):
    q = sqlalchemy.delete(main.LiveInProgress).where(main.LiveInProgress.user_id == user.id)
    result = cast(sqlalchemy.CursorResult, await context.db.main.execute(q))
    return result.rowcount > 0


async def register_live_in_progress(
    context: idol.BasicSchoolIdolContext,
    user: main.User,
    party_user: main.User,
    lp_factor: int,
    unit_deck_id: int,
    deck_data_bytes: bytes,
):
    live_in_progress = await get_live_in_progress(context, user)
    if live_in_progress is None:
        wip = main.LiveInProgress(
            user_id=user.id,
            party_user_id=party_user.id,
            lp_factor=lp_factor,
            unit_deck_id=unit_deck_id,
            deck_data=deck_data_bytes,
        )
        context.db.main.add(wip)
    else:
        live_in_progress.party_user_id = party_user.id
        live_in_progress.lp_factor = lp_factor
        live_in_progress.unit_deck_id = unit_deck_id
        live_in_progress.deck_data = deck_data_bytes
    await context.db.main.flush()


async def get_live_track_info(context: idol.BasicSchoolIdolContext, live_track_id: int, /):
    live_track = await db.get_decrypted_row(context.db.live, live.LiveTrack, live_track_id)
    if live_track is None:
        raise ValueError(f"track info of live_track_id {live_track_id} not found")

    return live_track


async def get_special_live_rotation_time_modulo(context: idol.BasicSchoolIdolContext, /):
    q = sqlalchemy.select(live.SpecialLiveRotation)
    result = await context.db.live.execute(q)
    rotation_group_time: dict[int, list[tuple[int, int]]] = {}

    for row in result.scalars():
        group = rotation_group_time.setdefault(row.rotation_group_id, [])
        unix_timestamp = util.datetime_to_timestamp(row.base_date)
        group.append((row.live_difficulty_id, unix_timestamp // 86400))

    return rotation_group_time


async def get_rotating_special_live_difficulty_ids(context: idol.BasicSchoolIdolContext, /):
    cached: set[int] | None = context.get_cache("get_rotating_special_live_difficulty_ids", 1)
    if cached is None:
        q = sqlalchemy.select(live.SpecialLiveRotation.live_difficulty_id)
        cached = set(await context.db.live.scalars(q))
        context.set_cache("get_rotating_special_live_difficulty_ids", 1, cached)

    return cached


async def get_special_live_rotation_difficulty_id(
    context: idol.BasicSchoolIdolContext, /, timestamp: int | None = None
):
    rotation_group_time = await get_special_live_rotation_time_modulo(context)
    result: dict[int, int] = {}
    current_day = util.get_days_since_unix(timestamp)

    for group_id, live_list in rotation_group_time.items():
        cycle_length = len(live_list)
        slots: dict[int, int] = {}
        displaced: list[int] = []

        for live_difficulty_id, day_time in sorted(live_list, key=lambda entry: entry[1]):
            slot = day_time % cycle_length
            if slot in slots:
                displaced.append(live_difficulty_id)
            else:
                slots[slot] = live_difficulty_id

        empty_slots = (slot for slot in range(cycle_length) if slot not in slots)
        slots.update(zip(empty_slots, displaced, strict=True))
        result[group_id] = slots[current_day % cycle_length]

    return result


async def get_limited_live_schedules(
    context: idol.BasicSchoolIdolContext, /, timestamp: int | None = None
) -> dict[int, LimitedLiveSchedule]:
    if timestamp is None:
        timestamp = util.time()

    current_day = util.get_days_since_unix(timestamp)
    daily_window = LimitedLiveSchedule(
        start_time=util.get_next_day_timestamp(timestamp, ndays=0),
        end_time=util.get_next_day_timestamp(timestamp),
    )
    rotation = await get_special_live_rotation_difficulty_id(context, timestamp)
    schedules = dict.fromkeys(rotation.values(), daily_window)

    for group in data.get().live_rotation:
        schedule = group.schedule
        if isinstance(schedule, schema.LiveRotationSchedulePeriodic):
            days_since_start = current_day - schedule.start_day
            windows = [daily_window] if days_since_start >= 0 and days_since_start % schedule.period == 0 else []
        else:
            windows = schedule

        for window in windows:
            if timestamp < window.start_time or (window.end_time is not None and timestamp >= window.end_time):
                continue

            for difficulty_id in group.live_difficulty_ids:
                existing = schedules.get(difficulty_id)
                if existing is None:
                    schedules[difficulty_id] = LimitedLiveSchedule(
                        start_time=window.start_time, end_time=window.end_time
                    )
                    continue

                # Both windows are active, so their union is a single window.
                schedules[difficulty_id] = LimitedLiveSchedule(
                    start_time=min(existing.start_time, window.start_time),
                    end_time=(
                        max(existing.end_time, window.end_time)
                        if existing.end_time is not None and window.end_time is not None
                        else None
                    ),
                )

    return schedules


async def get_special_live_status(context: idol.BasicSchoolIdolContext, /, user: main.User):
    schedules = await get_limited_live_schedules(context)
    return await _get_live_status_list(context, user, schedules.keys())


async def _get_training_live_difficulty_ids(
    context: idol.BasicSchoolIdolContext, live_track_ids: collections.abc.Collection[int]
):
    result: dict[int, list[int]] = {live_track_id: [] for live_track_id in live_track_ids}
    rotating_ids = await get_rotating_special_live_difficulty_ids(context)

    for batch in itertools.batched(result, 500):
        q = (
            sqlalchemy.select(live.LiveSetting.live_track_id, live.SpecialLive.live_difficulty_id)
            .join(live.SpecialLive, live.SpecialLive.live_setting_id == live.LiveSetting.live_setting_id)
            .where(
                live.LiveSetting.live_track_id.in_(batch),
                live.LiveSetting.difficulty > 5,
                live.LiveSetting.ac_flag == 0,
                live.SpecialLive.exclude_clear_count_flag == 0,
            )
            .order_by(live.SpecialLive.live_difficulty_id)
        )
        for live_track_id, live_difficulty_id in await context.db.live.execute(q):
            # Make sure it's not in special_live_rotation_m
            if live_difficulty_id not in rotating_ids:
                result[live_track_id].append(live_difficulty_id)

    return result


@common.context_cacheable("live_training_from_track_id")
async def get_training_live_difficulty_id_from_live_track_id(
    context: idol.BasicSchoolIdolContext, live_track_id: int, /
):
    return (await _get_training_live_difficulty_ids(context, [live_track_id]))[live_track_id]


async def get_training_live_clear_status_of_track(
    context: idol.BasicSchoolIdolContext, user: main.User, live_track_id: int
):
    live_difficulty_ids = await get_training_live_difficulty_id_from_live_track_id(context, live_track_id)
    live_status_result: list[live_model.LiveStatus] = []

    for live_difficulty_id in live_difficulty_ids:
        live_clear = await get_live_clear_data(context, user, live_difficulty_id)
        live_status_result.append(await live_status_from_live_clear(context, live_difficulty_id, live_clear))

    return live_status_result


async def get_training_live_status(context: idol.BasicSchoolIdolContext, /, user: main.User):
    # Get normal live unlock
    q = sqlalchemy.select(main.NormalLiveUnlock.live_track_id).where(main.NormalLiveUnlock.user_id == user.id)
    unlocked_tracks = list(await context.db.main.scalars(q))
    live_difficulty_ids = await _get_training_live_difficulty_ids(context, unlocked_tracks)
    return await _get_live_status_list(
        context, user, [i for live_track_id in unlocked_tracks for i in live_difficulty_ids[live_track_id]]
    )


class NotesListRoot(pydantic.RootModel):
    root: list[live_model.LiveNote]


async def record_notes_list(context: idol.BasicSchoolIdolContext, notes_list: list[live_model.LiveNote], /):
    notes_list_json = NotesListRoot(notes_list).model_dump_json().encode("utf-8")
    sha256 = hashlib.sha256(notes_list_json, usedforsecurity=False).digest()
    crc32 = binascii.crc32(notes_list_json)

    if config.store_backup_of_notes_list():
        q = sqlalchemy.select(main.NotesListBackup).where(
            main.NotesListBackup.crc32 == crc32, main.NotesListBackup.sha256 == sha256
        )
        result = await context.db.main.execute(q)
        backup_notes = result.scalar()

        if backup_notes is None:
            backup_notes = main.NotesListBackup(crc32=crc32, sha256=sha256, notes_list=gzip.compress(notes_list_json))
            context.db.main.add(backup_notes)
            await context.db.main.flush()

    return crc32, sha256


async def record_precise_score(
    context: idol.BasicSchoolIdolContext,
    /,
    user: main.User,
    live_difficulty_id: int,
    use_skill: bool,
    notes_list: list[live_model.LiveNote],
    precise_log_data: dict[str, Any],
):
    # use_skill = bool(precise_log_data.get("is_skill_on", True))
    q = sqlalchemy.select(main.LiveReplay).where(
        main.LiveReplay.user_id == user.id,
        main.LiveReplay.live_difficulty_id == live_difficulty_id,
        main.LiveReplay.use_skill == use_skill,
    )
    result = await context.db.main.execute(q)
    replay = result.scalar()

    if replay is None:
        replay = main.LiveReplay(
            user_id=user.id,
            live_difficulty_id=live_difficulty_id,
            use_skill=use_skill,
            timestamp=0,
            notes_crc32=0,
            notes_sha256=b"",
            precise_log=b"",
        )
        context.db.main.add(replay)

    replay.timestamp = util.time()
    replay.notes_crc32, replay.notes_sha256 = await record_notes_list(context, notes_list)
    replay.precise_log = gzip.compress(json.dumps(precise_log_data).encode("utf-8"))
    await context.db.main.flush()


async def pull_precise_score_with_beatmap(
    context: idol.BasicSchoolIdolContext, /, user: main.User, live_difficulty_id: int, use_skill: bool
):
    q = sqlalchemy.select(main.LiveReplay).where(
        main.LiveReplay.user_id == user.id,
        main.LiveReplay.live_difficulty_id == live_difficulty_id,
        main.LiveReplay.use_skill == use_skill,
    )
    result = await context.db.main.execute(q)
    replay = result.scalar()
    if replay is None:
        return None

    # Get notes cache
    q = sqlalchemy.select(main.NotesListBackup.notes_list).where(
        main.NotesListBackup.crc32 == replay.notes_crc32, main.NotesListBackup.sha256 == replay.notes_sha256
    )
    result = await context.db.main.execute(q)
    notes_list_bytes = result.scalar()
    notes_list = None
    if notes_list_bytes is not None:
        notes_list = NotesListRoot.model_validate_json(gzip.decompress(notes_list_bytes)).root

    if notes_list is None:
        # Try look at current beatmap
        live_setting = await get_live_setting_from_difficulty_id(context, live_difficulty_id)
        if live_setting is None:
            return None

        beatmap_protocol = config.get_beatmap_provider_protocol()
        beatmap_data = await beatmap_protocol.get_beatmap_data(live_setting.notes_setting_asset, context)
        if beatmap_data is None:
            return None

        notes_list_unprocessed = [
            live_model.LiveNote(
                timing_sec=l.timing_sec,
                notes_attribute=l.notes_attribute,
                notes_level=l.notes_level,
                effect=l.effect,
                effect_value=l.effect_value,
                position=l.position,
                speed=l.speed,
                vanish=l.vanish,
            )
            for l in beatmap_data
        ]
        notes_list_bytes = NotesListRoot(notes_list_unprocessed).model_dump_json().encode("utf-8")
        sha256_of_notes = hashlib.sha256(notes_list_bytes, usedforsecurity=False).digest()

        if replay.notes_sha256 == sha256_of_notes:
            notes_list = notes_list_unprocessed

    if notes_list is None:
        return None

    return json.loads(gzip.decompress(replay.precise_log)), notes_list, replay.timestamp


async def get_cleared_live_count(context: idol.BasicSchoolIdolContext, /, user: main.User) -> dict[int, int]:
    q = (
        sqlalchemy.select(main.LiveClear.difficulty, sqlalchemy.func.count(main.LiveClear.live_difficulty_id))
        .where(main.LiveClear.user_id == user.id)
        .group_by(main.LiveClear.difficulty)
    )
    result = await context.db.main.execute(q)
    return {r[0]: r[1] for r in result}


@common.context_cacheable("adjacent_live_difficulty_id")
async def get_enh_live_difficulty_ids(context: idol.BasicSchoolIdolContext, /, live_difficulty_id: int):
    output: dict[int, int] = {}

    live_info_base = await get_live_info_table(context, live_difficulty_id)
    if live_info_base is None:
        raise ValueError(f"invalid live_difficulty_id {live_difficulty_id}")

    live_setting = await get_live_setting(context, live_info_base.live_setting_id)
    if live_setting is None:
        raise ValueError(f"invalid live_setting_id {live_info_base.live_setting_id}")

    q = sqlalchemy.select(live.LiveSetting).where(
        live.LiveSetting.live_track_id == live_setting.live_track_id, live.LiveSetting.difficulty <= 3
    )
    live_settings = (await context.db.live.execute(q)).scalars().all()
    live_setting_map = {l.live_setting_id: l for l in live_settings}

    live_info_type = type(live_info_base)
    q = sqlalchemy.select(live_info_type).where(
        live_info_type.live_setting_id.in_([l.live_setting_id for l in live_settings])
    )
    live_infos = (await context.db.live.execute(q)).scalars().all()

    for live_info in live_infos:
        output[live_setting_map[live_info.live_setting_id].difficulty] = live_info.live_difficulty_id
        # Also set cache for the retrieved live difficulty ids
        context.set_cache("adjacent_live_difficulty_id", live_info.live_difficulty_id, output)

    return output


async def has_been_used_as_guest(
    context: idol.BasicSchoolIdolContext, /, user: main.User, guest: main.User, day: int | None = None
):
    if user.id == guest.id:
        # Don't consider ourself as being used
        return False

    day = day if day is not None else util.get_days_since_unix()
    q = (
        sqlalchemy.select(main.UsedGuest)
        .where(main.UsedGuest.user_id == user.id, main.UsedGuest.day == day, main.UsedGuest.guest_id == guest.id)
        .limit(1)
    )
    used_guest = await context.db.main.scalar(q)
    return used_guest is not None


async def get_used_guest_ids(context: idol.BasicSchoolIdolContext, /, user: main.User, day: int | None = None):
    day = day if day is not None else util.get_days_since_unix()
    q = sqlalchemy.select(main.UsedGuest.guest_id).where(main.UsedGuest.user_id == user.id, main.UsedGuest.day == day)
    return set(await context.db.main.scalars(q))


async def mark_has_been_used_as_guest(
    context: idol.BasicSchoolIdolContext, /, user: main.User, guest: main.User, day: int | None = None
):
    if user.id == guest.id:
        # Don't consider ourself as being used
        return

    day = day if day is not None else util.get_days_since_unix()
    used_guest = main.UsedGuest(user_id=user.id, day=day, guest_id=guest.id)
    context.db.main.add(used_guest)
    await context.db.main.flush()
