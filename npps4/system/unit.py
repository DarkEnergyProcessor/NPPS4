import collections.abc
import dataclasses
import itertools
import math

import pydantic
import sqlalchemy

from . import album
from . import common
from . import costume
from . import exchange
from . import item
from . import item_model
from . import reward
from . import unit_model
from .. import const
from .. import db
from .. import idol
from .. import strings
from .. import util
from ..db import game_mater
from ..db import item as item_db
from ..db import main
from ..db import unit

from typing import Literal, cast, overload


@dataclasses.dataclass
class UnitStatsResult:
    level: int
    smile: int
    pure: int
    cool: int
    hp: int
    next_exp: int
    merge_exp: int
    merge_cost: int
    sale_price: int


@dataclasses.dataclass(eq=True, frozen=True, kw_only=True)
class UnitStatsCalculationID:
    unit_id: int
    exp: int
    max_level: int
    level_limit_id: int

    @staticmethod
    def from_unit_data(unit_data: main.Unit, /):
        return UnitStatsCalculationID(
            unit_id=unit_data.unit_id,
            exp=unit_data.exp,
            max_level=unit_data.max_level,
            level_limit_id=unit_data.level_limit_id,
        )


async def count_units(context: idol.BasicSchoolIdolContext, user: main.User, active: bool):
    q = (
        sqlalchemy.select(sqlalchemy.func.count())
        .select_from(main.Unit)
        .where(main.Unit.user_id == user.id, main.Unit.active == active)
    )
    result = await context.db.main.execute(q)
    return result.scalar() or 0


async def get_all_units(
    context: idol.BasicSchoolIdolContext, user: main.User, active: bool | None = None
) -> collections.abc.Iterable[main.Unit]:
    q = sqlalchemy.select(main.Unit).where(main.Unit.user_id == user.id)
    if active is not None:
        q = q.where(main.Unit.active == active)

    result = await context.db.main.execute(q)
    return result.scalars()


async def create_unit(
    context: idol.BasicSchoolIdolContext,
    user: main.User | None,
    unit_id: int,
    active: bool,
    *,
    level: int = 1,
    is_signed: bool = False,
):
    unit_info = await get_unit_info(context, unit_id)
    if unit_info is None:
        raise ValueError("invalid unit_id")
    if unit_info.disable_rank_up > 0:
        return None

    rarity = await context.db.unit.get(unit.Rarity, unit_info.rarity)
    if rarity is None:
        raise ValueError("cannot get rarity (is db corrupt?)")

    max_level = rarity.after_level_max if unit_info.rank_min == unit_info.rank_max else rarity.before_level_max

    unit_data = main.Unit(
        user_id=user.id if user is not None else 0,
        unit_id=unit_id,
        active=active,
        favorite_flag=False,
        is_signed=is_signed,
        insert_date=util.time(),
        exp=0,
        skill_exp=0,
        max_level=max_level,
        love=0,
        rank=unit_info.rank_min,
        display_rank=unit_info.rank_min,
        level_limit_id=0,
        unit_removable_skill_capacity=unit_info.default_removable_skill_capacity,
    )

    unit_level_up_pattern = await get_unit_level_up_pattern(context, unit_info.unit_level_up_pattern_id)
    unit_data.exp = get_exp_for_target_level(unit_info, unit_level_up_pattern, level)

    if unit_info.rarity == 4:
        # FIXME: Determine if it's promo card and set to 2 in that case
        unit_data.level_limit_id = 1

    return unit_data


async def add_unit_by_object(context: idol.BasicSchoolIdolContext, user: main.User, unit_data: main.Unit):
    unit_info = await get_unit_info(context, unit_data.unit_id)
    if unit_info is None:
        raise ValueError("unit info not found")

    rarity = await get_unit_rarity(context, unit_info.rarity)
    if rarity is None:
        raise ValueError("unit rarity not found")

    stats = await get_unit_stats_from_unit_data(context, UnitStatsCalculationID.from_unit_data(unit_data))
    context.db.main.add(unit_data)
    await album.update(
        context,
        user,
        unit_data.unit_id,
        rank_max=unit_data.rank >= unit_info.rank_max,
        love_max=unit_data.love >= rarity.after_love_max,
        rank_level_max=stats.level >= rarity.after_level_max,
    )
    await context.db.main.flush()


async def add_unit_simple(
    context: idol.BasicSchoolIdolContext,
    user: main.User,
    unit_id: int,
    /,
    active: bool,
    extra_data: unit_model.UnitExtraData = unit_model.UnitExtraData.EMPTY,
):
    unit_item = await create_unit_item(context, unit_id, 1, extra_data)
    if isinstance(unit_item, unit_model.UnitItem):
        unit_data = await create_unit_data(context, user, unit_item, active)
        await add_unit_by_object(context, user, unit_data)
        return unit_data
    else:
        await add_supporter_unit(context, user, unit_id)
        return None


async def get_unit(context: idol.BasicSchoolIdolContext, unit_owning_user_id: int):
    result = await context.db.main.get(main.Unit, unit_owning_user_id)
    if result is None:
        raise idol.error.by_code(idol.error.ERROR_CODE_UNIT_NOT_EXIST)
    return result


async def get_units_by_ids(context: idol.BasicSchoolIdolContext, unit_owning_user_ids: collections.abc.Iterable[int]):
    unique_ids = set(unit_owning_user_ids)
    result: dict[int, main.Unit] = {}
    for batch in itertools.batched(unique_ids, 500):
        q = sqlalchemy.select(main.Unit).where(main.Unit.id.in_(batch))
        result.update((unit_data.id, unit_data) for unit_data in await context.db.main.scalars(q))

    if len(result) != len(unique_ids):
        raise idol.error.by_code(idol.error.ERROR_CODE_UNIT_NOT_EXIST)

    return result


def validate_unit(user: main.User, unit_data: main.Unit | None):
    if unit_data is None or unit_data.user_id != user.id:
        raise idol.error.by_code(idol.error.ERROR_CODE_UNIT_NOT_EXIST)


async def get_partners_and_skills(
    context: idol.BasicSchoolIdolContext, players: collections.abc.Iterable[main.User]
) -> tuple[dict[int, main.Unit], dict[int, list[int]]]:
    partner_ids = {player.center_unit_owning_user_id for player in players}
    if not partner_ids:
        return {}, {}

    query = sqlalchemy.select(main.Unit).where(main.Unit.id.in_(partner_ids))
    partners = {card.id: card for card in await context.db.main.scalars(query)}
    if not partners:
        return partners, {}

    skill_query = sqlalchemy.select(main.UnitRemovableSkill).where(
        main.UnitRemovableSkill.unit_owning_user_id.in_(partners)
    )
    skills: dict[int, list[int]] = {}
    for skill in await context.db.main.scalars(skill_query):
        skills.setdefault(skill.unit_owning_user_id, []).append(skill.unit_removable_skill_id)

    return partners, skills


async def get_supporter_unit(context: idol.BasicSchoolIdolContext, user: main.User, unit_id: int, ensure: bool = False):
    unit_info = await get_unit_info(context, unit_id)
    if unit_info is None or unit_info.disable_rank_up == 0:
        return None

    q = (
        sqlalchemy.select(main.UnitSupporter)
        .where(main.UnitSupporter.user_id == user.id, main.UnitSupporter.unit_id == unit_id)
        .limit(1)
    )
    result = await context.db.main.execute(q)
    unitsupp = result.scalar()

    if unitsupp is None and ensure:
        unitsupp = main.UnitSupporter(user_id=user.id, unit_id=unit_id, amount=0)
        context.db.main.add(unitsupp)

    return unitsupp


async def add_supporter_unit(context: idol.BasicSchoolIdolContext, user: main.User, unit_id: int, quantity: int = 1):
    if quantity < 1:
        raise ValueError("invalid amount")

    info = await get_unit_info(context, unit_id)
    if info is not None and info.disable_rank_up == const.UNIT_CATEGORY.COSTUME:
        await costume.unlock(context, user, unit_model.CostumeInfo(unit_id=unit_id, is_rank_max=True, is_signed=False))
        return True

    unitsupp = await get_supporter_unit(context, user, unit_id, True)

    if unitsupp is None:
        return False

    unitsupp.amount = unitsupp.amount + quantity
    await album.update(context, user, unit_id, True, True, True)
    await context.db.main.flush()
    return True


async def sub_supporter_unit(context: idol.BasicSchoolIdolContext, user: main.User, unit_id: int, quantity: int = 1):
    if quantity < 1:
        raise ValueError("invalid amount")

    unitsupp = await get_supporter_unit(context, user, unit_id)

    if unitsupp is not None and unitsupp.amount >= quantity:
        unitsupp.amount = unitsupp.amount - quantity
        await context.db.main.flush()
        return True

    return False


async def get_all_supporter_unit(context: idol.BasicSchoolIdolContext, user: main.User):
    q = (
        sqlalchemy.select(main.UnitSupporter)
        .where(main.UnitSupporter.user_id == user.id)
        .order_by(main.UnitSupporter.unit_id)
    )
    result = await context.db.main.execute(q)
    supporters: list[tuple[int, int]] = []

    for row in result.scalars():
        supporters.append((row.unit_id, row.amount))

    return supporters


async def get_unit_support_list_response(context: idol.BasicSchoolIdolContext, /, user: main.User):
    supp_units = await get_all_supporter_unit(context, user)
    return [unit_model.SupporterInfoResponse(unit_id=supp[0], amount=supp[1]) for supp in supp_units]


