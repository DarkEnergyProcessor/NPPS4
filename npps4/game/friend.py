import pydantic

from . import models
from .. import const
from .. import idol
from ..db import main
from ..system import common
from ..system import friend
from ..system import unit
from ..system import unit_model
from ..system import user

from typing import Literal


class FriendUserIdRequest(pydantic.BaseModel):
    user_id: int


class FriendRequestResponse(common.TimestampMixin):
    is_friend: bool


class FriendResponseRequest(FriendUserIdRequest):
    user_id: int
    status: Literal[0, 2]
    """0 = decline, 2  = accept"""


class FriendListRequest(pydantic.BaseModel):
    type: friend.FriendQueryType
    sort: friend.FriendSortBy
    page: int


class FriendListFriendUserData(models.UserData):
    comment: str
    elapsed_time_from_login: str
    elapsed_time_from_applied: str


class FriendListCenterUnitInfo(common.CenterUnitInfo):
    max_level: int


class FriendListFriend(pydantic.BaseModel):
    is_new: bool = False
    user_data: FriendListFriendUserData
    center_unit_info: FriendListCenterUnitInfo
    setting_award_id: int


class NewFriend(pydantic.BaseModel):
    user_id: int


class FriendListResponse(common.TimestampMixin):
    item_count: int
    friend_list: list[FriendListFriend]
    new_friend_list: list[NewFriend]


class FriendSearchRequest(pydantic.BaseModel):
    invite_code: str


class FriendSearchUserInfo(pydantic.BaseModel):
    user_id: int
    name: str
    level: int
    cost_max: int
    unit_max: int
    energy_max: int
    friend_max: int
    unit_cnt: int
    elapsed_time_from_login: str
    comment: str


class FriendSearchUnitInfo(unit_model.UnitInfoData):
    attribute: int
    smile: int
    cute: int
    cool: int
    setting_award_id: int
    removable_skill_ids: list[int]


class FriendSearchResponse(common.TimestampMixin):
    user_info: FriendSearchUserInfo
    center_unit_info: FriendSearchUnitInfo
    setting_award_id: int
    is_alliance: bool
    friend_status: const.FRIEND_STATUS


@idol.register("friend", "list")
async def friend_list(context: idol.SchoolIdolUserParams, request: FriendListRequest) -> FriendListResponse:
    current_user = await user.get_current(context)

    count, friends = await friend.get_friends(
        context, current_user, filter_type=request.type, sort_type=request.sort, page=request.page, prune_new_list=True
    )

    new_friend_list: list[NewFriend] = []
    friend_list: list[FriendListFriend] = []
    if not friends:
        return FriendListResponse(item_count=count, friend_list=[], new_friend_list=[])

    partners, skills = await unit.get_partners_and_skills(context, (player for player, _ in friends))
    await unit.preload_unit_info(context, partners.values())
    for u, new in friends:
        center = partners.get(u.center_unit_owning_user_id)
        if center is None:
            raise idol.error.by_code(idol.error.ERROR_CODE_UNIT_NOT_EXIST)

        data, stats = await unit.get_unit_data_full_info(context, center)
        friend_list.append(
            FriendListFriend(
                is_new=new,
                user_data=FriendListFriendUserData(
                    user_id=u.id,
                    name=u.name,
                    level=u.level,
                    comment=u.bio,
                    elapsed_time_from_login="unknown",
                    elapsed_time_from_applied="",
                ),
                center_unit_info=FriendListCenterUnitInfo(
                    unit_id=center.unit_id,
                    level=data.level,
                    max_level=data.max_level,
                    love=center.love,
                    rank=center.rank,
                    display_rank=center.display_rank,
                    costume=data.costume if u.costume_status else None,
                    smile=stats.smile,
                    cute=stats.pure,
                    cool=stats.cool,
                    is_love_max=data.is_love_max,
                    is_rank_max=data.is_rank_max,
                    is_level_max=data.is_level_max,
                    unit_skill_exp=center.skill_exp,
                    removable_skill_ids=skills.get(center.id, []),
                    unit_removable_skill_capacity=center.unit_removable_skill_capacity,
                ),
                setting_award_id=u.active_award,
            )
        )
        if new:
            new_friend_list.append(NewFriend(user_id=u.id))

    return FriendListResponse(item_count=count, friend_list=friend_list, new_friend_list=new_friend_list)


