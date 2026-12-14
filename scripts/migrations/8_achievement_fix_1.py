import npps4.script_dummy  # isort:skip

import sqlalchemy

import npps4.idol
import npps4.db.main
import npps4.system.achievement
import npps4.system.advanced
import npps4.system.user

revision = "8_achievement_fix_1"
prev_revision = "7_give_loveca_to_cleared_songs"


async def main(context: npps4.idol.BasicSchoolIdolContext):
    FIXES_ACHIEVEMENT_IDS = [503, *range(508, 588, 10)]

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
            result = await npps4.system.advanced.add_item(context, user, reward)
            print(
                f"Give reward ({reward.add_type.value, reward.item_id})x{reward.amount} to user {user.id} by ach {ach.achievement_id}",
                "successful" if result.success else "unsuccessful",
            )
