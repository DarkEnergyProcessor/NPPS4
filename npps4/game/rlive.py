import pydantic

from . import live
from .. import idol
from .. import idoltype
from .. import util
from ..system import advanced
from ..system import common
from ..system import live_model


class RLiveLotRequest(pydantic.BaseModel):
    difficulty: int
    attribute: int
    lp_factor: int


class RLiveLotResponse(common.TimestampMixin):
    party_list: list[advanced.PartyInfo]
    live_info: live_model.LiveInfo
    token: str


class RLivePlayRequest(pydantic.BaseModel):
    token: str
    party_user_id: int
    unit_deck_id: int
    lp_factor: int


@idol.register("rlive", "lot")
async def rlive_lot(context: idol.SchoolIdolUserParams, request: RLiveLotRequest) -> RLiveLotResponse:
    util.stub("rlive", "lot", request)
    raise idol.error.by_code(idol.error.ERROR_CODE_LIB_ERROR)


@idol.register("rlive", "play", xmc_verify=idoltype.XMCVerifyMode.CROSS)
async def rlive_play(context: idol.SchoolIdolUserParams, request: RLivePlayRequest) -> live.LivePlayResponse:
    util.stub("rlive", "play", request)
    raise idol.error.by_code(idol.error.ERROR_CODE_LIB_ERROR)
