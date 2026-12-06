import pydantic

from . import friend
from .. import const
from .. import idol
from .. import util
from ..system import common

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
    user_data: friend.FriendListFriendUserData
    center_unit_info: friend.FriendListCenterUnitInfo


class GreetingNotice(pydantic.BaseModel):
    notice_id: int
    message: str
    readed: bool = False
    reply_flag: bool = False
    insert_date: str | None = None


class ReceivedGreetingNotice(GreetingNotice):
    affector: GreetingUser


class SentGreetingNotice(GreetingNotice):
    receiver: GreetingUser


class NoticeFriendGreetingResponse(common.TimestampMixin):
    next_id: int
    notice_list: list[ReceivedGreetingNotice]


class NoticeUserGreetingHistoryRequest(pydantic.BaseModel):
    is_previous: bool
    notice_id: int | None = None


class NoticeUserGreetingHistoryResponse(common.TimestampMixin):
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


@idol.register("notice", "noticeFriendGreeting")
async def notice_noticefriendgreeting(
    context: idol.SchoolIdolUserParams, request: NoticeFriendGreetingRequest
) -> NoticeFriendGreetingResponse:
    # TODO
    util.stub("notice", "noticeFriendGreeting", request)
    return NoticeFriendGreetingResponse(next_id=0, notice_list=[])


@idol.register("notice", "noticeUserGreetingHistory")
async def notice_noticeusergreetinghistory(
    context: idol.SchoolIdolUserParams, request: NoticeUserGreetingHistoryRequest
) -> NoticeUserGreetingHistoryResponse:
    # TODO
    util.stub("notice", "noticeUserGreetingHistory", request)
    return NoticeUserGreetingHistoryResponse(has_next=False, notice_list=[])