@common.context_cacheable()
async def get_unit_info(context: idol.BasicSchoolIdolContext, unit_id: int, /):
    unit_info = await db.get_decrypted_row(context.db.unit, unit.Unit, unit_id)
    if unit_info is None:
        raise ValueError(f"info on unit_id {unit_id} does not exist")
    return unit_info


async def get_unit_info_by_ids(context: idol.BasicSchoolIdolContext, unit_ids: collections.abc.Iterable[int]):
    missing_ids: list[int] = []
    result: dict[int, unit.Unit | None] = dict.fromkeys(unit_ids)
    for unit_id in result:
        cached: unit.Unit | None = context.get_cache(get_unit_info.__name__, unit_id)
        if cached is None:
            missing_ids.append(unit_id)
        else:
            result[unit_id] = cached

    for batch in itertools.batched(missing_ids, 500):
        query = sqlalchemy.select(unit.Unit).where(unit.Unit.unit_id.in_(batch))
        rows = {row.unit_id: row for row in await context.db.unit.scalars(query)}
        for unit_id in batch:
            # We have to decrypt manually since we're querying the unit.Unit table directly.
            info = db.decrypt_row(context.db.unit, rows.get(unit_id))
            if info is None:
                raise ValueError(f"info on unit_id {unit_id} does not exist")

            context.set_cache(get_unit_info.__name__, unit_id, info)
            result[unit_id] = info

    return cast(dict[int, unit.Unit], result)


@common.context_cacheable()
async def get_unit_ids_by_types(context: idol.BasicSchoolIdolContext, unit_type_ids: frozenset[int]):
    query = sqlalchemy.select(unit.Unit.unit_id).where(unit.Unit.unit_type_id.in_(unit_type_ids))
    return list(await context.db.unit.scalars(query))


@common.context_cacheable("unit_rarity")
def get_unit_rarity(context: idol.BasicSchoolIdolContext, rarity: int, /):
    return context.db.unit.get(unit.Rarity, rarity)


@common.context_cacheable("unit_by_number")
async def get_unit_info_from_unit_number(context: idol.BasicSchoolIdolContext, unit_number: int, /):
    q = sqlalchemy.select(unit.Unit).where(unit.Unit.unit_number == unit_number)
    result = await context.db.unit.execute(q)
    unit_info = result.scalar()

    if unit_info is None:
        # Try decrypting all rows
        q = sqlalchemy.select(unit.Unit).where(unit.Unit.unit_number == 0)
        result = await context.db.unit.execute(q)
        for encrypted_unit_info in result.scalars():
            decrypted_unit_info = db.decrypt_row(context.db.unit, encrypted_unit_info)
            if decrypted_unit_info and decrypted_unit_info.unit_number == unit_number:
                unit_info = decrypted_unit_info
                break

    return unit_info


@common.context_cacheable("unit_level_up_pattern")
async def get_unit_level_up_pattern(context: idol.BasicSchoolIdolContext, unit_level_up_pattern_id: int, /):
    q = sqlalchemy.select(unit.UnitLevelUpPattern).where(
        unit.UnitLevelUpPattern.unit_level_up_pattern_id == unit_level_up_pattern_id
    )
    result = await context.db.unit.execute(q)
    return list(result.scalars())


@common.context_cacheable("unit_level_limit_pattern")
async def get_unit_level_limit_pattern(context: idol.BasicSchoolIdolContext, level_limit_id: int, /):
    q = (
        sqlalchemy.select(unit.LevelLimitPattern)
        .where(unit.LevelLimitPattern.unit_level_limit_id == level_limit_id)
        .order_by(unit.LevelLimitPattern.unit_level)
    )
    result = await context.db.unit.execute(q)
    return list(result.scalars())


@common.context_cacheable()
async def get_unit_skill(context: idol.BasicSchoolIdolContext, default_unit_skill_id: int | None, /):
    if default_unit_skill_id is None or default_unit_skill_id == 0:
        return None

    return await db.get_decrypted_row(context.db.unit, unit.UnitSkill, default_unit_skill_id)


async def preload_unit_info(context: idol.BasicSchoolIdolContext, units: collections.abc.Iterable[main.Unit]):
    unit_infos = await get_unit_info_by_ids(context, (unit_data.unit_id for unit_data in units))
    skill_ids = {unit_info.default_unit_skill_id for unit_info in unit_infos.values()}
    missing_ids = {i for i in skill_ids if i and context.get_cache(get_unit_skill.__name__, i) is None}

    for batch in itertools.batched(missing_ids, 500):
        query = sqlalchemy.select(unit.UnitSkill).where(unit.UnitSkill.unit_skill_id.in_(batch))
        for row in list(await context.db.unit.scalars(query)):
            # We have to decrypt manually since we're querying the unit.UnitSkill table directly.
            unit_skill = db.decrypt_row(context.db.unit, row)
            if unit_skill is not None:
                context.set_cache(get_unit_skill.__name__, unit_skill.unit_skill_id, unit_skill)

    return unit_infos


@common.context_cacheable("unit_skill_level_up_pattern")
async def get_unit_skill_level_up_pattern(context: idol.BasicSchoolIdolContext, unit_skill: int, /):
    q = (
        sqlalchemy.select(unit.UnitSkillLevelUpPattern)
        .where(unit.UnitSkillLevelUpPattern.unit_skill_level_up_pattern_id == unit_skill)
        .order_by(unit.UnitSkillLevelUpPattern.skill_level)
    )
    result = await context.db.unit.execute(q)
    return list(result.scalars())


def detach_from_deck_2(unit_owning_user_id: int, deck: main.UnitDeck):
    has = False
    if deck.unit_owning_user_id_1 == unit_owning_user_id:
        deck.unit_owning_user_id_1 = 0
        has = True
    elif deck.unit_owning_user_id_2 == unit_owning_user_id:
        deck.unit_owning_user_id_2 = 0
        has = True
    elif deck.unit_owning_user_id_3 == unit_owning_user_id:
        deck.unit_owning_user_id_3 = 0
        has = True
    elif deck.unit_owning_user_id_4 == unit_owning_user_id:
        deck.unit_owning_user_id_4 = 0
        has = True
    elif deck.unit_owning_user_id_5 == unit_owning_user_id:
        deck.unit_owning_user_id_5 = 0
        has = True
    elif deck.unit_owning_user_id_6 == unit_owning_user_id:
        deck.unit_owning_user_id_6 = 0
        has = True
    elif deck.unit_owning_user_id_7 == unit_owning_user_id:
        deck.unit_owning_user_id_7 = 0
        has = True
    elif deck.unit_owning_user_id_8 == unit_owning_user_id:
        deck.unit_owning_user_id_8 = 0
        has = True
    elif deck.unit_owning_user_id_9 == unit_owning_user_id:
        deck.unit_owning_user_id_9 = 0
        has = True

    return has


async def detach_from_all_deck(context: idol.SchoolIdolParams, /, user: main.User, unit_data: main.Unit):
    # Remove from deck first
    q = sqlalchemy.select(main.UnitDeck).where(main.UnitDeck.user_id == user.id)
    result = await context.db.main.execute(q)

    for deck in result.scalars():
        if detach_from_deck_2(unit_data.id, deck) and user.active_deck_index == deck.deck_number:
            raise idol.error.by_code(idol.error.ERROR_CODE_IGNORE_MAIN_DECK_UNIT)


async def remove_units(context: idol.SchoolIdolParams, user: main.User, units: collections.abc.Collection[main.Unit]):
    if not units:
        return

    unit_owning_user_ids = {unit_data.id for unit_data in units}
    if len(unit_owning_user_ids) != len(units):
        raise idol.error.by_code(idol.error.ERROR_CODE_UNIT_NOT_EXIST)

    for unit_data in units:
        validate_unit(user, unit_data)

        if user.center_unit_owning_user_id == unit_data.id:
            raise idol.error.by_code(idol.error.ERROR_CODE_UNIT_NOT_DISPOSE)

    # Remove from deck first
    q = sqlalchemy.select(main.UnitDeck).where(main.UnitDeck.user_id == user.id)
    for deck in list(await context.db.main.scalars(q)):
        for unit_owning_user_id in unit_owning_user_ids:
            if detach_from_deck_2(unit_owning_user_id, deck) and user.active_deck_index == deck.deck_number:
                raise idol.error.by_code(idol.error.ERROR_CODE_IGNORE_MAIN_DECK_UNIT)

    for batch in itertools.batched(unit_owning_user_ids, 500):
        # Remove SIS
        q = sqlalchemy.delete(main.UnitRemovableSkill).where(main.UnitRemovableSkill.unit_owning_user_id.in_(batch))
        await context.db.main.execute(q)

        q = sqlalchemy.select(main.Accessory).where(main.Accessory.equipping_unit_owning_user_id.in_(batch))
        for accessory in await context.db.main.scalars(q):
            set_accessory_wearer(accessory, None)

    # Remove from unit
    for unit_data in units:
        await context.db.main.delete(unit_data)

    await context.db.main.flush()


async def remove_unit(context: idol.SchoolIdolParams, user: main.User, unit_data: main.Unit):
    await remove_units(context, user, [unit_data])


@overload
async def load_unit_deck(
    context: idol.BasicSchoolIdolContext, user: main.User, index: int, ensure: Literal[False] = False
) -> tuple[main.UnitDeck, list[int]] | None: ...


@overload
async def load_unit_deck(
    context: idol.BasicSchoolIdolContext, user: main.User, index: int, ensure: Literal[True]
) -> tuple[main.UnitDeck, list[int]]: ...


