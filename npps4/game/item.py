import pydantic

from .. import idol
from ..db import item as item_db
from ..system import common
from ..system import item
from ..system import user

from typing import Annotated, Any


def empty_list_is_empty_dict(value: Any):
    if isinstance(value, list) and len(value) == 0:
        return {}
    return value


class ItemListReinforceInfoUnitReinforceItem(pydantic.BaseModel):
    unit_reinforce_item_id: int
    reinforce_type: int
    addition_value: int
    target_unit_ids: list[int]


class ItemListReinforceInfo(pydantic.BaseModel):
    event_id: int
    item_list: list[ItemListReinforceInfoUnitReinforceItem]
    available_unit_list: list[dict]  # Additionally has mark_id (int) and sub_evaluation (int)


class ItemListResponse(pydantic.BaseModel):
    general_item_list: list[item.GeneralItemCount]
    buff_item_list: list[common.ItemCount]
    reinforce_item_list: list[common.ItemCount]
    reinforce_info: Annotated[dict[str, ItemListReinforceInfo], pydantic.BeforeValidator(empty_list_is_empty_dict)] = (
        pydantic.Field(default_factory=dict)
    )


class ItemExchangeRequest(pydantic.BaseModel):
    before_item_id: int
    exchange_count: int = pydantic.Field(gt=0)


class ItemExchangeResponse(user.UserDiffMixin):
    pass


@idol.register("item", "list")
async def item_list(context: idol.SchoolIdolUserParams) -> ItemListResponse:
    current_user = await user.get_current(context=context)
    general_item_list, buff_item_list, reinforce_item_list = await item.get_item_list(context, current_user)
    return ItemListResponse(
        general_item_list=await item.get_general_item_details(context, general_item_list),
        buff_item_list=buff_item_list,
        reinforce_item_list=reinforce_item_list,
    )


@idol.register("item", "exchange")
async def item_exchange(context: idol.SchoolIdolUserParams, request: ItemExchangeRequest) -> ItemExchangeResponse:
    current_user = await user.get_current(context)

    exchange = await context.db.item.get(item_db.ItemExchange, request.before_item_id)
    if exchange is None:
        raise idol.error.by_code(idol.error.ERROR_CODE_GAME_LOGIC_ERROR)

    balance = await item.get_item_count(context, current_user, request.before_item_id)
    if balance < exchange.amount * request.exchange_count:
        raise idol.error.by_code(idol.error.ERROR_CODE_GAME_LOGIC_ERROR)

    if current_user.game_coin < exchange.game_coin_amount * request.exchange_count:
        raise idol.error.by_code(idol.error.ERROR_CODE_NOT_ENOUGH_GAME_COIN)

    before_user_info = await user.get_user_info(context, current_user)
    await item.exchange_item(context, current_user, request.before_item_id, request.exchange_count)
    return ItemExchangeResponse(
        before_user_info=before_user_info, after_user_info=await user.get_user_info(context, current_user)
    )
