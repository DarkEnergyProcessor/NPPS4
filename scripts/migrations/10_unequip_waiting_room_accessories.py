import npps4.script_dummy  # isort:skip

import sqlalchemy

import npps4.db.main
import npps4.idol
import npps4.system.unit

revision = "10_unequip_waiting_room_accessories"
prev_revision = "9_achievement_fix_2"


async def main(context: npps4.idol.BasicSchoolIdolContext):
    query = (
        sqlalchemy.select(npps4.db.main.Accessory)
        .join(npps4.db.main.Unit, npps4.db.main.Accessory.equipping_unit_owning_user_id == npps4.db.main.Unit.id)
        .where(npps4.db.main.Unit.active == False)
    )

    async for accessory in (await context.db.main.stream(query)).scalars():
        npps4.system.unit.set_accessory_wearer(accessory, None)