VALID_DECK_ID = range(1, game_mater.GAME_SETTING.deck_max + 1)


async def load_unit_deck(context: idol.BasicSchoolIdolContext, user: main.User, index: int, ensure: bool = False):
    if index not in VALID_DECK_ID:
        raise ValueError("deck index out of range")

    q = sqlalchemy.select(main.UnitDeck).where(main.UnitDeck.user_id == user.id, main.UnitDeck.deck_number == index)
    result = await context.db.main.execute(q)
    deck = result.scalar()
    deckunits = [0, 0, 0, 0, 0, 0, 0, 0, 0]

    if deck is None:
        if not ensure:
            return None

        deck = main.UnitDeck(user_id=user.id, deck_number=index, name=strings.get("deck_default_name", index, context))
        context.db.main.add(deck)
        await context.db.main.flush()
    else:
        deckunits[0] = deck.unit_owning_user_id_1
        deckunits[1] = deck.unit_owning_user_id_2
        deckunits[2] = deck.unit_owning_user_id_3
        deckunits[3] = deck.unit_owning_user_id_4
        deckunits[4] = deck.unit_owning_user_id_5
        deckunits[5] = deck.unit_owning_user_id_6
        deckunits[6] = deck.unit_owning_user_id_7
        deckunits[7] = deck.unit_owning_user_id_8
        deckunits[8] = deck.unit_owning_user_id_9

    return deck, deckunits


async def save_unit_deck(
    context: idol.BasicSchoolIdolContext, user: main.User, deck: main.UnitDeck, unit_owning_user_ids: list[int]
):
    if deck.user_id != user.id:
        raise ValueError("invalid deck")

    unique_unit_owning_user_ids: set[int] = set()
    for uid in unit_owning_user_ids:
        if uid > 0:
            if uid in unique_unit_owning_user_ids:
                raise ValueError("unit_owning_user_ids has duplicates")
            else:
                unique_unit_owning_user_ids.add(uid)

    deck.unit_owning_user_id_1 = unit_owning_user_ids[0]
    deck.unit_owning_user_id_2 = unit_owning_user_ids[1]
    deck.unit_owning_user_id_3 = unit_owning_user_ids[2]
    deck.unit_owning_user_id_4 = unit_owning_user_ids[3]
    deck.unit_owning_user_id_5 = unit_owning_user_ids[4]
    deck.unit_owning_user_id_6 = unit_owning_user_ids[5]
    deck.unit_owning_user_id_7 = unit_owning_user_ids[6]
    deck.unit_owning_user_id_8 = unit_owning_user_ids[7]
    deck.unit_owning_user_id_9 = unit_owning_user_ids[8]
    await context.db.main.flush()


async def get_all_deck_simple(
    context: idol.BasicSchoolIdolContext, user: main.User
) -> list[tuple[int, str, tuple[int, int, int, int, int, int, int, int, int]]]:
    q = sqlalchemy.select(main.UnitDeck).where(main.UnitDeck.user_id == user.id).order_by(main.UnitDeck.deck_number)
    result = await context.db.main.execute(q)

    return [
        (
            deck.deck_number,
            deck.name,
            (
                deck.unit_owning_user_id_1,
                deck.unit_owning_user_id_2,
                deck.unit_owning_user_id_3,
                deck.unit_owning_user_id_4,
                deck.unit_owning_user_id_5,
                deck.unit_owning_user_id_6,
                deck.unit_owning_user_id_7,
                deck.unit_owning_user_id_8,
                deck.unit_owning_user_id_9,
            ),
        )
        for deck in result.scalars()
    ]


async def find_all_valid_deck_number_ids(context: idol.SchoolIdolParams, user: main.User):
    result: set[int] = set()

    for i in VALID_DECK_ID:
        deck_data = await load_unit_deck(context, user, i, False)
        if deck_data is not None and all(deck_data[1]):
            result.add(i)

    return result


async def set_unit_center(context: idol.BasicSchoolIdolContext, user: main.User, unit_data: main.Unit):
    validate_unit(user, unit_data)
    user.center_unit_owning_user_id = unit_data.id
    await context.db.main.flush()


async def get_unit_center(
    context: idol.BasicSchoolIdolContext, user: main.User, center_team_instead_of_partner: bool = False
):
    if center_team_instead_of_partner:
        current_deck = await load_unit_deck(context, user, user.active_deck_index, True)
        assert current_deck[1][4] > 0
        return current_deck[1][4]

    return user.center_unit_owning_user_id


async def idolize(context: idol.BasicSchoolIdolContext, user: main.User, unit_data: main.Unit):
    if unit_data.user_id != user.id:
        raise ValueError("invalid unit_id")

    unit_info = await get_unit_info(context, unit_data.unit_id)
    if unit_info is None:
        raise ValueError("unit info not found")

    rarity = await get_unit_rarity(context, unit_info.rarity)
    if rarity is None:
        raise ValueError("unit rarity not found")

    if unit_data.rank == unit_info.rank_max:
        # Already idolized
        return False

    unit_data.rank = unit_info.rank_max
    unit_data.display_rank = unit_info.rank_max
    unit_data.max_level = rarity.after_level_max

    await album.update(context, user, unit_data.unit_id, rank_max=True)
    await context.db.main.flush()

    return True


LOVE_POS_CALC_ORDER = (4, 0, 1, 2, 3, 5, 6, 7, 8)
LOVE_POS_CALC_WEIGHT = (5, 1, 1, 1, 1, 1, 1, 1, 1)
MAX_LOVE_ADD = [2147483647] * 9


def _get_added_love(love: int, current_love: list[int], max_love: list[int]):
    after_love = current_love.copy()

    # https://github.com/DarkEnergyProcessor/NPPS/blob/v3.1.x/modules/live/reward.php#L337-L369
    while love > 0:
        subtracted = 0

        for i, weight in zip(LOVE_POS_CALC_ORDER, LOVE_POS_CALC_WEIGHT):
            old_love = after_love[i]
            new_love = min(old_love + min(weight, love), max_love[i])
            added_love = new_love - old_love
            after_love[i] = new_love
            subtracted = subtracted + added_love
            love = love - added_love

            if love <= 0:
                break

        if subtracted == 0:
            break

    return after_love, love


async def add_love_by_deck(context: idol.BasicSchoolIdolContext, user: main.User, deck_index: int, love: int):
    deck_data = await load_unit_deck(context, user, deck_index, False)
    if deck_data is None:
        raise ValueError("invalid deck")

    unit_ids = deck_data[1]
    q = sqlalchemy.select(main.Unit).where(main.Unit.id.in_(unit_ids))
    unit_datas_by_id = {card.id: card for card in await context.db.main.scalars(q)}
    units = util.ensure_no_none([unit_datas_by_id.get(unit_id) for unit_id in unit_ids], ValueError, "incomplete deck")
    unit_infos = util.ensure_no_none(
        [await get_unit_info(context, u.unit_id) for u in units], ValueError, "unit info retrieval error"
    )
    unit_rarities = util.ensure_no_none(
        [await get_unit_rarity(context, u.rarity) for u in unit_infos], ValueError, "unit rarity retrieval error"
    )
    max_loves = [
        ur.after_love_max if ud.rank == ui.rank_max else ur.before_love_max
        for ur, ui, ud in zip(unit_rarities, unit_infos, units)
    ]

    before_love = [u.love for u in units]
    loves, remaining = _get_added_love(love, before_love, max_loves)

    total_unit_id_increment: dict[int, int] = {}  # for profile tracking

    for ud, before_love_int, after_love_int in zip(units, before_love, loves):
        value = total_unit_id_increment.get(ud.unit_id, 0) + after_love_int - before_love_int
        total_unit_id_increment[ud.unit_id] = value

    if remaining > 0:
        extra, _ = _get_added_love(remaining, loves, MAX_LOVE_ADD)

        for ud, before_love_int, after_love_int in zip(units, loves, extra):
            value = total_unit_id_increment.get(ud.unit_id, 0) + after_love_int - before_love_int
            total_unit_id_increment[ud.unit_id] = value

    for ur, ud, new_love in zip(unit_rarities, units, loves):
        ud.love = new_love

        await album.update(
            context,
            user,
            ud.unit_id,
            love_max=ud.love >= ur.after_love_max,
            favorite_point=album.Increment(total_unit_id_increment[ud.unit_id]),
        )

    await context.db.main.flush()
    return common.BeforeAfter[list[int]](before=before_love, after=loves)


def calculate_unit_stats(
    unit_info: unit.Unit, pattern: list[unit.UnitLevelUpPattern] | list[unit.LevelLimitPattern], exp: int
):
    result = UnitStatsResult(
        level=1,
        smile=unit_info.smile_max,
        pure=unit_info.pure_max,
        cool=unit_info.cool_max,
        hp=unit_info.hp_max,
        next_exp=0,
        merge_exp=pattern[0].merge_exp,
        merge_cost=pattern[0].merge_cost,
        sale_price=pattern[0].sale_price,
    )

    for diff in pattern:
        result.level = diff.unit_level
        result.smile = unit_info.smile_max - diff.smile_diff
        result.pure = unit_info.pure_max - diff.pure_diff
        result.cool = unit_info.cool_max - diff.cool_diff
        result.hp = unit_info.hp_max - diff.hp_diff
        result.next_exp = diff.next_exp
        result.merge_exp = diff.merge_exp
        result.merge_cost = diff.merge_cost
        result.sale_price = diff.sale_price

        if diff.next_exp > exp:
            break

    return result