@idol.register("friend", "search")
async def friend_search(context: idol.SchoolIdolUserParams, request: FriendSearchRequest) -> FriendSearchResponse:
    current_user = await user.get_current(context)
    target_user = await user.find_by_invite_code(context, request.invite_code)
    if target_user is None or target_user.center_unit_owning_user_id == 0:
        raise idol.error.by_code(idol.error.ERROR_CODE_FRIEND_USER_NOT_EXISTS)

    unit_data = await unit.get_unit(context, target_user.center_unit_owning_user_id)
    unit_info = await unit.get_unit_info(context, unit_data.unit_id)
    assert unit_info is not None
    unit_data_full_info, unit_stats = await unit.get_unit_data_full_info(context, unit_data)

    friend_status = await friend.status(context, current_user, target_user)
    return FriendSearchResponse(
        user_info=FriendSearchUserInfo(
            user_id=target_user.id,
            name=target_user.name,
            level=target_user.level,
            cost_max=100,  # Seems to be dummy
            unit_max=target_user.unit_max,
            energy_max=target_user.energy_max,
            friend_max=target_user.friend_max,
            unit_cnt=await unit.count_units(context, target_user, True),
            elapsed_time_from_login="unknown",
            comment=target_user.bio,
        ),
        center_unit_info=FriendSearchUnitInfo(
            unit_owning_user_id=unit_data_full_info.unit_owning_user_id,
            unit_id=unit_data_full_info.unit_id,
            unit_rarity_id=unit_data_full_info.unit_rarity_id,
            exp=unit_data_full_info.exp,
            next_exp=unit_data_full_info.next_exp,
            level=unit_data_full_info.level,
            level_limit_id=unit_data_full_info.level_limit_id,
            max_level=unit_data_full_info.max_level,
            rank=unit_data_full_info.rank,
            max_rank=unit_data_full_info.max_rank,
            love=unit_data_full_info.love,
            max_love=unit_data_full_info.max_love,
            unit_skill_level=unit_data_full_info.unit_skill_level,
            max_hp=unit_data_full_info.max_hp,
            favorite_flag=unit_data_full_info.favorite_flag,
            display_rank=unit_data_full_info.display_rank,
            unit_skill_exp=unit_data_full_info.unit_skill_exp,
            unit_removable_skill_capacity=unit_data_full_info.unit_removable_skill_capacity,
            is_removable_skill_capacity_max=unit_data_full_info.is_removable_skill_capacity_max,
            is_love_max=unit_data_full_info.is_love_max,
            is_level_max=unit_data_full_info.is_level_max,
            is_rank_max=unit_data_full_info.is_rank_max,
            is_signed=unit_data_full_info.is_signed,
            costume=unit_data_full_info.costume if target_user.costume_status else None,
            is_skill_level_max=unit_data_full_info.is_skill_level_max,
            attribute=unit_info.attribute_id,
            smile=unit_stats.smile,
            cute=unit_stats.pure,
            cool=unit_stats.cool,
            setting_award_id=target_user.active_award,
            removable_skill_ids=await unit.get_unit_removable_skills(context, unit_data),
        ),
        setting_award_id=target_user.active_award,
        is_alliance=friend_status == const.FRIEND_STATUS.FRIEND,
        friend_status=friend_status,
    )


async def _check_friend_capacity(context: idol.SchoolIdolUserParams, current_user: main.User, target_user: main.User):
    for player, error_code in (
        (current_user, idol.error.ERROR_CODE_FRIEND_COUNT_OVER_LIMIT),
        (target_user, idol.error.ERROR_CODE_FRIEND_COUNT_OVER_LIMIT_OF_APPLICANT),
    ):
        if await friend.count_friends(context, player) >= player.friend_max:
            raise idol.error.by_code(error_code)


