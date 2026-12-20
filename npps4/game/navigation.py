import pydantic

from .. import idol
from .. import util


class NavigationSpecialCutInData(pydantic.BaseModel):
    navi_special_cutin_id: int
    unit_type_id: int
    unit_navi_asset_id: int
    is_strict: bool
    start_date: str
    end_date: str
    rate: float


class NavigationSpecialCutInResponse(pydantic.BaseModel):
    special_cutin_list: list[NavigationSpecialCutInData]


@idol.register("navigation", "specialCutin")
async def navigation_specialcutin(context: idol.SchoolIdolUserParams) -> NavigationSpecialCutInResponse:
    # TODO
    util.stub("navigation", "specialCutin")
    return NavigationSpecialCutInResponse(special_cutin_list=[])