def get_exp_for_target_level(
    unit_info: unit.Unit, patterns: list[unit.UnitLevelUpPattern] | list[unit.LevelLimitPattern], level: int
):
    if level == 1:
        return 0

    for pattern in patterns:
        if pattern.unit_level == level - 1:
            return pattern.next_exp

    return patterns[-2].next_exp


def calculate_unit_skill_stats(
    unit_skill: unit.UnitSkill | None, pattern: list[unit.UnitSkillLevelUpPattern] | None, exp: int
):
    if unit_skill is None or pattern is None:
        return (1, 0)

    last = pattern[-1]
    for stat in pattern:
        if stat.next_exp > exp:
            return (stat.skill_level, stat.next_exp)

    return (last.skill_level, 0)


@common.context_cacheable("unit_stats_calculated")
async def get_unit_stats_from_unit_data(context: idol.BasicSchoolIdolContext, calckey: UnitStatsCalculationID):
    unit_info = await get_unit_info(context, calckey.unit_id)
    assert unit_info is not None
    unit_rarity = await get_unit_rarity(context, unit_info.rarity)
    assert unit_rarity is not None

    levelup_pattern = await get_unit_level_up_pattern(context, unit_info.unit_level_up_pattern_id)
    stats = calculate_unit_stats(unit_info, levelup_pattern, calckey.exp)

    if (
        calckey.level_limit_id > 0
        and stats.level >= unit_rarity.after_level_max
        and calckey.max_level > unit_rarity.after_level_max
    ):
        # Use level_limit pattern
        levelup_pattern = await get_unit_level_limit_pattern(context, calckey.level_limit_id)
        stats = calculate_unit_stats(unit_info, levelup_pattern, calckey.exp)

    return stats


async def register_costume(context: idol.BasicSchoolIdolContext, owner: main.User, card: main.Unit):
    info = await get_unit_info(context, card.unit_id)
    if (
        card.user_id != owner.id
        or not card.active
        or info is None
        or info.disable_rank_up
        or card.rank != info.rank_max
    ):
        return None

    rarity = await get_unit_rarity(context, info.rarity)
    if rarity is None:
        raise ValueError("missing unit rarity")

    stats = await get_unit_stats_from_unit_data(context, UnitStatsCalculationID.from_unit_data(card))
    if stats.level < rarity.costume_level_limit:
        return None

    variants = [unit_model.CostumeInfo(unit_id=card.unit_id, is_rank_max=True, is_signed=False)]
    if info.normal_card_id != info.rank_max_card_id:
        variants.append(unit_model.CostumeInfo(unit_id=card.unit_id, is_rank_max=False, is_signed=False))
    if card.is_signed and await has_signed_variant(context, card.unit_id):
        variants.append(unit_model.CostumeInfo(unit_id=card.unit_id, is_rank_max=True, is_signed=True))

    return [variant for variant in variants if await costume.unlock(context, owner, variant)]


async def get_unit_data_full_info(
    context: idol.BasicSchoolIdolContext,
    unit_data: main.Unit,
    *,
    equipped_costumes: collections.abc.Mapping[int, unit_model.CostumeInfo] | None = None,
):
    unit_info = await get_unit_info(context, unit_data.unit_id)
    if unit_info is None:
        raise ValueError("unit_info is none")

    # Calculate unit level
    unit_rarity = await get_unit_rarity(context, unit_info.rarity)
    if unit_rarity is None:
        raise RuntimeError("unit_rarity is none")

    stats = await get_unit_stats_from_unit_data(context, UnitStatsCalculationID.from_unit_data(unit_data))

    # Calculate unit skill level
    skill = await get_unit_skill(context, unit_info.default_unit_skill_id)
    if skill is not None:
        skill_levels = await get_unit_skill_level_up_pattern(
            context,
            skill.unit_skill_level_up_pattern_id,
        )

        skill_stats = calculate_unit_skill_stats(skill, skill_levels, unit_data.skill_exp)
        skill_max = skill_stats[0] == skill.max_level
        skill_level = skill_stats[0]
    else:
        skill_max = True
        skill_level = 1

    idolized = unit_data.rank == unit_info.rank_max
    max_love = unit_rarity.after_love_max if idolized else unit_rarity.before_love_max
    real_max_exp = 0 if stats.level == unit_rarity.before_level_max and not idolized else stats.next_exp
    removable_skill_max = unit_data.unit_removable_skill_capacity == unit_info.max_removable_skill_capacity

    return (
        unit_model.UnitInfoData(
            unit_owning_user_id=unit_data.id or 0,
            unit_id=unit_data.unit_id,
            unit_rarity_id=unit_info.rarity,
            exp=unit_data.exp,
            next_exp=real_max_exp,
            level=stats.level,
            max_level=unit_data.max_level,
            level_limit_id=unit_data.level_limit_id,
            rank=unit_data.rank,
            max_rank=unit_info.rank_max,
            love=unit_data.love,
            max_love=max_love,
            unit_skill_exp=unit_data.skill_exp,
            unit_skill_level=skill_level,
            max_hp=stats.hp,
            unit_removable_skill_capacity=unit_data.unit_removable_skill_capacity,
            favorite_flag=unit_data.favorite_flag,
            display_rank=unit_data.display_rank,
            costume=(
                await costume.get_equipped(context, unit_data)
                if equipped_costumes is None
                else equipped_costumes.get(unit_data.id)
            ),
            is_rank_max=idolized,
            is_love_max=unit_data.love >= unit_rarity.after_love_max,
            is_level_max=stats.level >= unit_rarity.after_level_max,
            is_signed=unit_data.is_signed and await has_signed_variant(context, unit_data.unit_id),
            is_skill_level_max=skill_max,
            is_removable_skill_capacity_max=removable_skill_max,
            insert_date=util.timestamp_to_datetime(unit_data.insert_date),
        ),
        stats,
    )


def calculate_bonus_stat_of_removable_skill(removable_skill: unit.RemovableSkill, stats: tuple[int, int, int]):
    result: list[int] = [0, 0, 0]

    if removable_skill.effect_type in range(1, 4):
        # We only care about smile/pure/cool for now
        i = removable_skill.effect_type - 1
        if removable_skill.fixed_value_flag:
            result[i] = math.ceil(removable_skill.effect_value)
        else:
            result[i] = math.ceil(stats[i] * removable_skill.effect_value / 100.0)

    return result[0], result[1], result[2]


@common.context_cacheable("unit_type_member_tag")
async def _unit_type_has_tag_impl(context: idol.BasicSchoolIdolContext, unit_type_member_tag_ids: tuple[int, int], /):
    q = sqlalchemy.select(unit.UnitTypeMemberTag).where(
        unit.UnitTypeMemberTag.unit_type_id == unit_type_member_tag_ids[0],
        unit.UnitTypeMemberTag.member_tag_id == unit_type_member_tag_ids[1],
    )
    result = await context.db.unit.execute(q)
    return result.scalar() is not None


async def unit_type_has_tag(context: idol.BasicSchoolIdolContext, unit_type_id: int, member_tag_id: int):
    return await _unit_type_has_tag_impl(context, (unit_type_id, member_tag_id))


@common.context_cacheable("unit_leader_skill")
def get_leader_skill(context: idol.BasicSchoolIdolContext, leader_skill: int, /):
    return db.get_decrypted_row(context.db.unit, unit.LeaderSkill, leader_skill)


@common.context_cacheable("unit_extra_leader_skill")
def get_extra_leader_skill(context: idol.BasicSchoolIdolContext, leader_skill: int, /):
    return context.db.unit.get(unit.ExtraLeaderSkill, leader_skill)


async def get_removable_skill_info(context: idol.BasicSchoolIdolContext, user: main.User, removable_skill_id: int):
    q = sqlalchemy.select(main.RemovableSkillInfo).where(
        main.RemovableSkillInfo.user_id == user.id,
        main.RemovableSkillInfo.unit_removable_skill_id == removable_skill_id,
    )
    result = await context.db.main.execute(q)
    return result.scalar()


@common.context_cacheable("unit_removable_skill")
async def get_removable_skill_game_info(context: idol.BasicSchoolIdolContext, removable_skill_id: int, /):
    return await db.get_decrypted_row(context.db.unit, unit.RemovableSkill, removable_skill_id)


async def get_unit_removable_skill_count(
    context: idol.BasicSchoolIdolContext, user: main.User, removable_skill_id: int
):
    removable_skill = await get_removable_skill_info(context, user, removable_skill_id)
    return 0 if removable_skill is None else removable_skill.amount


async def get_all_unit_removable_skill(context: idol.BasicSchoolIdolContext, user: main.User):
    q = sqlalchemy.select(main.RemovableSkillInfo).where(main.RemovableSkillInfo.user_id == user.id)
    result = await context.db.main.execute(q)
    return list(result.scalars())


async def get_unit_removable_skills(context: idol.BasicSchoolIdolContext, unit_data: main.Unit):
    q = sqlalchemy.select(main.UnitRemovableSkill).where(main.UnitRemovableSkill.unit_owning_user_id == unit_data.id)
    result = await context.db.main.execute(q)
    return list(sis.unit_removable_skill_id for sis in result.scalars())


async def get_units_removable_skills(context: idol.BasicSchoolIdolContext, units: collections.abc.Iterable[main.Unit]):
    result: dict[int, list[int]] = {unit_data.id: [] for unit_data in units}
    for batch in itertools.batched(result, 500):
        q = (
            sqlalchemy.select(main.UnitRemovableSkill)
            .where(main.UnitRemovableSkill.unit_owning_user_id.in_(batch))
            .order_by(main.UnitRemovableSkill.id)
        )
        for sis in await context.db.main.scalars(q):
            result[sis.unit_owning_user_id].append(sis.unit_removable_skill_id)

    return result


