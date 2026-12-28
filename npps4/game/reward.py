import enum

import pydantic

from .. import const
from .. import idol
from .. import util
from ..db import main
from ..system import achievement
from ..system import album
from ..system import ad_model
from ..system import advanced
from ..system import class_system as class_system_module
from ..system import common
from ..system import exchange
from ..system import item_model
from ..system import museum
from ..system import reward
from ..system import unit
from ..system import unit_model
from ..system import user

from typing import Any


class IncentiveItem(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(extra="allow")

    incentive_id: int
    incentive_item_id: int
    add_type: const.ADD_TYPE
    amount: int
    item_category_id: int
    incentive_message: str
    insert_date: str
    remaining_time: str
    item_option: str | None = None  # FIXME: What is this?

    @staticmethod
    async def from_incentive(context: idol.BasicSchoolIdolContext, i: main.Incentive, /):
        obj = IncentiveItem(
            incentive_id=i.id,
            incentive_item_id=i.item_id,
            add_type=i.add_type,
            amount=i.amount,
            item_category_id=0,
            incentive_message=i.get_message(context.lang),
            insert_date=util.timestamp_to_datetime(i.insert_date),
            remaining_time="Forever" if i.expire_date == 0 else util.timestamp_to_datetime(i.expire_date),
        )
        # Add extra fields
        if obj.add_type == const.ADD_TYPE.UNIT:
            extra_data = unit_model.UnitExtraData.EMPTY
            if i.extra_data is not None:
                try:
                    extra_data = unit_model.UnitExtraData.model_validate_json(i.extra_data)
                except ValueError:
                    pass
            unit_item = await unit.create_unit_item(context, i.item_id, i.amount, extra_data)
            if isinstance(unit_item, unit_model.CostumeItem):
                return CostumeIncentiveItem(
                    incentive_id=obj.incentive_id,
                    incentive_item_id=obj.incentive_item_id,
                    add_type=obj.add_type,
                    amount=obj.amount,
                    item_category_id=obj.item_category_id,
                    incentive_message=obj.incentive_message,
                    insert_date=obj.insert_date,
                    remaining_time=obj.remaining_time,
                    item_id=unit_item.item_id,
                    attribute=unit_item.attribute,
                    unit_rarity_id=unit_item.unit_rarity_id,
                    is_signed=unit_item.is_signed,
                    is_rank_max=unit_item.is_rank_max,
                )
            unit.populate_unit_item_to_other(unit_item, obj)
        return obj


class CostumeIncentiveItem(IncentiveItem, unit_model.CostumeItem):
    pass


class RewardOrder(enum.IntFlag):
    ORDER_ASCENDING = enum.auto()
    BY_EXPIRE_DATE = enum.auto()


class RewardListResponse(pydantic.BaseModel):
    item_count: int
    limit: int = 20
    order: RewardOrder
    items: list[pydantic.SerializeAsAny[IncentiveItem]]
    ad_info: ad_model.AdInfo


class RewardListRequest(reward.FilterConfig):
    order: RewardOrder
    offset: int = 0


class RewardOpenRequest(pydantic.BaseModel):
    incentive_id: int


class RewardIncentiveItem(item_model.Item, RewardOpenRequest):
    model_config = pydantic.ConfigDict(extra="allow")


class RewardOpenResponse(achievement.AchievementMixin, user.UserDiffMixin, unit_model.SupporterListInfoResponse):
    opened_num: int
    success: list[pydantic.SerializeAsAny[RewardIncentiveItem]]
    class_system: class_system_module.ClassSystemData = pydantic.Field(
        default_factory=class_system_module.ClassSystemData
    )  # TODO
    present_cnt: int


class RewardOpenAllResponse(
    achievement.AchievementMixin, common.TimestampMixin, user.UserDiffMixin, unit_model.SupporterListInfoResponse
):
    reward_num: int
    opened_num: int
    total_num: int
    order: int
    upper_limit: bool
    reward_item_list: list[pydantic.SerializeAsAny[RewardIncentiveItem]]
    class_system: class_system_module.ClassSystemData = pydantic.Field(
        default_factory=class_system_module.ClassSystemData
    )  # TODO
    new_achievement_cnt: int
    museum_info: museum.MuseumInfoData
    present_cnt: int


class RewardHistoryRequest(reward.FilterConfig):
    incentive_history_id: Any | None = None


class RewardHistoryResponse(pydantic.BaseModel):
    item_count: int
    limit: int = 20
    history: list[IncentiveItem]
    ad_info: ad_model.AdInfo


class RewardSellUnitRequest(pydantic.BaseModel):
    rarity_list: list[int]


class RewardSellUnitResponse(user.UserDiffMixin):
    total: int
    """Amount of G"""
    reward_box_flag: bool
    get_exchange_point_list: list[exchange.ExchangePointInfo]


@idol.register("reward", "rewardList")
async def reward_rewardlist(context: idol.SchoolIdolUserParams, request: RewardListRequest) -> RewardListResponse:
    current_user = await user.get_current(context)
    incentive = await reward.get_presentbox(
        context,
        current_user,
        request,
        request.offset,
        20,
        RewardOrder.ORDER_ASCENDING in request.order,
        RewardOrder.BY_EXPIRE_DATE in request.order,
    )
    incentive_total_count = await reward.count_presentbox(context, current_user, request)

    return RewardListResponse(
        item_count=incentive_total_count,
        order=request.order,
        items=[await IncentiveItem.from_incentive(context, i) for i in incentive],
        ad_info=ad_model.AdInfo(),
    )


@idol.register("reward", "open")
async def reward_open(context: idol.SchoolIdolUserParams, request: RewardOpenRequest) -> RewardOpenResponse:
    # https://github.com/Salaron/alay/blob/master/src/modules/api/reward/open.ts
    current_user = await user.get_current(context)
    incentive = await reward.get_incentive(context, current_user, request.incentive_id)
    if incentive is None:
        raise idol.error.by_code(idol.error.ERROR_CODE_INCENTIVE_NONE)

    before_user = await user.get_user_info(context, current_user)
    item_data = await reward.resolve_incentive(context, current_user, incentive)
    add_result = await advanced.add_item(context, current_user, item_data)
    success = bool(add_result)

    album_trigger = []
    achievement_update = []
    if success:
        await reward.remove_incentive(context, incentive)
        if item_data.add_type == const.ADD_TYPE.UNIT and len(album_trigger) == 0:
            album_trigger.append(achievement.AchievementUpdateNewUnit())
            album_trigger.append(achievement.AchievementUpdateUnitRankUp(unit_ids=[]))

        if item_data.add_type == const.ADD_TYPE.PLAYER_EXP:
            achievement_update.append(achievement.AchievementUpdateLevelUp(rank=current_user.level))

        achievement_update.append(
            achievement.AchievementUpdateItemCollect(
                add_type=item_data.add_type, item_id=item_data.item_id, amount=item_data.amount
            )
        )
    else:
        raise idol.error.by_code(idol.error.ERROR_CODE_LIMIT_OVER)

    achievement_list = await achievement.check(context, current_user, *album_trigger, *achievement_update)

    # Give achievement rewards
    accomplished_rewards = [
        await achievement.get_achievement_rewards(context, ach) for ach in achievement_list.accomplished
    ]
    unaccomplished_rewards = [await achievement.get_achievement_rewards(context, ach) for ach in achievement_list.new]
    accomplished_rewards = await advanced.fixup_achievement_reward(context, current_user, accomplished_rewards)
    unaccomplished_rewards = await advanced.fixup_achievement_reward(context, current_user, unaccomplished_rewards)
    await achievement.process_achievement_reward(
        context, current_user, achievement_list.accomplished, accomplished_rewards
    )

    return RewardOpenResponse(
        unit_support_list=await unit.get_unit_support_list_response(context, current_user),
        before_user_info=before_user,
        after_user_info=await user.get_user_info(context, current_user),
        accomplished_achievement_list=await achievement.to_game_representation(
            context, achievement_list.accomplished, accomplished_rewards
        ),
        unaccomplished_achievement_cnt=await achievement.get_achievement_count(context, current_user, False),
        added_achievement_list=await achievement.to_game_representation(
            context, achievement_list.new, unaccomplished_rewards
        ),
        new_achievement_cnt=len(achievement_list.new),
        opened_num=success,
        success=(
            [RewardIncentiveItem.model_validate({"incentive_id": request.incentive_id} | item_data.model_dump())]
            if success
            else []
        ),
        present_cnt=await reward.count_presentbox(context, current_user),
    )


@idol.register("reward", "openAll")
async def reward_openall(context: idol.SchoolIdolUserParams, request: RewardListRequest) -> RewardOpenAllResponse:
    current_user = await user.get_current(context)
    before_user = await user.get_user_info(context, current_user)
    total_presentbox = await reward.count_presentbox(context, current_user, request)
    incentives = await reward.get_presentbox(
        context,
        current_user,
        request,
        0,
        1000,
        RewardOrder.ORDER_ASCENDING in request.order,
        RewardOrder.BY_EXPIRE_DATE in request.order,
    )
    reward_item_list: list[RewardIncentiveItem] = []
    opened_incentives: list[main.Incentive] = []
    need_check_unit_ach = False
    received_player_exp = False
    achievement_update = []
    collected_items: set[tuple[const.ADD_TYPE, int]] = set()

    for incentive in incentives:
        item_data = await reward.resolve_incentive(context, current_user, incentive)
        add_result = await advanced.add_item(context, current_user, item_data)
        success = bool(add_result)

        if success:
            reward_item_list.append(
                RewardIncentiveItem.model_validate(item_data.model_dump() | {"incentive_id": incentive.id})
            )
            opened_incentives.append(incentive)
            if item_data.add_type == const.ADD_TYPE.UNIT:
                need_check_unit_ach = True
            if item_data.add_type == const.ADD_TYPE.PLAYER_EXP:
                received_player_exp = True

            # Scenario unlocks are counted one by one, the rest only needs to be checked once per item.
            collected_item = (item_data.add_type, item_data.item_id)
            if item_data.add_type == const.ADD_TYPE.SCENARIO or collected_item not in collected_items:
                collected_items.add(collected_item)
                achievement_update.append(
                    achievement.AchievementUpdateItemCollect(
                        add_type=item_data.add_type, item_id=item_data.item_id, amount=item_data.amount
                    )
                )

    await reward.remove_incentives(context, opened_incentives)

    if need_check_unit_ach:
        achievement_update.append(achievement.AchievementUpdateNewUnit())
        achievement_update.append(achievement.AchievementUpdateUnitRankUp(unit_ids=[]))

    if received_player_exp:
        achievement_update.append(achievement.AchievementUpdateLevelUp(rank=current_user.level))

    achievement_list = await achievement.check(context, current_user, *achievement_update)

    # Give achievement rewards
    accomplished_rewards = [
        await achievement.get_achievement_rewards(context, ach) for ach in achievement_list.accomplished
    ]
    unaccomplished_rewards = [await achievement.get_achievement_rewards(context, ach) for ach in achievement_list.new]
    accomplished_rewards = await advanced.fixup_achievement_reward(context, current_user, accomplished_rewards)
    unaccomplished_rewards = await advanced.fixup_achievement_reward(context, current_user, unaccomplished_rewards)
    await achievement.process_achievement_reward(
        context, current_user, achievement_list.accomplished, accomplished_rewards
    )

    opened = len(reward_item_list)

    return RewardOpenAllResponse(
        unit_support_list=await unit.get_unit_support_list_response(context, current_user),
        accomplished_achievement_list=await achievement.to_game_representation(
            context, achievement_list.accomplished, accomplished_rewards
        ),
        unaccomplished_achievement_cnt=await achievement.get_achievement_count(context, current_user, False),
        added_achievement_list=await achievement.to_game_representation(
            context, achievement_list.new, unaccomplished_rewards
        ),
        new_achievement_cnt=len(achievement_list.new),
        reward_num=total_presentbox,
        opened_num=opened,
        total_num=total_presentbox,
        order=request.order,
        upper_limit=False,
        reward_item_list=reward_item_list,
        before_user_info=before_user,
        after_user_info=await user.get_user_info(context, current_user),
        museum_info=await museum.get_museum_info_data(context, current_user),
        present_cnt=await reward.count_presentbox(context, current_user),
    )


@idol.register("reward", "rewardHistory")
async def reward_rewardhistory(
    context: idol.SchoolIdolUserParams, request: RewardHistoryRequest
) -> RewardHistoryResponse:
    # TODO
    util.stub("reward", "rewardHistory", request)
    return RewardHistoryResponse(item_count=0, history=[], ad_info=ad_model.AdInfo())


@idol.register("reward", "sellUnit")
async def reward_sellunit(context: idol.SchoolIdolUserParams, request: RewardSellUnitRequest) -> RewardSellUnitResponse:
    rarity_ids = set(request.rarity_list)
    if not rarity_ids or not rarity_ids <= {1, 2, 3, 5}:
        raise idol.error.by_code(idol.error.ERROR_CODE_UNIT_NOT_DISPOSE)

    current_user = await user.get_current(context)
    before_user = await user.get_user_info(context, current_user)
    sale = await reward.sell_presentbox_units(context, current_user, rarity_ids)
    if sale is None:
        raise idol.error.by_code(idol.error.ERROR_CODE_NO_UNIT_IS_SELLABLE)

    total, reward_box_flag, exchange_points = sale
    return RewardSellUnitResponse(
        before_user_info=before_user,
        after_user_info=await user.get_user_info(context, current_user),
        total=total,
        reward_box_flag=reward_box_flag,
        get_exchange_point_list=exchange_points,
    )
