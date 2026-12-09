import pydantic

from . import models
from .. import const
from .. import idol
from .. import util
from ..db import main
from ..system import common
from ..system import greet
from ..system import reward
from ..system import unit
from ..system import user

from typing import Any


class NoticeMarquee(pydantic.BaseModel):
    # https://github.com/DarkEnergyProcessor/NPPS/blob/v3.1.x/modules/notice/noticeMarquee.php
    marquee_id: int
    text: str
    text_color: int
    display_place: int
    start_date: str
    end_date: str


class NoticeMarqueeResponse(pydantic.BaseModel):
    item_count: int
    marquee_list: list[NoticeMarquee]


class NoticeFriendVarietyRequest(pydantic.BaseModel):
    filter_id: int
    readed: bool
    page: int


class NoticeFriendVariety(pydantic.BaseModel):
    notice_id: int
    new_flag: bool
    reference_table: int
    filter_id: const.NOTICE_FILTER_ID
    notice_template_id: int
    message: str
    readed: bool
    insert_date: str
    affector: Any | None  # This is FriendSearchResponse


class NoticeFriendVarietyResponse(common.TimestampMixin):
    item_count: int
    notice_list: list[NoticeFriendVariety]


class NoticeFriendGreetingRequest(pydantic.BaseModel):
    next_id: int


class GreetingUser(pydantic.BaseModel):
    user_data: models.UserData
    center_unit_info: common.CenterUnitInfo
    setting_award_id: int


class GreetingNotice(pydantic.BaseModel):
    notice_id: int
    message: str
    list_message: str
    reference_table: int = 6
    readed: bool = False
    reply_flag: bool = False
    insert_date: str | None = None


class ReceivedGreetingNotice(GreetingNotice):
    new_flag: bool = True
    affector: GreetingUser


class SentGreetingNotice(GreetingNotice):
    receiver: GreetingUser


class NoticeFriendGreetingResponse(common.TimestampMixin):
    present_cnt: int
    next_id: int
    notice_list: list[ReceivedGreetingNotice]


class NoticeUserGreetingHistoryRequest(pydantic.BaseModel):
    is_previous: bool
    notice_id: int | None = None


class NoticeUserGreetingHistoryResponse(common.TimestampMixin):
    present_cnt: int
    item_count: int
    has_next: bool
    notice_list: list[SentGreetingNotice]


@idol.register("notice", "noticeMarquee")
async def notice_noticemarquee(context: idol.SchoolIdolUserParams) -> NoticeMarqueeResponse:
    # TODO
    util.stub("notice", "noticeMarquee", context.raw_request_data)
    return NoticeMarqueeResponse(item_count=0, marquee_list=[])


@idol.register("notice", "noticeFriendVariety")
async def notice_noticefriendvariety(
    context: idol.SchoolIdolUserParams, request: NoticeFriendVarietyRequest
) -> NoticeFriendVarietyResponse:
    # TODO
    util.stub("notice", "noticeFriendVariety", request)
    return NoticeFriendVarietyResponse(item_count=0, notice_list=[])


async def _greeting_user(context: idol.SchoolIdolUserParams, player: main.User) -> GreetingUser:
    center = await unit.get_unit(context, player.center_unit_owning_user_id)
    data, stats = await unit.get_unit_data_full_info(context, center)
    return GreetingUser(
        user_data=models.UserData(user_id=player.id, name=player.name, level=player.level),
        setting_award_id=player.active_award,
        center_unit_info=common.CenterUnitInfo(
            unit_id=center.unit_id,
            level=data.level,
            love=center.love,
            rank=center.rank,
            display_rank=center.display_rank,
            costume=data.costume if player.costume_status else None,
            smile=stats.smile,
            cute=stats.pure,
            cool=stats.cool,
            is_love_max=data.is_love_max,
            is_rank_max=data.is_rank_max,
            is_level_max=data.is_level_max,
            unit_skill_exp=center.skill_exp,
            removable_skill_ids=await unit.get_unit_removable_skills(context, center),
            unit_removable_skill_capacity=center.unit_removable_skill_capacity,
        ),
    )


@idol.register("notice", "noticeFriendGreeting")
async def notice_noticefriendgreeting(
    context: idol.SchoolIdolUserParams, request: NoticeFriendGreetingRequest
) -> NoticeFriendGreetingResponse:
    current_user = await user.get_current(context)
    rows, next_id = await greet.inbox(context, current_user, request.next_id)
    notices = []
    profiles: dict[int, GreetingUser] = {}
    for row, player, was_read in rows:
        if player.id not in profiles:
            profiles[player.id] = await _greeting_user(context, player)

        message = row.message or ""
        notices.append(
            ReceivedGreetingNotice(
                notice_id=row.id,
                message=message,
                list_message=message[:62],
                readed=was_read,
                reply_flag=row.replied,
                insert_date=util.timestamp_to_datetime(row.insert_date),
                affector=profiles[player.id],
            )
        )
    return NoticeFriendGreetingResponse(
        next_id=next_id,
        notice_list=notices,
        present_cnt=await reward.count_presentbox(context, current_user),
    )


@idol.register("notice", "noticeUserGreetingHistory")
async def notice_noticeusergreetinghistory(
    context: idol.SchoolIdolUserParams, request: NoticeUserGreetingHistoryRequest
) -> NoticeUserGreetingHistoryResponse:
    current_user = await user.get_current(context)
    rows, has_next, total = await greet.sent(context, current_user, request.notice_id, request.is_previous)
    notices = []
    profiles: dict[int, GreetingUser] = {}
    for row, player in rows:
        if player.id not in profiles:
            profiles[player.id] = await _greeting_user(context, player)

        message = row.message or ""
        notices.append(
            SentGreetingNotice(
                notice_id=row.id,
                message=message,
                list_message=message[:62],
                readed=True,
                reply_flag=row.replied,
                insert_date=util.timestamp_to_datetime(row.insert_date),
                receiver=profiles[player.id],
            )
        )
    return NoticeUserGreetingHistoryResponse(
        has_next=has_next,
        item_count=total,
        notice_list=notices,
        present_cnt=await reward.count_presentbox(context, current_user),
    )