async def get_all_unit_removable_skills(context: idol.BasicSchoolIdolContext, user: main.User):
    q = sqlalchemy.select(main.UnitRemovableSkill).where(main.UnitRemovableSkill.user_id == user.id)
    result = await context.db.main.execute(q)
    sis_by_unit_id: dict[int, list[int]] = {}

    for sis in result.scalars():
        if sis.unit_owning_user_id not in sis_by_unit_id:
            sis_info = []
            sis_by_unit_id[sis.unit_owning_user_id] = sis_info
        else:
            sis_info = sis_by_unit_id[sis.unit_owning_user_id]
        sis_info.append(sis.unit_removable_skill_id)

    return sis_by_unit_id


async def add_unit_removable_skill(
    context: idol.BasicSchoolIdolContext, user: main.User, removable_skill_id: int, amount: int = 1
):
    removable_skill = await get_removable_skill_info(context, user, removable_skill_id)
    if removable_skill is None:
        removable_skill = main.RemovableSkillInfo(
            user_id=user.id, unit_removable_skill_id=removable_skill_id, amount=0, insert_date=util.time()
        )
        context.db.main.add(removable_skill)

    removable_skill.amount = removable_skill.amount + amount
    await context.db.main.flush()
    return removable_skill.amount


async def sub_unit_removable_skill(
    context: idol.BasicSchoolIdolContext, /, user: main.User, removable_skill_id: int, amount: int = 1
):
    if amount < 1:
        raise ValueError("invalid amount")

    removable_skill = await get_removable_skill_info(context, user, removable_skill_id)
    if removable_skill is None:
        return -amount

    removable_skill.amount = removable_skill.amount - amount
    if removable_skill.amount >= 0:
        await context.db.main.flush()
    return removable_skill.amount


async def get_unequipped_removable_skill_count(
    context: idol.BasicSchoolIdolContext, user: main.User, removable_skill_id: int
):
    q = (
        sqlalchemy.select(sqlalchemy.func.count())
        .select_from(main.UnitRemovableSkill)
        .where(
            main.UnitRemovableSkill.user_id == user.id,
            main.UnitRemovableSkill.unit_removable_skill_id == removable_skill_id,
        )
    )
    equipped = await context.db.main.scalar(q) or 0
    return await get_unit_removable_skill_count(context, user, removable_skill_id) - equipped


async def rank_up_removable_skill(
    context: idol.BasicSchoolIdolContext, /, user: main.User, removable_skill_id: int, count: int
):
    if count <= 0:
        raise ValueError("rank up count must be positive")

    exchange = await context.db.unit.get(unit.RemovableSkillExchange, removable_skill_id)
    if exchange is None:
        raise ValueError("removable skill cannot be ranked up")

    if await get_unequipped_removable_skill_count(context, user, removable_skill_id) < exchange.amount * count:
        raise ValueError("not enough unequipped removable skills")

    game_coin_amount = exchange.game_coin_amount * count
    if user.game_coin < game_coin_amount:
        raise ValueError("not enough game coin")

    await sub_unit_removable_skill(context, user, removable_skill_id, exchange.amount * count)
    await add_unit_removable_skill(context, user, exchange.next_unit_removable_skill_id, count)
    user.game_coin -= game_coin_amount


async def attach_unit_removable_skill(context: idol.BasicSchoolIdolContext, unit: main.Unit, removable_skill_id: int):
    q = sqlalchemy.select(main.UnitRemovableSkill).where(
        main.UnitRemovableSkill.unit_owning_user_id == unit.id,
        main.UnitRemovableSkill.unit_removable_skill_id == removable_skill_id,
    )
    result = await context.db.main.execute(q)
    if result.scalar() is None:
        sis = main.UnitRemovableSkill(
            unit_owning_user_id=unit.id, user_id=unit.user_id, unit_removable_skill_id=removable_skill_id
        )
        context.db.main.add(sis)
        await context.db.main.flush()
        return True

    return False


async def detach_unit_removable_skill(context: idol.BasicSchoolIdolContext, unit: main.Unit, removable_skill_id: int):
    q = sqlalchemy.delete(main.UnitRemovableSkill).where(
        main.UnitRemovableSkill.unit_owning_user_id == unit.id,
        main.UnitRemovableSkill.unit_removable_skill_id == removable_skill_id,
    )
    result = cast(sqlalchemy.CursorResult, await context.db.main.execute(q))
    return result.rowcount > 0


async def get_removable_skill_info_request(context: idol.BasicSchoolIdolContext, user: main.User):
    owning_info = await get_all_unit_removable_skill(context, user)
    sis_info = await get_all_unit_removable_skills(context, user)

    used_sis: dict[int, int] = {}
    for unit_sis in sis_info.values():
        for sis in unit_sis:
            used_sis[sis] = used_sis.setdefault(sis, 0) + 1

    return unit_model.RemovableSkillInfoResponse(
        owning_info=[
            unit_model.OwningRemovableSkillInfo(
                unit_removable_skill_id=i.unit_removable_skill_id,
                total_amount=i.amount,
                equipped_amount=used_sis.get(i.unit_removable_skill_id, 0),
                insert_date=util.timestamp_to_datetime(i.insert_date),
            )
            for i in owning_info
        ],
        equipment_info=dict(
            (
                str(i),
                unit_model.EquipRemovableSkillInfo(
                    unit_owning_user_id=i,
                    detail=[unit_model.EquipRemovableSkillInfoDetail(unit_removable_skill_id=sis) for sis in v],
                ),
            )
            for i, v in sis_info.items()
        ),
    )


async def unit_to_item[_T: unit_model.UnitSupportItem](
    context: idol.BasicSchoolIdolContext, unit_data: main.Unit, *, cls: type[_T] = unit_model.UnitItem
):
    unit_info_data = await get_unit_data_full_info(context, unit_data)
    return cls.model_validate(
        unit_info_data[0].model_dump() | {"add_type": const.ADD_TYPE.UNIT, "item_id": unit_data.unit_id, "amount": 1}
    )


@common.context_cacheable("unit_support_member")
async def is_support_member(context: idol.BasicSchoolIdolContext, unit_id: int, /):
    unit_info = await context.db.unit.get(unit.Unit, unit_id)
    if unit_info is None:
        raise ValueError("invalid unit_id")
    return unit_info.disable_rank_up > 0


@dataclasses.dataclass
class QuickAddResult:
    unit_id: int
    as_item_reward: unit_model.UnitSupportItem | unit_model.UnitItem
    unit_data: main.Unit | None = None
    full_info: unit_model.UnitInfoData | None = None
    stats: UnitStatsResult | None = None

    def update_unit_owning_user_id(self):
        if self.unit_data is not None:
            if self.full_info is not None:
                self.full_info.unit_owning_user_id = self.unit_data.id
            if isinstance(self.as_item_reward, unit_model.UnitItem):
                self.as_item_reward.unit_owning_user_id = self.unit_data.id


async def quick_create_by_unit_add(
    context: idol.BasicSchoolIdolContext, user: main.User, unit_id: int, *, level: int = 1
):
    new_unit_flag = not await album.has_ever_got_unit(context, user, unit_id)
    if await is_support_member(context, unit_id):
        unit_info = await get_unit_info(context, unit_id)
        assert unit_info is not None
        if unit_info.disable_rank_up == const.UNIT_CATEGORY.COSTUME:
            return QuickAddResult(unit_id, await create_unit_item(context, unit_id))

        return QuickAddResult(
            unit_id,
            unit_model.UnitSupportItem(
                item_id=unit_id,
                is_support_member=True,
                new_unit_flag=new_unit_flag,
                unit_rarity_id=unit_info.rarity,
                attribute=unit_info.attribute_id,
            ),
        )
    else:
        unit_data = await create_unit(context, user, unit_id, True, level=level)
        assert unit_data is not None
        unit_info = await get_unit_info(context, unit_id)
        assert unit_info is not None
        unit_full_info = await get_unit_data_full_info(context, unit_data)
        return QuickAddResult(
            unit_id=unit_id,
            as_item_reward=unit_model.UnitItem(
                item_id=unit_id,
                new_unit_flag=new_unit_flag,
                attribute=unit_info.attribute_id,
                **util.shallow_dump(unit_full_info[0]),
            ),
            unit_data=unit_data,
            full_info=unit_full_info[0],
            stats=unit_full_info[1],
        )


async def process_quick_add(
    context: idol.BasicSchoolIdolContext,
    /,
    user: main.User,
    quick_add_result: QuickAddResult,
    *,
    current_unit_count: int | None = None,
    reason_jp: str = "Reward",
    reason_en: str = "Reward",
    expire: int = 0,
):
    if current_unit_count is None:
        current_unit_count = await count_units(context, user, True)
        if isinstance(quick_add_result.as_item_reward, unit_model.CostumeItem):
            await add_supporter_unit(context, user, quick_add_result.unit_id)
    else:
        # Add directly
        if quick_add_result.unit_data:
            if current_unit_count >= user.unit_max:
                # Move to present box
                quick_add_result.as_item_reward.reward_box_flag = True
                await reward.add_item(context, user, quick_add_result.as_item_reward, reason_jp, reason_en, expire)
            else:
                assert quick_add_result.full_info is not None
                await add_unit_by_object(context, user, quick_add_result.unit_data)
                # Update unit_owning_user_id
                quick_add_result.update_unit_owning_user_id()
                current_unit_count = current_unit_count + 1
        else:
            # Add directly
            await add_supporter_unit(context, user, quick_add_result.unit_id)
    return current_unit_count