@idol.register("friend", "expel")
async def friend_expel(context: idol.SchoolIdolUserParams, request: FriendUserIdRequest) -> common.TimestampMixin:
    current_user = await user.get_current(context)
    target_user = await user.get(context, request.user_id)
    if target_user is None:
        raise idol.error.by_code(idol.error.ERROR_CODE_FRIEND_USER_NOT_EXISTS)

    if (
        current_user.id == target_user.id
        or await friend.status(context, current_user, target_user) != const.FRIEND_STATUS.FRIEND
    ):
        raise idol.error.by_code(idol.error.ERROR_CODE_FRIEND_SPECIFIED_USER_IS_NOT_A_FRIEND)

    await friend.unfriend(context, current_user, target_user)
    return common.TimestampMixin()


@idol.register("friend", "request")
async def friend_request(context: idol.SchoolIdolUserParams, request: FriendUserIdRequest) -> FriendRequestResponse:
    current_user = await user.get_current(context)
    target_user = await user.get(context, request.user_id)
    if target_user is None:
        raise idol.error.by_code(idol.error.ERROR_CODE_FRIEND_USER_NOT_EXISTS)
    match await friend.status(context, current_user, target_user):
        case const.FRIEND_STATUS.OTHER:
            await _check_friend_capacity(context, current_user, target_user)
            await friend.send_request(context, current_user, target_user)
        case const.FRIEND_STATUS.FRIEND:
            raise idol.error.by_code(idol.error.ERROR_CODE_FRIEND_SPECIFIED_USER_IS_ARLEADY_FRIEND)
        case const.FRIEND_STATUS.APPROVAL_WAIT | const.FRIEND_STATUS.PENDING:
            raise idol.error.by_code(idol.error.ERROR_CODE_FRIEND_ALREADY_REQUESTING_TO_SPECIFIED_USER)
        case _:
            raise ValueError("logic error unreachable enum value")

    return FriendRequestResponse(is_friend=False)


@idol.register("friend", "requestCancel")
async def friend_request_cancel(
    context: idol.SchoolIdolUserParams, request: FriendUserIdRequest
) -> common.TimestampMixin:
    current_user = await user.get_current(context)
    target_user = await user.get(context, request.user_id)
    if target_user is None:
        raise idol.error.by_code(idol.error.ERROR_CODE_FRIEND_USER_NOT_EXISTS)
    match await friend.status(context, current_user, target_user):
        case const.FRIEND_STATUS.PENDING:
            await friend.cancel(context, current_user, target_user)
        case const.FRIEND_STATUS.FRIEND:
            raise idol.error.by_code(idol.error.ERROR_CODE_FRIEND_SPECIFIED_USER_IS_ARLEADY_FRIEND)
        case const.FRIEND_STATUS.APPROVAL_WAIT | const.FRIEND_STATUS.OTHER:
            raise idol.error.by_code(idol.error.ERROR_CODE_FRIEND_NOT_REQUESTING_TO_SPECIFIED_USER)
        case _:
            raise ValueError("logic error unreachable enum value")

    return common.TimestampMixin()


@idol.register("friend", "response")
async def friend_response(context: idol.SchoolIdolUserParams, request: FriendResponseRequest) -> common.TimestampMixin:
    current_user = await user.get_current(context)
    target_user = await user.get(context, request.user_id)
    if target_user is None:
        raise idol.error.by_code(idol.error.ERROR_CODE_FRIEND_USER_NOT_EXISTS)
    match await friend.status(context, current_user, target_user):
        case const.FRIEND_STATUS.FRIEND:
            raise idol.error.by_code(idol.error.ERROR_CODE_FRIEND_SPECIFIED_USER_IS_ARLEADY_FRIEND)
        case const.FRIEND_STATUS.APPROVAL_WAIT:
            if request.status == 2:
                await _check_friend_capacity(context, current_user, target_user)
                await friend.accept(context, current_user, target_user)
            else:
                await friend.cancel(context, target_user, current_user)
        case _:
            raise idol.error.by_code(idol.error.ERROR_CODE_FRIEND_NOT_REQUESTED_FROM_SPECIFIED_USER)

    return common.TimestampMixin()
