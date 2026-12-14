import npps4.script_dummy  # isort:skip

import sqlalchemy

import npps4.db.main
import npps4.const
import npps4.idol
import npps4.system.achievement
import npps4.system.advanced
import npps4.system.user

revision = "11_museum_achievement_fix"
prev_revision = "10_unequip_waiting_room_accessories"


async def main(context: npps4.idol.BasicSchoolIdolContext):
    FIXES_ACHIEVEMENT_IDS = [
        50000005,
        *range(50000009, 50000013),
        *range(50010010, 50010190),
        *range(50010191, 50010271),
        *range(50020053, 50020149),
        *range(50030002, 50030016),
        *range(50040001, 50040037),
        *range(50040038, 50040055),
        *range(50040056, 50040489),
        *range(50040561, 50040867),
        *range(50050005, 50050007),
        *range(50050013, 50050111),
    ]
    q = sqlalchemy.select(npps4.db.main.Achievement).where(
        npps4.db.main.Achievement.achievement_id.in_(FIXES_ACHIEVEMENT_IDS),
        npps4.db.main.Achievement.is_accomplished == True,
        npps4.db.main.Achievement.is_reward_claimed == True,
    )

    async for ach in (await context.db.main.stream(q)).scalars():
        user = await npps4.system.user.get(context, ach.user_id)
        if user is None:
            continue

        rewards = await npps4.system.achievement.get_achievement_rewards(context, ach)
        for reward in rewards:
            if reward.add_type == npps4.const.ADD_TYPE.LOVECA and reward.item_id == 4:
                if reward.amount == 1:
                    continue
                reward = reward.model_copy()
                reward.amount -= 1

            result = await npps4.system.advanced.add_item(context, user, reward)
            print(
                f"Give reward ({reward.add_type.value}, {reward.item_id})x{reward.amount} to user {user.id} by ach {ach.achievement_id}",
                "successful" if result.success else "unsuccessful",
            )
