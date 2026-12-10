import pydantic

from .. import idol
from .. import util

from typing import Literal


class LimitedEffortBox(pydantic.BaseModel):
    limited_effort_event_id: int
    live_effort_point_box_spec_id: int
    capacity: int


class SelectLimitedBoxRequest(pydantic.BaseModel):
    no_agree: Literal[0, 1]  # 0 accepts the offer, 1 declines it.


# @idol.register("effortPoint", "selectLimitedBox")
async def effort_point_select_limited_box(context: idol.SchoolIdolUserParams, request: SelectLimitedBoxRequest) -> None:
    util.stub("effortPoint", "selectLimitedBox", context.raw_request_data)
