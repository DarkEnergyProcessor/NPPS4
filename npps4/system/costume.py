import collections.abc
import itertools

import sqlalchemy

from . import unit_model
from .. import idol
from ..db import main
from ..db import unit


def to_info(entry: main.Costume):
    return unit_model.CostumeInfo(unit_id=entry.unit_id, is_rank_max=entry.is_rank_max, is_signed=entry.is_signed)


async def get_all(context: idol.BasicSchoolIdolContext, owner: main.User):
    q = sqlalchemy.select(main.Costume).where(main.Costume.user_id == owner.id).order_by(main.Costume.id)
    return [to_info(entry) for entry in await context.db.main.scalars(q)]


async def get_equipped(context: idol.BasicSchoolIdolContext, card: main.Unit):
    if card.costume_id is None:
        return None
    entry = await context.db.main.get(main.Costume, card.costume_id)
    return to_info(entry) if entry is not None and entry.user_id == card.user_id else None


async def get_equipped_for_units(context: idol.BasicSchoolIdolContext, units: collections.abc.Sequence[main.Unit]):
    costume_ids = {card.costume_id for card in units if card.costume_id is not None}
    entries: dict[int, main.Costume] = {}
    for batch in itertools.batched(costume_ids, 500):
        query = sqlalchemy.select(main.Costume).where(main.Costume.id.in_(batch))
        entries.update((entry.id, entry) for entry in await context.db.main.scalars(query))

    equipped: dict[int, unit_model.CostumeInfo] = {}
    for unit_data in units:
        if unit_data.costume_id is None:
            continue

        entry = entries.get(unit_data.costume_id)
        if entry is not None and entry.user_id == unit_data.user_id:
            equipped[unit_data.id] = to_info(entry)

    return equipped


async def find(context: idol.BasicSchoolIdolContext, owner: main.User, variant: unit_model.CostumeInfo):
    q = sqlalchemy.select(main.Costume).where(
        main.Costume.user_id == owner.id,
        main.Costume.unit_id == variant.unit_id,
        main.Costume.is_rank_max == variant.is_rank_max,
        main.Costume.is_signed == variant.is_signed,
    )
    return await context.db.main.scalar(q)


async def unlock(context: idol.BasicSchoolIdolContext, owner: main.User, variant: unit_model.CostumeInfo):
    if await find(context, owner, variant) is not None:
        return False
    context.db.main.add(
        main.Costume(
            user_id=owner.id, unit_id=variant.unit_id, is_rank_max=variant.is_rank_max, is_signed=variant.is_signed
        )
    )
    await context.db.main.flush()
    return True


async def equip(
    context: idol.BasicSchoolIdolContext, owner: main.User, card: main.Unit, variant: unit_model.CostumeInfo | None
):
    if card.user_id != owner.id or not card.active:
        return False
    if variant is None:
        card.costume_id = None
        return True

    entry = await find(context, owner, variant)
    base = await context.db.unit.get(unit.Unit, card.unit_id)
    art = await context.db.unit.get(unit.Unit, variant.unit_id)
    if entry is None or base is None or art is None or base.unit_type_id != art.unit_type_id:
        return False
    q = sqlalchemy.select(main.Unit.id).where(main.Unit.costume_id == entry.id, main.Unit.id != card.id)
    if await context.db.main.scalar(q) is not None:
        return False
    card.costume_id = entry.id
    return True
