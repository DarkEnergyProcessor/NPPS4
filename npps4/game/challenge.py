import pydantic

from .. import idol
from .. import idoltype
from .. import util

from typing import Annotated


class ChallengeInfoDataBaseInfo(pydantic.BaseModel):
    event_id: int
    max_round: int
    event_point: int
    asset_bgm_id: int
    total_event_point: int


class ChallengeInfoDataStatus(pydantic.BaseModel):
    should_retire: bool
    should_proceed: bool
    should_finalize: bool


class ChallengeInfoResponse(pydantic.BaseModel):
    base_info: Annotated[ChallengeInfoDataBaseInfo | None, idoltype.ExcludeIfNone] = None
    challenge_status: Annotated[ChallengeInfoDataStatus | None, idoltype.ExcludeIfNone] = None


@idol.register("challenge", "challengeInfo")
async def challenge_challengeinfo(context: idol.SchoolIdolUserParams) -> ChallengeInfoResponse:
    # TODO
    util.stub("challenge", "challengeInfo")
    return ChallengeInfoResponse()