@common.context_cacheable("has_signed_variant")
async def has_signed_variant(context: idol.BasicSchoolIdolContext, unit_id: int):
    return await context.db.unit.get(unit.SignAsset, unit_id) is not None


async def is_unit_max(context: idol.BasicSchoolIdolContext, user: main.User):
    unit_count = await count_units(context, user, True)
    return unit_count >= user.unit_max


async def get_exchange_point_id_by_unit_id(context: idol.BasicSchoolIdolContext, /, unit_id: int):
    # TODO: Probably allow this to be configurable?
    if await exchange.is_festival_unit(context, unit_id):
        return 6

    unit_info = await get_unit_info(context, unit_id)
    assert unit_info is not None
    match unit_info.rarity:
        case 2:
            return 2
        case 3:
            return 3
        case 4:
            return 4
        case 5:
            return 5
        case _:
            return 0


def get_practice_material_exp(base_attribute_id: int, material_attribute_id: int, merge_exp: int) -> float:
    all_attribute_id = 5
    if material_attribute_id in (base_attribute_id, all_attribute_id):
        return merge_exp * game_mater.GAME_SETTING.evolution_attribute_bonus
    return merge_exp


def get_exp_multiplier(evolution_type: const.EVOLUTION_BONUS_TYPE):
    match evolution_type:
        case const.EVOLUTION_BONUS_TYPE.SUPER_SUCCESS:
            return 1.5
        case const.EVOLUTION_BONUS_TYPE.ULTRA_SUCCESS:
            return 2.0
        case _:
            return 1.0


async def get_max_exp(
    context: idol.BasicSchoolIdolContext,
    /,
    unit_data: main.Unit,
    unit_info: unit.Unit | None = None,
    unit_rarity: unit.Rarity | None = None,
):
    if unit_info is None:
        unit_info = await get_unit_info(context, unit_data.unit_id)
        assert unit_info is not None
    if unit_rarity is None:
        unit_rarity = await get_unit_rarity(context, unit_info.rarity)
        assert unit_rarity is not None

    if unit_data.max_level > unit_rarity.after_level_max and unit_data.level_limit_id > 0:
        levelup_pattern = await get_unit_level_limit_pattern(context, unit_data.level_limit_id)
        return get_exp_for_target_level(unit_info, levelup_pattern, unit_data.max_level)

    idolized = unit_data.rank >= unit_info.rank_max
    target_level = unit_rarity.after_level_max if idolized else unit_rarity.before_level_max
    levelup_pattern = await get_unit_level_up_pattern(context, unit_info.unit_level_up_pattern_id)
    return levelup_pattern[target_level - 2].next_exp


async def raise_unit_level_cap(
    context: idol.BasicSchoolIdolContext, user: main.User, unit_owning_user_id: int, item_id: int, count: int
):
    if count <= 0:
        raise ValueError("jewel count must be positive")

    jewel = await context.db.item.get(item_db.UnitEnhanceItem, item_id)
    if jewel is None or jewel.enhance_type != 1 or jewel.enhance_amount <= 0:
        raise ValueError("invalid level cap jewel")

    unit_data = await context.db.main.get(main.Unit, unit_owning_user_id)
    if unit_data is None or unit_data.user_id != user.id or not unit_data.active:
        raise ValueError("active unit not owned by user")

    unit_info = await get_unit_info(context, unit_data.unit_id)
    if unit_info is None:
        raise ValueError("unit info not found")
    if (jewel.unit_id is not None and jewel.unit_id != unit_info.unit_id) or (
        jewel.rarity is not None and jewel.rarity != unit_info.rarity
    ):
        raise ValueError("jewel does not apply to this unit")

    level_limit = await context.db.unit.get(unit.LevelLimit, unit_data.level_limit_id)
    if unit_data.level_limit_id < 1 or level_limit is None:
        raise ValueError("unit has no level limit pattern")

    new_max_level = unit_data.max_level + count * jewel.enhance_amount
    if new_max_level > level_limit.enhanced_max_level:
        raise ValueError("new level cap exceeds the unit's limit")

    stats = await get_unit_stats_from_unit_data(context, UnitStatsCalculationID.from_unit_data(unit_data))
    if stats.level < 100:
        raise ValueError("unit must be at least level 100")

    balance = await item.get_item_data(context, user, item_id)
    if balance is None or balance.amount < count:
        raise ValueError("not enough level cap jewels")

    balance.amount -= count
    unit_data.max_level = new_max_level
    return unit_data


async def get_unit_skill_level_data(context: idol.BasicSchoolIdolContext, /, unit_skill_id: int, level: int):
    q = sqlalchemy.select(unit.UnitSkillLevel).where(
        unit.UnitSkillLevel.unit_skill_id == unit_skill_id, unit.UnitSkillLevel.skill_level == level
    )
    result = await context.db.unit.execute(q)
    return db.decrypt_row(context.db.unit, result.scalar())


async def get_max_skill_exp(context: idol.BasicSchoolIdolContext, /, unit_info: unit.Unit):
    skill = await get_unit_skill(context, unit_info.default_unit_skill_id)
    if skill is not None:
        skill_levels = await get_unit_skill_level_up_pattern(context, skill.unit_skill_level_up_pattern_id)
        if len(skill_levels) > 1:
            return skill_levels[-2].next_exp

    return 0


async def create_unit_item(
    context: idol.BasicSchoolIdolContext,
    unit_id: int,
    amount: int = 1,
    /,
    extra_data: unit_model.UnitExtraData | None = unit_model.UnitExtraData.EMPTY,
):
    unit_info = await get_unit_info(context, unit_id)
    if unit_info is None:
        raise ValueError("invalid unit_id")

    if unit_info.disable_rank_up == const.UNIT_CATEGORY.COSTUME:
        return unit_model.CostumeItem(
            item_id=unit_id, unit_rarity_id=unit_info.rarity, attribute=unit_info.attribute_id, amount=amount
        )
    if unit_info.disable_rank_up > 0:
        return unit_model.UnitSupportItem(
            item_id=unit_id, unit_rarity_id=unit_info.rarity, attribute=unit_info.attribute_id, amount=amount
        )

    if extra_data is None:
        extra_data = unit_model.UnitExtraData.EMPTY

    # Calculate unit level
    rarity_data = await get_unit_rarity(context, unit_info.rarity)
    if rarity_data is None:
        raise RuntimeError("unit_rarity is none")

    # FIXME: Determine if it's promo card and set to 2 in that case
    level_limit_id = int(unit_info.rarity == 4)
    rank = util.clamp(extra_data.rank, unit_info.rank_min, unit_info.rank_max)
    idolized = rank == unit_info.rank_max
    max_level = rarity_data.after_level_max if idolized else rarity_data.before_level_max
    if (
        idolized
        and extra_data.max_level is not None
        and extra_data.max_level >= max_level
        and extra_data.level_limit_id is not None
        and extra_data.level_limit_id > 0
    ):
        limit_pattern = await get_unit_level_limit_pattern(context, extra_data.level_limit_id)
        if (
            limit_pattern
            and limit_pattern[0].unit_level <= max_level
            and any(row.unit_level == extra_data.max_level for row in limit_pattern)
        ):
            max_level = extra_data.max_level
            level_limit_id = extra_data.level_limit_id

    max_love = rarity_data.after_love_max if idolized else rarity_data.before_love_max
    love = util.clamp(extra_data.love, 0, max_love)
    removable_skill_capacity = util.clamp(
        util.default(extra_data.unit_removable_skill_capacity, unit_info.default_removable_skill_capacity),
        0,
        unit_info.max_removable_skill_capacity,
    )
    removable_skill_max = removable_skill_capacity == unit_info.max_removable_skill_capacity

    if extra_data.level is not None:
        unit_level_up_pattern = await get_unit_level_up_pattern(context, unit_info.unit_level_up_pattern_id)
        exp = get_exp_for_target_level(unit_info, unit_level_up_pattern, extra_data.level)
    else:
        exp = extra_data.exp

    # Get next EXP
    stats = await get_unit_stats_from_unit_data(
        context, UnitStatsCalculationID(unit_id=unit_id, exp=exp, max_level=max_level, level_limit_id=level_limit_id)
    )
    real_max_exp = 0 if stats.level == rarity_data.before_level_max and not idolized else stats.next_exp

    # Calculate unit skill level
    skill = await get_unit_skill(context, unit_info.default_unit_skill_id)
    if skill is not None:
        skill_levels = await get_unit_skill_level_up_pattern(
            context,
            skill.unit_skill_level_up_pattern_id,
        )

        skill_stats = calculate_unit_skill_stats(skill, skill_levels, extra_data.skill_exp)
        skill_max = skill_stats[0] == skill.max_level
        skill_level = skill_stats[0]
    else:
        skill_max = True
        skill_level = 1

    return unit_model.UnitItem(
        item_id=unit_id,
        amount=amount,
        unit_owning_user_id=0,
        unit_rarity_id=unit_info.rarity,
        exp=exp,
        next_exp=real_max_exp,
        level=stats.level,
        max_level=max_level,
        level_limit_id=level_limit_id,
        rank=rank,
        max_rank=unit_info.rank_max,
        love=love,
        max_love=max_love,
        unit_skill_exp=extra_data.skill_exp,
        unit_skill_level=skill_level,
        max_hp=stats.hp,
        unit_removable_skill_capacity=removable_skill_capacity,
        favorite_flag=False,
        display_rank=max(extra_data.display_rank, unit_info.rank_min),
        is_rank_max=idolized,
        is_love_max=love >= rarity_data.after_love_max,
        is_level_max=stats.level >= rarity_data.after_level_max,
        is_signed=extra_data.is_signed,
        is_skill_level_max=skill_max,
        is_removable_skill_capacity_max=removable_skill_max,
        insert_date=util.timestamp_to_datetime(),
        attribute=unit_info.attribute_id,
    )


