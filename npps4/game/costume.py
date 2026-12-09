import pydantic

from .. import idol
from ..system import costume
from ..system import unit
from ..system import unit_model
from ..system import user


class CostumeListResponse(pydantic.BaseModel):
    costume_list: list[unit_model.CostumeInfo]


class CostumeUnitRequest(pydantic.BaseModel):
    unit_owning_user_id: int


class DressUpRequest(CostumeUnitRequest):
    unit_id: int | None = None
    is_rank_max: bool | None = None
    is_signed: bool | None = None


class CostumeStatusRequest(pydantic.BaseModel):
    status: bool


@idol.register("costume", "costumeList")
async def costume_costumelist(context: idol.SchoolIdolUserParams) -> CostumeListResponse:
    current_user = await user.get_current(context)
    return CostumeListResponse(costume_list=await costume.get_all(context, current_user))


@idol.register("costume", "makeCostume", batchable=False)
async def costume_makecostume(context: idol.SchoolIdolUserParams, request: CostumeUnitRequest) -> CostumeListResponse:
    current_user = await user.get_current(context)
    unit_data = await unit.get_unit(context, request.unit_owning_user_id)
    unit.validate_unit(current_user, unit_data)

    added = await unit.register_costume(context, current_user, unit_data)
    if added is None:
        raise idol.error.by_code(idol.error.ERROR_CODE_GAME_LOGIC_ERROR)

    return CostumeListResponse(costume_list=added)


@idol.register("costume", "dressUp", batchable=False)
async def costume_dressup(context: idol.SchoolIdolUserParams, request: DressUpRequest) -> None:
    current_user = await user.get_current(context)
    unit_data = await unit.get_unit(context, request.unit_owning_user_id)
    unit.validate_unit(current_user, unit_data)

    if request.unit_id is None and request.is_signed is None and request.is_rank_max is None:
        variant = None
    elif request.unit_id is not None and request.is_signed is not None and request.is_rank_max is not None:
        variant = unit_model.CostumeInfo(
            unit_id=request.unit_id, is_signed=request.is_signed, is_rank_max=request.is_rank_max
        )
    else:
        raise idol.error.by_code(idol.error.ERROR_CODE_GAME_LOGIC_ERROR)

    if not await costume.equip(context, current_user, unit_data, variant):
        raise idol.error.by_code(idol.error.ERROR_CODE_GAME_LOGIC_ERROR)


@idol.register("costume", "costumeStatus", batchable=False)
async def costume_costumestatus(context: idol.SchoolIdolUserParams, request: CostumeStatusRequest) -> None:
    current_user = await user.get_current(context)
    current_user.costume_status = request.status
