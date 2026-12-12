import pydantic

from .. import idol
from ..db import main
from ..system import achievement
from ..system import advanced
from ..system import common
from ..system import reward
from ..system import unit
from ..system import unit_model
from ..system import user

ACHIEVEMENT_PAGE_SIZE = 50


class AchievementCategoryPage(pydantic.BaseModel):
    filter_category_id: int
    achievement_list: list[achievement.AchievementData]
    count: int
    is_last: bool


class AchievementListResponse(pydantic.RootModel[list[AchievementCategoryPage]]):
    pass


class AchievementPagingRequest(pydantic.BaseModel):
    filter_category_id: int
    from_count: int = pydantic.Field(ge=0)


class AchievementPagingAccomplishedResponse(pydantic.RootModel[list[achievement.AchievementData]]):
    pass


class AchievementRewardOpenRequest(pydantic.BaseModel):
    accomplish_id: int


class AchievementRewardOpenResponse(
    achievement.AchievementMixin, common.TimestampMixin, user.UserDiffMixin, unit_model.SupporterListInfoResponse
):
    reward_item_list: list[pydantic.SerializeAsAny[common.AnyItem]]
    unit_support_list: list[unit_model.SupporterInfoResponse]
    present_cnt: int


class AchievementRewardOpenAllResponse(AchievementRewardOpenResponse):
    is_last: bool
    opened_num: int


async def _achievement_category_page(
    context: idol.SchoolIdolUserParams,
    current_user: main.User,
    filter_category_id: int,
    offset: int,
    *,
    accomplished: bool,
) -> AchievementCategoryPage:
    rows, total = await achievement.get_achievement_page(
        context, current_user, filter_category_id, offset, ACHIEVEMENT_PAGE_SIZE, accomplished=accomplished
    )
    rewards = [await achievement.get_achievement_rewards(context, ach) for ach in rows]
    if accomplished:
        rewards = await advanced.fixup_achievement_reward(context, current_user, rewards)
    entries = await achievement.to_game_representation(context, rows, rewards)
    next_offset = offset + len(entries)
    return AchievementCategoryPage(
        filter_category_id=filter_category_id,
        achievement_list=entries,
        # The unaccomplished loader feeds count back as from_count. The history view uses the total.
        count=total if accomplished else min(next_offset, total),
        is_last=not entries or next_offset >= total,
    )


async def _initial_achievement_list(context: idol.SchoolIdolUserParams, *, accomplished: bool):
    current_user = await user.get_current(context)
    return AchievementListResponse(
        [
            await _achievement_category_page(context, current_user, category_id, 0, accomplished=accomplished)
            for category_id in await achievement.get_achievement_filter_ids(context)
        ]
    )


@idol.register("achievement", "unaccomplishList")
async def achievement_unaccomplishlist(context: idol.SchoolIdolUserParams) -> AchievementListResponse:
    return await _initial_achievement_list(context, accomplished=False)


@idol.register("achievement", "initialAccomplishedList")
async def achievement_initialaccomplishlist(context: idol.SchoolIdolUserParams) -> AchievementListResponse:
    return await _initial_achievement_list(context, accomplished=True)


@idol.register("achievement", "pagingUnaccomplishList")
async def achievement_paging_unaccomplish_list(
    context: idol.SchoolIdolUserParams, request: AchievementPagingRequest
) -> AchievementCategoryPage:
    current_user = await user.get_current(context)
    return await _achievement_category_page(
        context, current_user, request.filter_category_id, request.from_count, accomplished=False
    )


@idol.register("achievement", "pagingAccomplishedList")
async def achievement_paging_accomplished_list(
    context: idol.SchoolIdolUserParams, request: AchievementPagingRequest
) -> AchievementPagingAccomplishedResponse:
    current_user = await user.get_current(context)
    page = await _achievement_category_page(
        context, current_user, request.filter_category_id, request.from_count, accomplished=True
    )
    return AchievementPagingAccomplishedResponse(page.achievement_list)


@idol.register("achievement", "rewardOpen")
async def achievement_rewardopen(
    context: idol.SchoolIdolUserParams, request: AchievementRewardOpenRequest
) -> AchievementRewardOpenResponse:
    current_user = await user.get_current(context)
    achievement_id = int(request.accomplish_id)
    ach = await achievement.get_achievement(context, current_user, achievement_id)
    if not ach.is_accomplished or ach.is_reward_claimed:
        raise idol.error.IdolError(detail=f"achievement reward is not claimable for id {achievement_id}")

    ach_info = await achievement.get_achievement_info(context, ach.achievement_id)
    rewards = await achievement.get_achievement_rewards(context, ach)
    new_rewards = await advanced.fixup_achievement_reward(context, current_user, [rewards])
    rewards = new_rewards[0]

    before_user = await user.get_user_info(context, current_user)

    for reward_item in rewards:
        success = await advanced.add_item(context, current_user, reward_item)
        if not bool(success):
            reward_item.reward_box_flag = True
            fallback_name = f"Achievement #{ach.achievement_id}"
            await reward.add_item(
                context,
                current_user,
                reward_item,
                ach_info.title or fallback_name,
                ach_info.title_en or ach_info.title or fallback_name,
            )

    # Mark claimed
    await achievement.mark_achievement_reward_claimed(context, ach)
    await context.db.main.flush()
    achievement_count = await achievement.get_achievement_count(context, current_user, False)

    return AchievementRewardOpenResponse(
        accomplished_achievement_list=[],
        unaccomplished_achievement_cnt=achievement_count,
        added_achievement_list=[],
        new_achievement_cnt=0,
        before_user_info=before_user,
        after_user_info=await user.get_user_info(context, current_user),
        reward_item_list=rewards,
        unit_support_list=await unit.get_unit_support_list_response(context, current_user),
        present_cnt=await reward.count_presentbox(context, current_user),
    )


@idol.register("achievement", "rewardOpenAll")
async def achievement_rewardopenall(context: idol.SchoolIdolUserParams) -> AchievementRewardOpenAllResponse:
    current_user = await user.get_current(context)
    achievements = await achievement.get_unclaimed_achievements(context, current_user, True)
    opened_count = 0
    reward_item_list: list[common.AnyItem] = []
    before_user = await user.get_user_info(context, current_user)

    for ach in achievements:
        ach_info = await achievement.get_achievement_info(context, ach.achievement_id)
        rewards = await achievement.get_achievement_rewards(context, ach)
        new_rewards = await advanced.fixup_achievement_reward(context, current_user, [rewards])

        for reward_item in new_rewards[0]:
            success = await advanced.add_item(context, current_user, reward_item)
            if not bool(success):
                reward_item.reward_box_flag = True
                fallback_name = f"Achievement #{ach.achievement_id}"
                await reward.add_item(
                    context,
                    current_user,
                    reward_item,
                    ach_info.title or fallback_name,
                    ach_info.title_en or ach_info.title or fallback_name,
                )
            reward_item_list.append(reward_item)

        await achievement.mark_achievement_reward_claimed(context, ach)
        opened_count = opened_count + 1

    achievement_count = await achievement.get_achievement_count(context, current_user, False)
    return AchievementRewardOpenAllResponse(
        accomplished_achievement_list=[],
        unaccomplished_achievement_cnt=achievement_count,
        added_achievement_list=[],
        new_achievement_cnt=0,
        before_user_info=before_user,
        after_user_info=await user.get_user_info(context, current_user),
        reward_item_list=reward_item_list,
        unit_support_list=await unit.get_unit_support_list_response(context, current_user),
        present_cnt=await reward.count_presentbox(context, current_user),
        is_last=True,
        opened_num=opened_count,
    )