async def create_unit_data(
    context: idol.BasicSchoolIdolContext, user: main.User, unit_item: unit_model.UnitItem, /, active: bool = True
):
    return main.Unit(
        user_id=user.id,
        unit_id=unit_item.unit_id,
        active=active,
        favorite_flag=unit_item.favorite_flag,
        is_signed=unit_item.is_signed,
        insert_date=util.time(),
        exp=unit_item.exp,
        skill_exp=unit_item.unit_skill_exp,
        max_level=unit_item.max_level,
        love=unit_item.love,
        rank=unit_item.rank,
        display_rank=unit_item.display_rank,
        level_limit_id=unit_item.level_limit_id,
        unit_removable_skill_capacity=unit_item.unit_removable_skill_capacity,
    )


async def unit_info_data_to_unit_item(context: idol.BasicSchoolIdolContext, unit_info_data: unit_model.UnitInfoData, /):
    unit_info = await get_unit_info(context, unit_info_data.unit_id)
    if unit_info is None:
        raise ValueError("cannot find unit info (db corrupt?)")

    rarity = unit_info_data.unit_rarity_id
    if rarity is None:
        rarity = unit_info.rarity

    return unit_model.UnitItem(
        item_id=unit_info_data.unit_id,
        unit_owning_user_id=unit_info_data.unit_owning_user_id,
        unit_rarity_id=rarity,
        exp=unit_info_data.exp,
        next_exp=unit_info_data.next_exp,
        level=unit_info_data.level,
        max_level=unit_info_data.max_level,
        level_limit_id=unit_info_data.level_limit_id,
        rank=unit_info_data.rank,
        max_rank=unit_info_data.max_rank,
        love=unit_info_data.love,
        max_love=unit_info_data.max_love,
        unit_skill_exp=unit_info_data.unit_skill_exp,
        unit_skill_level=unit_info_data.skill_level,
        max_hp=unit_info_data.max_hp,
        unit_removable_skill_capacity=unit_info_data.unit_removable_skill_capacity,
        favorite_flag=unit_info_data.favorite_flag,
        display_rank=unit_info_data.display_rank,
        is_rank_max=unit_info_data.is_rank_max,
        is_love_max=unit_info_data.is_love_max,
        is_level_max=unit_info_data.is_level_max,
        is_signed=unit_info_data.is_signed,
        costume=unit_info_data.costume,
        is_skill_level_max=unit_info_data.is_skill_level_max,
        is_removable_skill_capacity_max=unit_info_data.is_removable_skill_capacity_max,
        insert_date=unit_info_data.insert_date,
        attribute=unit_info.attribute_id,
    )


UNIT_FIELDS_TO_COPY = set(
    itertools.chain(unit_model.UnitItem.model_fields.keys(), unit_model.UnitItem.model_computed_fields.keys())
) - set(item_model.Item.model_fields.keys())
UNIT_SUPPORT_FIELDS_TO_COPY = set(
    itertools.chain(
        unit_model.UnitSupportItem.model_fields.keys(), unit_model.UnitSupportItem.model_computed_fields.keys()
    )
) - set(item_model.Item.model_fields.keys())


def populate_unit_item_to_other(unit_item: unit_model.UnitItem | unit_model.UnitSupportItem, other: pydantic.BaseModel):
    match unit_item:
        case unit_model.UnitItem():
            target_set = UNIT_FIELDS_TO_COPY
        case unit_model.UnitSupportItem():
            target_set = UNIT_SUPPORT_FIELDS_TO_COPY
        case _:
            raise TypeError("expected UnitItem or UnitSupportItem")

    for k in target_set:
        setattr(other, k, getattr(unit_item, k))


async def tupleize_unit_id_and_type(context: idol.BasicSchoolIdolContext, unit_ids: list[int]):
    unit_type_ids = [(await get_unit_info(context, u)).unit_type_id for u in unit_ids]
    return (
        unit_ids[0],
        unit_ids[1],
        unit_ids[2],
        unit_ids[3],
        unit_ids[4],
        unit_ids[5],
        unit_ids[6],
        unit_ids[7],
        unit_ids[8],
    ), (
        unit_type_ids[0],
        unit_type_ids[1],
        unit_type_ids[2],
        unit_type_ids[3],
        unit_type_ids[4],
        unit_type_ids[5],
        unit_type_ids[6],
        unit_type_ids[7],
        unit_type_ids[8],
    )


@common.context_cacheable("accessory")
async def get_accessory_info(context: idol.BasicSchoolIdolContext, accessory_id: int):
    return await context.db.unit.get(unit.Accessory, accessory_id)


async def get_accessory_setting(context: idol.BasicSchoolIdolContext):
    cached: unit.AccessoryBaseSetting | None = context.get_cache("get_accessory_setting", 1)
    if cached is None:
        q = (
            sqlalchemy.select(unit.AccessoryBaseSetting)
            .order_by(unit.AccessoryBaseSetting.accessory_base_setting_id.desc())
            .limit(1)
        )
        cached = await context.db.unit.scalar(q)
        if cached is None:
            raise ValueError("missing accessory base settings")

        context.set_cache("get_accessory_setting", 1, cached)

    return cached


async def is_material_accessories(context: idol.BasicSchoolIdolContext, *accessory_ids: int):
    q = sqlalchemy.select(unit.Accessory.accessory_id, unit.Accessory.is_material).where(
        unit.Accessory.accessory_id.in_(accessory_ids)
    )
    result = await context.db.unit.execute(q)
    return {k: bool(v) for k, v in result.all()}


async def is_material_accessory(context: idol.BasicSchoolIdolContext, accessory_id: int):
    accessory_info = await get_accessory_info(context, accessory_id)
    return bool(accessory_info is not None and accessory_info.is_material)


async def draw_accessory(
    context: idol.BasicSchoolIdolContext,
    first: unit_model.UnitInfoData,
    second: unit_model.UnitInfoData,
    preview_time: int,
    now: int,
):
    if first.unit_id == second.unit_id:
        q = sqlalchemy.select(unit.AccessorySpecial.accessory_id).where(unit.AccessorySpecial.unit_id == first.unit_id)
        special = await context.db.unit.scalar(q)
        if special is not None:
            return special

    q = sqlalchemy.select(unit.AccessoryLotteryCost)
    costs = (await context.db.unit.scalars(q)).all()
    score = 0
    for card in (first, second):
        values = {1: card.unit_rarity_id, 2: card.level, 3: card.unit_skill_level}
        for cost in costs:
            value = values.get(cost.status_type)
            if value is not None and cost.from_value <= value <= cost.to_value:
                score += cost.cost_value

    q = (
        sqlalchemy.select(unit.AccessoryLotteryList)
        .join(
            unit.AccessoryLotteryGroup,
            unit.AccessoryLotteryGroup.accessory_lottery_group_id
            == unit.AccessoryLotteryList.accessory_lottery_group_id,
        )
        .where(unit.AccessoryLotteryGroup.from_cost <= score, unit.AccessoryLotteryGroup.to_cost >= score)
    )
    entries = await context.db.unit.scalars(q)

    ids: list[int] = []
    weights: list[int] = []
    for entry in entries:
        start = util.datetime_to_timestamp(entry.start_date) if entry.start_date else None
        end = util.datetime_to_timestamp(entry.end_date) if entry.end_date else None
        # With only an end date, the client treats the end as exclusive.
        if end is not None and start is None:
            end -= 1

        active = (start is None or start <= now) and (end is None or now <= end)
        previewed = (start is None or start <= preview_time) and (end is None or preview_time <= end)
        if active != previewed:
            return None

        if active:
            ids.append(entry.accessory_id)
            weights.append(entry.weight)
    if not ids:
        raise ValueError("empty accessory lottery pool")

    return util.SYSRAND.choices(ids, weights=weights, k=1)[0]


async def grant_accessories(context: idol.BasicSchoolIdolContext, user: main.User, accessory_id: int, amount: int):
    info = await get_accessory_info(context, accessory_id)
    settings = await get_accessory_setting(context)
    if info is None or amount < 1:
        raise ValueError("invalid accessory grant")

    q = sqlalchemy.select(sqlalchemy.func.count(main.Accessory.id)).where(main.Accessory.user_id == user.id)
    if info.is_material:
        q = q.where(main.Accessory.accessory_id == accessory_id)
        capacity = settings.owning_material_capacity
    else:
        materials = await context.db.unit.scalars(
            sqlalchemy.select(unit.Accessory.accessory_id).where(unit.Accessory.is_material != 0)
        )
        q = q.where(main.Accessory.accessory_id.not_in(materials.all()))
        capacity = settings.owning_capacity

    owned = await context.db.main.scalar(q) or 0
    if owned + amount > capacity:
        return list[main.Accessory]()

    rows = [main.Accessory(user_id=user.id, accessory_id=accessory_id) for _ in range(amount)]
    context.db.main.add_all(rows)
    await context.db.main.flush()
    return rows


