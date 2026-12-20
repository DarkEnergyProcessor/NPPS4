import pydantic

from .. import idol
from .. import util


class AdChangeAdRequest(pydantic.BaseModel):
    status: bool


class AdChangeAdResponse(pydantic.BaseModel):
    ad_status: bool


@idol.register("ad", "changeAd")
async def ad_adchange(context: idol.SchoolIdolUserParams, request: AdChangeAdRequest) -> AdChangeAdResponse:
    # TODO
    util.stub("ad", "changeAd", AdChangeAdRequest)
    return AdChangeAdResponse(ad_status=False)