async def get_accessories(context: idol.BasicSchoolIdolContext, /, user: main.User):
    q = sqlalchemy.select(main.Accessory).where(main.Accessory.user_id == user.id)
    result = await context.db.main.execute(q)
    accessories_all = list(result.scalars())
    accessory_ids = set(acc.accessory_id for acc in accessories_all)
    acc_is_material = await is_material_accessories(context, *accessory_ids)

    for i in accessories_all:
        if not acc_is_material.get(i.accessory_id, False):
            yield i


async def get_accessory(context: idol.BasicSchoolIdolContext, /, accessory_owning_user_id: int):
    return await context.db.main.get(main.Accessory, accessory_owning_user_id)


async def get_worn_accessory(context: idol.BasicSchoolIdolContext, /, unit_owning_user_id: int):
    query = sqlalchemy.select(main.Accessory).where(main.Accessory.equipping_unit_owning_user_id == unit_owning_user_id)
    return await context.db.main.scalar(query)


async def get_worn_accessory_stats(context: idol.BasicSchoolIdolContext, player_units: list[main.Unit]):
    query = sqlalchemy.select(main.Accessory).where(
        main.Accessory.equipping_unit_owning_user_id.in_(card.id for card in player_units)
    )
    accessories = {
        accessory.equipping_unit_owning_user_id: accessory for accessory in await context.db.main.scalars(query)
    }
    result: list[tuple[int, int, int]] = []
    for card in player_units:
        accessory = accessories.get(card.id)
        if accessory is None or accessory.user_id != card.user_id:
            result.append((0, 0, 0))
            continue
        info = await get_accessory_info(context, accessory.accessory_id)
        if info is None or info.is_material:
            result.append((0, 0, 0))
            continue
        level, _ = await get_accessory_level(context, accessory.accessory_id, accessory.exp, accessory.rank_up_count)
        level_info = await context.db.unit.get(unit.AccessoryLevel, (accessory.accessory_id, level))
        if level_info is None:
            raise ValueError("missing equipped accessory level")
        result.append(
            (
                (info.smile_max or 0) - (level_info.smile_diff or 0),
                (info.pure_max or 0) - (level_info.pure_diff or 0),
                (info.cool_max or 0) - (level_info.cool_diff or 0),
            )
        )
    return result


def set_accessory_wearer(accessory: main.Accessory, wearer: main.Unit | None):
    accessory.equipping_unit_owning_user_id = wearer.id if wearer is not None else None


async def can_wear_accessory(context: idol.BasicSchoolIdolContext, /, accessory: main.Accessory, wearer: main.Unit):
    info = await get_accessory_info(context, accessory.accessory_id)
    if info is None or info.is_material:
        return False

    special = await context.db.unit.get(unit.AccessorySpecial, accessory.accessory_id)
    if special is None or special.unit_id == wearer.unit_id:
        return True

    level, _ = await get_accessory_level(context, accessory.accessory_id, accessory.exp, accessory.rank_up_count)
    if level != info.max_level:
        return False

    original_unit = await get_unit_info(context, special.unit_id)
    target_unit = await get_unit_info(context, wearer.unit_id)
    return (
        original_unit is not None and target_unit is not None and original_unit.unit_type_id == target_unit.unit_type_id
    )


async def get_accessory_level(
    context: idol.BasicSchoolIdolContext, accessory_id: int, exp: int, rank_up_count: int = 0
):
    accessory = await get_accessory_info(context, accessory_id)
    if accessory is None:
        raise ValueError("invalid accessory_id")
    if accessory.default_max_level is None or accessory.max_level is None:
        raise ValueError("missing accessory level caps")

    max_level = min(accessory.default_max_level + rank_up_count, accessory.max_level)
    query = sqlalchemy.select(sqlalchemy.func.max(unit.AccessoryLevel.level)).where(
        unit.AccessoryLevel.accessory_id == accessory_id,
        unit.AccessoryLevel.level < max_level,
        unit.AccessoryLevel.next_exp > 0,
        unit.AccessoryLevel.next_exp <= exp,
    )
    result = await context.db.unit.execute(query)
    return (result.scalar() or 0) + 1, max_level


async def get_accessory_materials_count(context: idol.BasicSchoolIdolContext, /, user: main.User):
    q = (
        sqlalchemy.select(main.Accessory.accessory_id, sqlalchemy.func.count(main.Accessory.id))
        .where(main.Accessory.user_id == user.id)
        .group_by(main.Accessory.accessory_id)
    )
    result = await context.db.main.execute(q)
    accessory_counts = {k: v for k, v in result.all()}

    is_acc_material_list = await is_material_accessories(context, *accessory_counts.keys())
    for accid, is_material in is_acc_material_list.items():
        if accid in accessory_counts and not is_material:
            del accessory_counts[accid]

    return accessory_counts


async def get_accessory_material_object(
    context: idol.BasicSchoolIdolContext, /, user: main.User, accessory_id: int, count: int = 1
) -> list[main.Accessory]:
    if count <= 0:
        raise ValueError("invalid material count")
    if not await is_material_accessory(context, accessory_id):
        return []

    q = (
        sqlalchemy.select(main.Accessory)
        .where(main.Accessory.user_id == user.id, main.Accessory.accessory_id == accessory_id)
        .order_by(main.Accessory.id)
        .limit(count)
    )
    result = await context.db.main.execute(q)
    return list(result.scalars())


async def get_accessory_merge_value(
    context: idol.BasicSchoolIdolContext,
    base: main.Accessory,
    accessory: main.Accessory,
    rank_up: bool,
) -> tuple[int, int]:
    accessory_id = accessory.accessory_id
    info = await get_accessory_info(context, accessory_id)
    if info is None or info.is_material:
        raise ValueError("invalid merge input type")

    if rank_up and accessory_id != base.accessory_id:
        raise ValueError("rank-up requires a copy of the base accessory")

    level, _ = await get_accessory_level(context, accessory_id, accessory.exp, accessory.rank_up_count)
    level_info = await context.db.unit.get(unit.AccessoryLevel, (accessory_id, level))
    if level_info is None:
        raise ValueError("missing merge input level")
    return level_info.merge_cost, 1 if rank_up else level_info.grant_exp


async def get_accessory_material_merge_value(
    context: idol.BasicSchoolIdolContext,
    base: main.Accessory,
    accessory_id: int,
    amount: int,
    rank_up: bool,
) -> tuple[int, int]:
    info = await get_accessory_info(context, accessory_id)
    if info is None or not info.is_material:
        raise ValueError("invalid merge input type")
    if info.effect_type != (2 if rank_up else 1):
        raise ValueError("material does not match merge type")

    level_info = await context.db.unit.get(unit.AccessoryLevel, (accessory_id, 1))
    if level_info is None:
        raise ValueError("missing merge input level")

    cost = level_info.merge_cost * amount
    if not rank_up:
        return cost, level_info.grant_exp * amount

    base_info = await get_accessory_info(context, base.accessory_id)
    if base_info is None:
        raise ValueError("missing base accessory info")
    requirement = await context.db.unit.get(unit.AccessoryLevelLimitOver, (base_info.rarity, info.rarity))
    if requirement is None or requirement.amount <= 0 or amount % requirement.amount:
        raise ValueError("invalid rank-up material amount")
    return cost, amount // requirement.amount


async def merge_accessory(
    context: idol.BasicSchoolIdolContext,
    base: main.Accessory,
    consumed: collections.abc.Sequence[main.Accessory],
    rank_up: bool,
    gain: int,
):
    info = await get_accessory_info(context, base.accessory_id)
    if info is None or info.is_material or info.default_max_level is None or info.max_level is None:
        raise ValueError("invalid base accessory")
    if not consumed or gain <= 0:
        raise ValueError("no merge gain")

    if rank_up:
        max_rank = info.max_level - info.default_max_level
        if base.rank_up_count >= max_rank:
            raise ValueError("accessory is already at maximum rank")
        base.rank_up_count = min(base.rank_up_count + gain, max_rank)
    else:
        level, max_level = await get_accessory_level(context, base.accessory_id, base.exp, base.rank_up_count)
        if level >= max_level:
            raise ValueError("accessory is already at its level cap")
        cap = await context.db.unit.get(unit.AccessoryLevel, (base.accessory_id, max_level - 1))
        if cap is None or cap.next_exp <= base.exp:
            raise ValueError("invalid accessory EXP cap")
        base.exp = min(base.exp + gain, cap.next_exp)

    for accessory in consumed:
        await context.db.main.delete(accessory)


async def sell_accessory(context: idol.BasicSchoolIdolContext, /, accessory: main.Accessory) -> int:
    level = 1
    if not await is_material_accessory(context, accessory.accessory_id):
        level, _ = await get_accessory_level(context, accessory.accessory_id, accessory.exp, accessory.rank_up_count)

    level_info = await context.db.unit.get(unit.AccessoryLevel, (accessory.accessory_id, level))
    if level_info is None:
        raise ValueError("missing accessory sale price")

    await context.db.main.delete(accessory)
    await context.db.main.flush()
    return level_info.sale_price


async def unit_accessory_info_from_accessory(context: idol.BasicSchoolIdolContext, accessory: main.Accessory):
    level, max_level = await get_accessory_level(
        context, accessory.accessory_id, accessory.exp, accessory.rank_up_count
    )
    return unit_model.UnitAccessoryInfo(
        accessory_owning_user_id=accessory.id,
        accessory_id=accessory.accessory_id,
        level=level,
        max_level=max_level,
        exp=accessory.exp,
        rank_up_count=accessory.rank_up_count,
        favorite_flag=accessory.favorite_flag,
    )
