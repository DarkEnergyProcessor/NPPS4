import math

import pydantic

from .. import const
from .. import idol
from .. import util
from ..db import item as item_db
from ..db import main
from ..db import unit as unit_db
from ..system import achievement
from ..system import advanced
from ..system import album
from ..system import common
from ..system import costume
from ..system import exchange
from ..system import item
from ..system import item_model
from ..system import museum
from ..system import reward
from ..system import unit
from ..system import unit_model
from ..system import user

from typing import Literal


class UnitAccessoryWearingInfo(pydantic.BaseModel):
    accessory_owning_user_id: int
    unit_owning_user_id: int


class UnitAccessoryInfoResponse(pydantic.BaseModel):
    accessory_list: list[unit_model.UnitAccessoryInfo]
    wearing_info: list[UnitAccessoryWearingInfo]
    especial_create_flag: bool  # this seems controlling some accessory behavior


class UnitAccessoryMaterial(pydantic.BaseModel):
    accessory_id: int
    amount: int


class UnitAccessoryMaterialAllResponse(pydantic.BaseModel):
    accessory_material_list: list[UnitAccessoryMaterial]


class UnitAccessoryTabAsset(pydantic.BaseModel):
    unit_type_id: int
    asset_path: str


class UnitAccessoryTab(pydantic.BaseModel):
    tab_name: str
    asset_list: list[UnitAccessoryTabAsset]


class UnitAccessoryTabResponse(pydantic.BaseModel):
    tab_list: list[UnitAccessoryTab]


class UnitCreateAccessoryRequest(pydantic.BaseModel):
    unit_owning_user_ids: list[tuple[int, int]]
    client_timestamp: int


class UnitAccessoryRewardBoxEntry(pydantic.BaseModel):
    accessory_id: int
    reward_box_flag: Literal[True]


class UnitCreateAccessoryResponse(user.UserDiffMixin):
    created_accessory: list[unit_model.UnitAccessoryInfo | UnitAccessoryRewardBoxEntry]
    get_exchange_point_list: list[exchange.ExchangePointInfo]
    unit_removable_skill: unit_model.RemovableSkillOwningInfo


class UnitWearAccessoryRequest(pydantic.BaseModel):
    wear: list[UnitAccessoryWearingInfo]
    remove: list[UnitAccessoryWearingInfo]


class UnitSaleAccessoryRequest(pydantic.BaseModel):
    accessory_owning_user_ids: list[int]
    material_list: list[UnitAccessoryMaterial]


class UnitSaleAccessoryResponse(user.UserDiffMixin):
    reward_box_flag: bool


class UnitMergeAccessoryRequest(pydantic.BaseModel):
    base_accessory_owning_user_id: int
    accessory_owning_user_ids: list[int]
    material_list: list[UnitAccessoryMaterial]
    merge_type: Literal[0, 1]


class UnitMergeAccessoryResponse(user.UserDiffMixin):
    before: unit_model.UnitAccessoryInfo
    after: unit_model.UnitAccessoryInfo


class UnitFavoriteAccessoryRequest(pydantic.BaseModel):
    accessory_owning_user_id: int
    favorite_flag: int


class UnitDeckPositionInfoResponse(pydantic.BaseModel):
    position: int
    unit_owning_user_id: int


class UnitDeckInfo(pydantic.BaseModel):
    unit_deck_id: int
    main_flag: bool
    deck_name: str
    unit_owning_user_ids: list[UnitDeckPositionInfoResponse]


class UnitAllInfoResponse(pydantic.BaseModel):
    active: list[unit_model.UnitInfoData]
    waiting: list[unit_model.UnitInfoData]


class UnitMaxLevelUpRequest(pydantic.BaseModel):
    unit_owning_user_id: int
    item_id: int
    count: int


class UnitMaxLevelUpResponse(pydantic.BaseModel):
    after: unit_model.UnitInfoData


class UnitSetDisplayRankRequest(pydantic.BaseModel):
    unit_owning_user_id: int
    display_rank: int


class UnitDeckNameRequest(pydantic.BaseModel):
    unit_deck_id: int
    deck_name: str


class UnitRemovableSkillRequest(pydantic.BaseModel):
    unit_owning_user_id: int
    unit_removable_skill_id: int


class UnitRemovableSkillEquipmentRequest(pydantic.BaseModel):
    equip: list[UnitRemovableSkillRequest] | None = None
    remove: list[UnitRemovableSkillRequest] | None = None


class UnitWaitOrActivateRequest(pydantic.BaseModel):
    unit_owning_user_ids: list[int]


class UnitWaitResponse(pydantic.BaseModel):
    unit_removable_skill: unit_model.RemovableSkillOwningInfo


class UnitDeckInfoResponse(pydantic.RootModel[list[UnitDeckInfo]]):
    pass


class UnitDeckList(pydantic.BaseModel):
    unit_deck_detail: list[UnitDeckPositionInfoResponse]
    unit_deck_id: int
    main_flag: int
    deck_name: str


class UnitDeckRequest(pydantic.BaseModel):
    unit_deck_list: list[UnitDeckList]


class UnitRankUpRequest(UnitWaitOrActivateRequest):
    base_owning_unit_user_id: int


class UnitRankUpResponse(achievement.AchievementMixin, common.TimestampMixin, user.UserDiffMixin):
    before: unit_model.UnitInfoData
    after: unit_model.UnitInfoData
    use_game_coin: int
    unlocked_subscenario_ids: list[int]
    get_exchange_point_list: list[exchange.ExchangePointInfo]
    unit_removable_skill: unit_model.RemovableSkillOwningInfo
    museum_info: museum.MuseumInfoData
    present_cnt: int


class UnitSaleRequest(pydantic.BaseModel):
    unit_owning_user_id: list[int]
    unit_support_list: list[unit_model.SupporterInfoResponse]


class UnitSaleDetail(pydantic.BaseModel):
    unit_owning_user_id: int
    unit_id: int
    is_signed: bool
    amount: int
    price: int


class UnitSaleResponse(common.TimestampMixin, user.UserDiffMixin):
    total: int
    detail: list[UnitSaleDetail]
    reward_box_flag: bool
    get_exchange_point_list: list[exchange.ExchangePointInfo]
    unit_removable_skill: unit_model.RemovableSkillOwningInfo


class UnitMergeRequest(UnitWaitOrActivateRequest):
    base_owning_unit_user_id: int
    unit_support_list: list[unit_model.SupporterInfoResponse]


class UnitMergeResponse(achievement.AchievementMixin, common.TimestampMixin, user.UserDiffMixin):
    before: unit_model.UnitInfoData
    after: unit_model.UnitInfoData
    use_game_coin: int
    evolution_bonus_type: const.EVOLUTION_BONUS_TYPE
    bonus_value: float
    unlocked_subscenario_ids: list[int] = pydantic.Field(default_factory=list)
    unlocked_multi_unit_scenario_ids: list[int] = pydantic.Field(default_factory=list)  # TODO
    get_exchange_point_list: list[exchange.ExchangePointInfo]
    unit_removable_skill: unit_model.RemovableSkillOwningInfo
    museum_info: museum.MuseumInfoData
    present_cnt: int


class UnitExchangePointRankUpRequest(pydantic.BaseModel):
    base_owning_unit_user_id: int
    exchange_point_id: int


class UnitExchangeRankUpResponse(achievement.AchievementMixin, common.TimestampMixin, user.UserDiffMixin):
    before: unit_model.UnitInfoData
    after: unit_model.UnitInfoData
    after_exchange_point: int
    museum_info: museum.MuseumInfoData
    present_cnt: int


class UnitFavoriteRequest(pydantic.BaseModel):
    unit_owning_user_id: int
    favorite_flag: int


class UnitRemovableSkillSellData(unit_model.EquipRemovableSkillInfoDetail):
    amount: int


class UnitRemovableSkillSellRequest(pydantic.BaseModel):
    selling_list: list[UnitRemovableSkillSellData]


class UnitRemovableSkillSellResponse(user.UserDiffMixin):
    total: int
    reward_box_flag: bool


class UnitRemovableSkillRankUpRequest(pydantic.BaseModel):
    before_unit_removable_skill_id: int
    exchange_count: int = pydantic.Field(gt=0)


class UnitRemovableSkillRankUpResponse(user.UserDiffMixin, unit_model.RemovableSkillOwningInfo):
    pass


@idol.register("unit", "accessoryAll")
async def unit_accessoryall(context: idol.SchoolIdolUserParams) -> UnitAccessoryInfoResponse:
    current_user = await user.get_current(context)
    accessory_list: list[unit_model.UnitAccessoryInfo] = []
    wearing_info: list[UnitAccessoryWearingInfo] = []

    async for acc in unit.get_accessories(context, current_user):
        accessory_list.append(await unit.unit_accessory_info_from_accessory(context, acc))
        if acc.equipping_unit_owning_user_id is not None:
            wearing_info.append(
                UnitAccessoryWearingInfo(
                    accessory_owning_user_id=acc.id, unit_owning_user_id=acc.equipping_unit_owning_user_id
                )
            )
    return UnitAccessoryInfoResponse(
        accessory_list=accessory_list, wearing_info=wearing_info, especial_create_flag=False
    )


@idol.register("unit", "accessoryMaterialAll")
async def unit_accessorymaterialall(context: idol.SchoolIdolUserParams) -> UnitAccessoryMaterialAllResponse:
    current_user = await user.get_current(context)
    return UnitAccessoryMaterialAllResponse(
        accessory_material_list=[
            UnitAccessoryMaterial(accessory_id=k, amount=v)
            for k, v in (await unit.get_accessory_materials_count(context, current_user)).items()
        ]
    )


@idol.register("unit", "accessoryTab")
async def unit_accessorytab(context: idol.SchoolIdolUserParams) -> UnitAccessoryTabResponse:
    util.stub("unit", "accessoryTab")
    tabs = (
        ("μ’s", range(1, 10), range(1, 10)),
        ("Aqours", range(101, 110), range(10, 19)),
        ("Nijigasaki", (201, 202, 203, 204, 205, 206, 207, 208, 209, 212, 213, 214), range(24, 36)),
        ("Liella!", range(301, 310), (19, 20, 21, 22, 23, 36, 37, 38, 39)),
    )
    return UnitAccessoryTabResponse(
        tab_list=[
            UnitAccessoryTab(
                tab_name=name,
                asset_list=[
                    UnitAccessoryTabAsset(
                        unit_type_id=unit_type_id, asset_path=f"assets/image/accessory/list/list_{asset_id}.png"
                    )
                    for unit_type_id, asset_id in zip(unit_type_ids, asset_ids, strict=True)
                ],
            )
            for name, unit_type_ids, asset_ids in tabs
        ]
    )


@idol.register("unit", "createAccessory", batchable=False)
async def unit_createaccessory(
    context: idol.SchoolIdolUserParams, request: UnitCreateAccessoryRequest
) -> UnitCreateAccessoryResponse:
    current_user = await user.get_current(context)
    before_user_info = await user.get_user_info(context, current_user)

    pairs = request.unit_owning_user_ids
    owning_ids = {owning_id for pair in pairs for owning_id in pair}
    if not pairs or len(owning_ids) != 2 * len(pairs):
        raise idol.error.by_code(idol.error.ERROR_CODE_GAME_LOGIC_ERROR)

    now = util.time()
    total_cost = 0
    consumed: list[main.Unit] = []
    results: list[int] = []
    for pair in pairs:
        cards: list[unit_model.UnitInfoData] = []
        for owning_id in pair:
            card = await unit.get_unit(context, owning_id)
            unit.validate_unit(current_user, card)

            if not card.active:
                raise idol.error.by_code(idol.error.ERROR_CODE_UNIT_NOT_DISPOSE)
            if card.favorite_flag:
                raise idol.error.by_code(idol.error.ERROR_CODE_IGNORE_FAVORITE_FLAG)

            info, stats = await unit.get_unit_data_full_info(context, card)
            total_cost += stats.merge_cost
            cards.append(info)
            consumed.append(card)

        accessory_id = await unit.draw_accessory(context, cards[0], cards[1], request.client_timestamp, now)
        if accessory_id is None:
            raise idol.error.by_code(idol.error.ERROR_CODE_ACCESSORY_LOTTERY_LIST_HAS_DIFFERENCE)

        results.append(accessory_id)

    if current_user.game_coin < total_cost:
        raise idol.error.by_code(idol.error.ERROR_CODE_NOT_ENOUGH_GAME_COIN)

    current_user.game_coin -= total_cost
    stickers: dict[int, int] = {}
    for card in consumed:
        if await exchange.should_give_sticker(context, card.unit_id):
            point_id = await unit.get_exchange_point_id_by_unit_id(context, card.unit_id)
            if point_id > 0:
                stickers[point_id] = stickers.get(point_id, 0) + 1
    await unit.remove_unit(context, current_user, *consumed)

    exchange_points: list[exchange.ExchangePointInfo] = []
    for point_id, amount in stickers.items():
        await exchange.add_exchange_point(context, current_user, point_id, amount)
        exchange_points.append(exchange.ExchangePointInfo(rarity=point_id, exchange_point=amount))

    created: list[unit_model.UnitAccessoryInfo | UnitAccessoryRewardBoxEntry] = []
    for accessory_id in results:
        granted = await unit.grant_accessories(context, current_user, accessory_id, 1)
        if granted:
            accessory_info = await unit.unit_accessory_info_from_accessory(context, granted[0])
            accessory_info.reward_box_flag = False
            created.append(accessory_info)
        else:
            gift = item_model.Item(add_type=const.ADD_TYPE.ACCESSORY, item_id=accessory_id)
            await reward.add_item(context, current_user, gift, "アクセサリー作成", "Accessory creation")
            created.append(UnitAccessoryRewardBoxEntry(accessory_id=accessory_id, reward_box_flag=True))

    return UnitCreateAccessoryResponse(
        created_accessory=created,
        get_exchange_point_list=exchange_points,
        unit_removable_skill=await unit.get_removable_skill_info_request(context, current_user),
        before_user_info=before_user_info,
        after_user_info=await user.get_user_info(context, current_user),
    )


@idol.register("unit", "wearAccessory", batchable=False)
async def unit_wearaccessory(context: idol.SchoolIdolUserParams, request: UnitWearAccessoryRequest) -> None:
    current_user = await user.get_current(context)

    for pair in request.remove:
        unit_data = await unit.get_unit(context, pair.unit_owning_user_id)
        unit.validate_unit(current_user, unit_data)
        accessory = await unit.get_accessory(context, pair.accessory_owning_user_id)
        if (
            accessory is None
            or accessory.user_id != current_user.id
            or accessory.equipping_unit_owning_user_id != unit_data.id
        ):
            raise idol.error.by_code(idol.error.ERROR_CODE_GAME_LOGIC_ERROR)

        unit.set_accessory_wearer(accessory, None)

    # Release slots before assigning them again, including when moving or swapping accessories.
    if request.remove:
        await context.db.main.flush()

    for pair in request.wear:
        unit_data = await unit.get_unit(context, pair.unit_owning_user_id)
        unit.validate_unit(current_user, unit_data)
        accessory = await unit.get_accessory(context, pair.accessory_owning_user_id)
        if (
            accessory is None
            or accessory.user_id != current_user.id
            or accessory.equipping_unit_owning_user_id is not None
            or await unit.get_worn_accessory(context, unit_data.id) is not None
            or not await unit.can_wear_accessory(context, accessory, unit_data)
        ):
            raise idol.error.by_code(idol.error.ERROR_CODE_GAME_LOGIC_ERROR)

        unit.set_accessory_wearer(accessory, unit_data)

    if request.wear:
        await context.db.main.flush()


@idol.register("unit", "mergeAccessory", batchable=False)
async def unit_mergeaccessory(
    context: idol.SchoolIdolUserParams, request: UnitMergeAccessoryRequest
) -> UnitMergeAccessoryResponse:
    current_user = await user.get_current(context)
    rank_up = request.merge_type == 1

    base_id = request.base_accessory_owning_user_id
    owning_ids = set(request.accessory_owning_user_ids)
    if base_id in owning_ids:
        raise idol.error.by_code(idol.error.ERROR_CODE_GAME_LOGIC_ERROR)

    material_amounts: dict[int, int] = {}
    for material in request.material_list:
        material_amounts[material.accessory_id] = material_amounts.get(material.accessory_id, 0) + material.amount
    if any(amount < 0 for amount in material_amounts.values()):
        raise idol.error.by_code(idol.error.ERROR_CODE_GAME_LOGIC_ERROR)
    material_amounts = {accessory_id: amount for accessory_id, amount in material_amounts.items() if amount}

    base = await unit.get_accessory(context, base_id)
    if base is None or base.user_id != current_user.id:
        raise idol.error.by_code(idol.error.ERROR_CODE_GAME_LOGIC_ERROR)

    before_user_info = await user.get_user_info(context, current_user)
    consumed: list[main.Accessory] = []
    total_cost = 0
    total_gain = 0

    before = await unit.unit_accessory_info_from_accessory(context, base)
    for owning_id in owning_ids:
        accessory = await unit.get_accessory(context, owning_id)
        if accessory is None or accessory.user_id != current_user.id:
            raise idol.error.by_code(idol.error.ERROR_CODE_GAME_LOGIC_ERROR)
        if accessory.favorite_flag:
            raise idol.error.by_code(idol.error.ERROR_CODE_IGNORE_FAVORITE_FLAG)

        cost, gain = await unit.get_accessory_merge_value(context, base, accessory, rank_up)
        total_cost += cost
        total_gain += gain
        consumed.append(accessory)

    for accessory_id, amount in material_amounts.items():
        materials = await unit.get_accessory_material_object(context, current_user, accessory_id, amount)
        if len(materials) != amount:
            raise idol.error.by_code(idol.error.ERROR_CODE_GAME_LOGIC_ERROR)

        cost, gain = await unit.get_accessory_material_merge_value(context, base, accessory_id, amount, rank_up)
        total_cost += cost
        total_gain += gain
        consumed.extend(materials)

    if current_user.game_coin < total_cost:
        raise idol.error.by_code(idol.error.ERROR_CODE_NOT_ENOUGH_GAME_COIN)

    await unit.merge_accessory(context, base, consumed, rank_up, total_gain)

    current_user.game_coin -= total_cost
    await context.db.main.flush()
    return UnitMergeAccessoryResponse(
        before=before,
        after=await unit.unit_accessory_info_from_accessory(context, base),
        before_user_info=before_user_info,
        after_user_info=await user.get_user_info(context, current_user),
    )


@idol.register("unit", "saleAccessory", batchable=False)
async def unit_saleaccessory(
    context: idol.SchoolIdolUserParams, request: UnitSaleAccessoryRequest
) -> UnitSaleAccessoryResponse:
    current_user = await user.get_current(context)
    owning_ids = set(request.accessory_owning_user_ids)

    materials: dict[int, int] = {}
    for material in request.material_list:
        materials[material.accessory_id] = materials.get(material.accessory_id, 0) + material.amount

    for acc_id in list(materials.keys()):
        if materials[acc_id] == 0:
            del materials[acc_id]
        elif materials[acc_id] < 0:
            raise idol.error.by_code(idol.error.ERROR_CODE_GAME_LOGIC_ERROR)

    total = 0
    # Sell normal accessory
    for owning_id in owning_ids:
        accessory = await unit.get_accessory(context, owning_id)
        if accessory is None or accessory.user_id != current_user.id:
            # Invalid ID given
            raise idol.error.by_code(idol.error.ERROR_CODE_GAME_LOGIC_ERROR)
        if accessory.favorite_flag:
            raise idol.error.by_code(idol.error.ERROR_CODE_IGNORE_FAVORITE_FLAG)

        total += await unit.sell_accessory(context, accessory)

    # Sell materials
    for accessory_id, amount in materials.items():
        accessories = await unit.get_accessory_material_object(context, current_user, accessory_id, amount)
        if len(accessories) != amount:
            # Insufficient or invalid
            raise idol.error.by_code(idol.error.ERROR_CODE_GAME_LOGIC_ERROR)

        for accessory in accessories:
            total += await unit.sell_accessory(context, accessory)

    before_user_info = await user.get_user_info(context, current_user)
    reward_box_flag = not bool(await advanced.add_item(context, current_user, item.game_coin(total)))
    await context.db.main.flush()

    return UnitSaleAccessoryResponse(
        before_user_info=before_user_info,
        after_user_info=await user.get_user_info(context, current_user),
        reward_box_flag=reward_box_flag,
    )


@idol.register("unit", "favoriteAccessory")
async def unit_favoriteaccessory(context: idol.SchoolIdolUserParams, request: UnitFavoriteAccessoryRequest) -> None:
    current_user = await user.get_current(context)
    accessory = await unit.get_accessory(context, request.accessory_owning_user_id)
    if accessory is None or accessory.user_id != current_user.id:
        raise idol.error.by_code(idol.error.ERROR_CODE_GAME_LOGIC_ERROR)

    accessory.favorite_flag = bool(request.favorite_flag)


@idol.register("unit", "deckInfo")
async def unit_deckinfo(context: idol.SchoolIdolUserParams) -> UnitDeckInfoResponse:
    current_user = await user.get_current(context)
    result: list[UnitDeckInfo] = []

    for i, deck_name, unit_ids in await unit.get_all_deck_simple(context, current_user):
        deckpos: list[UnitDeckPositionInfoResponse] = []
        for j, unit_id in enumerate(unit_ids, 1):
            if unit_id > 0:
                deckpos.append(UnitDeckPositionInfoResponse(position=j, unit_owning_user_id=unit_id))

        deckinfo = UnitDeckInfo(
            unit_deck_id=i,
            main_flag=current_user.active_deck_index == i,
            deck_name=deck_name,
            unit_owning_user_ids=deckpos,
        )
        result.append(deckinfo)

    return UnitDeckInfoResponse.model_validate(result)


@idol.register("unit", "removableSkillInfo")
async def unit_removableskillinfo(context: idol.SchoolIdolUserParams) -> unit_model.RemovableSkillInfoResponse:
    current_user = await user.get_current(context)
    return await unit.get_removable_skill_info_request(context, current_user)


@idol.register("unit", "supporterAll")
async def unit_supporterall(context: idol.SchoolIdolUserParams) -> unit_model.SupporterListInfoResponse:
    current_user = await user.get_current(context)
    units = await unit.get_all_supporter_unit(context, current_user)

    return unit_model.SupporterListInfoResponse(
        unit_support_list=[unit_model.SupporterInfoResponse(unit_id=supp[0], amount=supp[1]) for supp in units]
    )


@idol.register("unit", "unitAll")
async def unit_unitall(context: idol.SchoolIdolUserParams) -> UnitAllInfoResponse:
    current_user = await user.get_current(context)

    unit_result: dict[bool, list[unit_model.UnitInfoData]] = {False: [], True: []}

    units = list(await unit.get_all_units(context, current_user))
    equipped_costumes = await costume.get_equipped_for_units(context, units)
    await unit.preload_unit_info(context, units)
    for unit_data in units:
        unit_serialized_data, _ = await unit.get_unit_data_full_info(
            context, unit_data, equipped_costumes=equipped_costumes
        )
        unit_result[unit_data.active].append(unit_serialized_data)

    return UnitAllInfoResponse(active=unit_result[True], waiting=unit_result[False])


@idol.register("unit", "maxLevelUp", batchable=False)
async def unit_maxlevelup(context: idol.SchoolIdolUserParams, request: UnitMaxLevelUpRequest) -> UnitMaxLevelUpResponse:
    current_user = await user.get_current(context)
    if request.count <= 0:
        raise idol.error.by_code(idol.error.ERROR_CODE_GAME_LOGIC_ERROR)

    jewel = await context.db.item.get(item_db.UnitEnhanceItem, request.item_id)
    if jewel is None or jewel.enhance_type != 1 or jewel.enhance_amount <= 0:
        raise idol.error.by_code(idol.error.ERROR_CODE_GAME_LOGIC_ERROR)

    unit_data = await unit.get_unit(context, request.unit_owning_user_id)
    unit.validate_unit(current_user, unit_data)
    if not unit_data.active:
        raise idol.error.by_code(idol.error.ERROR_CODE_UNIT_NOT_EXIST)

    unit_info = await unit.get_unit_info(context, unit_data.unit_id)
    if unit_info is None:
        raise idol.error.by_code(idol.error.ERROR_CODE_UNIT_NOT_EXIST)
    if (jewel.unit_id is not None and jewel.unit_id != unit_info.unit_id) or (
        jewel.rarity is not None and jewel.rarity != unit_info.rarity
    ):
        raise idol.error.by_code(idol.error.ERROR_CODE_GAME_LOGIC_ERROR)

    level_limit = await context.db.unit.get(unit_db.LevelLimit, unit_data.level_limit_id)
    if unit_data.level_limit_id < 1 or level_limit is None:
        raise idol.error.by_code(idol.error.ERROR_CODE_GAME_LOGIC_ERROR)

    new_max_level = unit_data.max_level + request.count * jewel.enhance_amount
    if new_max_level > level_limit.enhanced_max_level:
        raise idol.error.by_code(idol.error.ERROR_CODE_LIMIT_OVER)

    stats = await unit.get_unit_stats_from_unit_data(context, unit.UnitStatsCalculationID.from_unit_data(unit_data))
    if stats.level < 100:
        raise idol.error.by_code(idol.error.ERROR_CODE_GAME_LOGIC_ERROR)

    balance = await item.get_item_data(context, current_user, request.item_id)
    if balance is None or balance.amount < request.count:
        raise idol.error.by_code(idol.error.ERROR_CODE_GAME_LOGIC_ERROR)

    unit_data = await unit.raise_unit_level_cap(
        context, current_user, request.unit_owning_user_id, request.item_id, request.count
    )
    after, _ = await unit.get_unit_data_full_info(context, unit_data)
    return UnitMaxLevelUpResponse(after=after)


@idol.register("unit", "setDisplayRank")
async def unit_setdisplayrank(context: idol.SchoolIdolUserParams, request: UnitSetDisplayRankRequest) -> None:
    current_user = await user.get_current(context)
    target_unit = await unit.get_unit(context, request.unit_owning_user_id)
    if target_unit is None or target_unit.user_id != current_user.id:
        raise idol.error.IdolError(detail="Invalid target unit")

    target_unit.display_rank = request.display_rank


@idol.register("unit", "deckName")
async def unit_deckname(context: idol.SchoolIdolUserParams, request: UnitDeckNameRequest) -> None:
    current_user = await user.get_current(context)
    deck_data = await unit.load_unit_deck(context, current_user, request.unit_deck_id, True)
    await advanced.test_name(context, request.deck_name)

    deck_data[0].name = request.deck_name


@idol.register("unit", "removableSkillEquipment")
async def unit_removableskillequipment(
    context: idol.SchoolIdolUserParams, request: UnitRemovableSkillEquipmentRequest
) -> None:
    current_user = await user.get_current(context)

    # TODO: Optimize
    current_sis_info = await unit.get_removable_skill_info_request(context, current_user)
    unequipped_sis_amount = dict(
        (sis.unit_removable_skill_id, sis.total_amount - sis.equipped_amount) for sis in current_sis_info.owning_info
    )

    # Process "remove" list first
    if request.remove:
        for remove_info in request.remove:
            unit_data = await unit.get_unit(context, remove_info.unit_owning_user_id)
            unit.validate_unit(current_user, unit_data)

            if not await unit.detach_unit_removable_skill(
                context,
                unit_data,
                remove_info.unit_removable_skill_id,
            ):
                raise idol.error.IdolError(detail=f"no such sis {remove_info!r}")
            unequipped_sis_amount[remove_info.unit_removable_skill_id] = (
                unequipped_sis_amount[remove_info.unit_removable_skill_id] + 1
            )

    # Process "equip" list
    if request.equip:
        for equip_info in request.equip:
            if unequipped_sis_amount[equip_info.unit_removable_skill_id] > 0:
                unit_data = await unit.get_unit(context, equip_info.unit_owning_user_id)
                unit.validate_unit(current_user, unit_data)

                if unit_data.active:
                    if not await unit.attach_unit_removable_skill(
                        context,
                        unit_data,
                        equip_info.unit_removable_skill_id,
                    ):
                        raise idol.error.IdolError(detail=f"sis already exist {equip_info!r}")
                    unequipped_sis_amount[equip_info.unit_removable_skill_id] = (
                        unequipped_sis_amount[equip_info.unit_removable_skill_id] - 1
                    )
                else:
                    raise idol.error.IdolError(detail=f"unit is inactive {equip_info.unit_owning_user_id}")
            else:
                raise idol.error.IdolError(detail=f"out of SIS {equip_info.unit_removable_skill_id}")


@idol.register("unit", "wait")
async def unit_wait(context: idol.SchoolIdolUserParams, request: UnitWaitOrActivateRequest) -> UnitWaitResponse:
    current_user = await user.get_current(context)
    waiting_count = await unit.count_units(context, current_user, False)

    if (waiting_count + len(request.unit_owning_user_ids)) > current_user.waiting_unit_max:
        raise idol.error.IdolError(detail="waiting unit out of range")

    for unit_owning_user_id in request.unit_owning_user_ids:
        unit_data = await unit.get_unit(context, unit_owning_user_id)
        unit.validate_unit(current_user, unit_data)

        if unit_data.active:
            unit_sis = await unit.get_unit_removable_skills(context, unit_data)
            for removable_skill_id in unit_sis:
                await unit.detach_unit_removable_skill(context, unit_data, removable_skill_id)

            await unit.detach_from_all_deck(context, current_user, unit_data)

            accessory = await unit.get_worn_accessory(context, unit_data.id)
            if accessory is not None:
                unit.set_accessory_wearer(accessory, None)

            # Move to waiting room
            unit_data.costume_id = None
            unit_data.active = False

    user_sis_info = await unit.get_removable_skill_info_request(context, current_user)
    return UnitWaitResponse(unit_removable_skill=user_sis_info)


@idol.register("unit", "activate")
async def unit_activate(context: idol.SchoolIdolUserParams, request: UnitWaitOrActivateRequest) -> None:
    current_user = await user.get_current(context)
    active_count = await unit.count_units(context, current_user, True)

    if (active_count + len(request.unit_owning_user_ids)) > current_user.unit_max:
        raise idol.error.IdolError(detail="active unit out of range")

    for unit_owning_user_id in request.unit_owning_user_ids:
        unit_data = await unit.get_unit(context, unit_owning_user_id)
        unit.validate_unit(current_user, unit_data)

        # Move to active room
        unit_data.active = True


ALL_DECK_POSITIONS = set(range(1, 10))


@idol.register("unit", "deck")
async def unit_deck(context: idol.SchoolIdolUserParams, request: UnitDeckRequest) -> None:
    current_user = await user.get_current(context)
    clear_deck_ids = set(unit.VALID_DECK_ID)

    # Replace/add deck
    for deck_req_info in request.unit_deck_list:
        await advanced.test_name(context, deck_req_info.deck_name)

        unit_deck, _ = await unit.load_unit_deck(context, current_user, deck_req_info.unit_deck_id, True)
        unit_deck.name = deck_req_info.deck_name

        # Replace decks
        unit_user_ids: list[int] = [0] * 9
        for detail in deck_req_info.unit_deck_detail:
            # Unit sanity check
            unit_data = await unit.get_unit(context, detail.unit_owning_user_id)
            unit.validate_unit(current_user, unit_data)
            unit_user_ids[detail.position - 1] = detail.unit_owning_user_id

        if deck_req_info.main_flag > 0:
            # Perform additional sanity check
            registered_deck_positions: set[int] = set()
            for detail in deck_req_info.unit_deck_detail:
                if detail.unit_owning_user_id > 0:
                    registered_deck_positions.add(detail.position)

            if registered_deck_positions != ALL_DECK_POSITIONS:
                raise idol.error.by_code(idol.error.ERROR_CODE_IGNORE_MAIN_DECK)

            current_user.active_deck_index = deck_req_info.unit_deck_id

        await unit.save_unit_deck(context, current_user, unit_deck, unit_user_ids)
        clear_deck_ids.remove(deck_req_info.unit_deck_id)

    # Clear deck
    for deck_id in clear_deck_ids:
        unit_deck = await unit.load_unit_deck(context, current_user, deck_id, False)
        if unit_deck is not None:
            await unit.save_unit_deck(context, current_user, unit_deck[0], [0] * 9)


@idol.register("unit", "rankUp", batchable=False)
async def unit_rankup(context: idol.SchoolIdolUserParams, request: UnitRankUpRequest) -> UnitRankUpResponse:
    current_user = await user.get_current(context)
    source_unit = await unit.get_unit(context, request.base_owning_unit_user_id)
    unit.validate_unit(current_user, source_unit)

    # Get needed data
    source_unit_info = await unit.get_unit_info(context, source_unit.unit_id)
    assert source_unit_info is not None
    if source_unit_info.disable_rank_up != const.UNIT_CATEGORY.NORMAL:
        raise idol.error.IdolError(detail="cannot idolize this unit")

    source_unit_rarity = await unit.get_unit_rarity(context, source_unit_info.rarity)
    assert source_unit_rarity is not None

    before = await unit.get_unit_data_full_info(context, source_unit)
    before_user = await user.get_user_info(context, current_user)
    use_game_coin = 0

    for unit_owning_user_id in request.unit_owning_user_ids:
        if (
            source_unit.rank >= source_unit_info.rank_max
            and source_unit.unit_removable_skill_capacity >= source_unit_info.max_removable_skill_capacity
        ):
            raise idol.error.IdolError(detail="max SIS reached")

        target_unit = await unit.get_unit(context, unit_owning_user_id)
        if target_unit.id == source_unit.id or target_unit.unit_id != source_unit.unit_id:
            raise idol.error.IdolError(detail="cannot idolize with this unit")

        await unit.remove_unit(context, current_user, target_unit)
        add_removable_skill_slot = 2 - await unit.idolize(context, current_user, source_unit)
        source_unit.unit_removable_skill_capacity = min(
            source_unit.unit_removable_skill_capacity + add_removable_skill_slot,
            source_unit_info.max_removable_skill_capacity,
        )
        use_game_coin = use_game_coin + source_unit_rarity.rank_up_cost

        if current_user.game_coin >= source_unit_rarity.rank_up_cost:
            current_user.game_coin = current_user.game_coin - source_unit_rarity.rank_up_cost
        else:
            raise idol.error.IdolError(detail="not enough money")

    await album.update(context, current_user, source_unit.unit_id, rank_max=True)
    achievement_list = await achievement.check(
        context, current_user, achievement.AchievementUpdateUnitRankUp(unit_ids=[source_unit.unit_id])
    )
    accomplished_rewards = [
        await achievement.get_achievement_rewards(context, ach) for ach in achievement_list.accomplished
    ]
    unaccomplished_rewards = [await achievement.get_achievement_rewards(context, ach) for ach in achievement_list.new]
    accomplished_rewards = await advanced.fixup_achievement_reward(context, current_user, accomplished_rewards)
    unaccomplished_rewards = await advanced.fixup_achievement_reward(context, current_user, unaccomplished_rewards)
    await achievement.process_achievement_reward(
        context, current_user, achievement_list.accomplished, accomplished_rewards
    )

    after = await unit.get_unit_data_full_info(context, source_unit)
    after_user = await user.get_user_info(context, current_user)

    return UnitRankUpResponse(
        accomplished_achievement_list=await achievement.to_game_representation(
            context, achievement_list.accomplished, accomplished_rewards
        ),
        unaccomplished_achievement_cnt=await achievement.get_achievement_count(context, current_user, False),
        added_achievement_list=await achievement.to_game_representation(
            context, achievement_list.new, unaccomplished_rewards
        ),
        new_achievement_cnt=len(achievement_list.new),
        before=before[0],
        after=after[0],
        before_user_info=before_user,
        after_user_info=after_user,
        use_game_coin=use_game_coin,
        unlocked_subscenario_ids=[],
        get_exchange_point_list=[],
        unit_removable_skill=await unit.get_removable_skill_info_request(context, current_user),
        museum_info=await museum.get_museum_info_data(context, current_user),
        present_cnt=await reward.count_presentbox(context, current_user),
    )


@idol.register("unit", "sale", batchable=False)
async def unit_sale(context: idol.SchoolIdolUserParams, request: UnitSaleRequest) -> UnitSaleResponse:
    current_user = await user.get_current(context)
    total = 0
    detail: list[UnitSaleDetail] = []
    exchange_point: dict[int, int] = {}
    before_user = await user.get_user_info(context, current_user)

    units = await unit.get_units_by_ids(context, request.unit_owning_user_id)
    sold_units = [units[unit_owning_user_id] for unit_owning_user_id in request.unit_owning_user_id]
    await unit.preload_unit_info(context, sold_units)
    equipped_costumes = await costume.get_equipped_for_units(context, sold_units)

    for unit_data in sold_units:
        unit.validate_unit(current_user, unit_data)

        # Get sale price
        _, unit_stats = await unit.get_unit_data_full_info(context, unit_data, equipped_costumes=equipped_costumes)
        detail.append(
            UnitSaleDetail(
                unit_owning_user_id=unit_data.id,
                unit_id=unit_data.unit_id,
                is_signed=unit_data.is_signed,
                amount=1,
                price=unit_stats.sale_price,
            )
        )
        total = total + unit_stats.sale_price

        # Give sticker
        if await exchange.should_give_sticker(context, unit_data.unit_id):
            exchange_point_id = await unit.get_exchange_point_id_by_unit_id(context, unit_data.unit_id)
            if exchange_point_id > 0:
                exchange_point[exchange_point_id] = exchange_point.get(exchange_point_id, 0) + 1

    # Remove regular unit
    await unit.remove_unit(context, current_user, *sold_units)

    # Remove support unit
    for supp_unit in request.unit_support_list:
        if supp_unit.amount > 0:
            unit_info = await unit.get_unit_info(context, supp_unit.unit_id)
            if unit_info is None:
                raise idol.error.IdolError(detail="invalid unit id")

            if await unit.sub_supporter_unit(context, current_user, supp_unit.unit_id, supp_unit.amount):
                unit_level_up_pattern = await unit.get_unit_level_up_pattern(
                    context, unit_info.unit_level_up_pattern_id
                )
                unit_stats = unit_level_up_pattern[0]
                detail.append(
                    UnitSaleDetail(
                        unit_owning_user_id=0,
                        unit_id=supp_unit.unit_id,
                        is_signed=False,
                        amount=supp_unit.amount,
                        price=unit_stats.sale_price * supp_unit.amount,
                    )
                )
                total = total + unit_stats.sale_price * supp_unit.amount
            else:
                raise idol.error.IdolError(detail="invalid unit amount")

    # Give stickers
    get_exchange_point_list: list[exchange.ExchangePointInfo] = []
    for exchange_point_id, amount in exchange_point.items():
        await exchange.add_exchange_point(context, current_user, exchange_point_id, amount)
        get_exchange_point_list.append(exchange.ExchangePointInfo(rarity=exchange_point_id, exchange_point=amount))

    # Give coin
    reward_box_flag = not bool(await advanced.add_item(context, current_user, item.game_coin(total)))

    return UnitSaleResponse(
        before_user_info=before_user,
        after_user_info=await user.get_user_info(context, current_user),
        total=total,
        detail=detail,
        reward_box_flag=reward_box_flag,
        get_exchange_point_list=get_exchange_point_list,
        unit_removable_skill=await unit.get_removable_skill_info_request(context, current_user),
    )


@idol.register("unit", "merge", batchable=False)
async def unit_merge(context: idol.SchoolIdolUserParams, request: UnitMergeRequest) -> UnitMergeResponse:
    current_user = await user.get_current(context)
    before_user = await user.get_user_info(context, current_user)
    source_unit = await unit.get_unit(context, request.base_owning_unit_user_id)
    unit.validate_unit(current_user, source_unit)

    before_unit, _ = await unit.get_unit_data_full_info(context, source_unit)
    source_unit_info = await unit.get_unit_info(context, source_unit.unit_id)
    assert source_unit_info is not None
    source_unit_attribute = source_unit_info.attribute_id
    source_unit_skill = source_unit_info.default_unit_skill_id

    # Calculate total EXP and the cost
    exchange_point: dict[int, int] = {}
    material_exp = 0.0
    merge_cost = 0
    skill_exp = 0
    member_count = 0
    units = await unit.get_units_by_ids(context, request.unit_owning_user_ids)
    material_units = [units[unit_owning_user_id] for unit_owning_user_id in request.unit_owning_user_ids]
    await unit.preload_unit_info(context, material_units)
    equipped_costumes = await costume.get_equipped_for_units(context, material_units)

    for unit_data in material_units:
        unit.validate_unit(current_user, unit_data)
        unit_info = await unit.get_unit_info(context, unit_data.unit_id)
        assert unit_info is not None
        unit_full_info, unit_stats = await unit.get_unit_data_full_info(
            context, unit_data, equipped_costumes=equipped_costumes
        )
        merge_cost = merge_cost + unit_stats.merge_cost
        material_exp += unit.get_practice_material_exp(
            source_unit_attribute, unit_info.attribute_id, unit_stats.merge_exp
        )

        # Give skill EXP
        if source_unit_skill is not None and source_unit_skill == unit_info.default_unit_skill_id:
            skill_level_data = await unit.get_unit_skill_level_data(
                context, source_unit_skill, unit_full_info.unit_skill_level
            )
            if skill_level_data:
                skill_exp = skill_exp + skill_level_data.grant_exp

        # Give sticker
        if await exchange.should_give_sticker(context, unit_data.unit_id):
            exchange_point_id = await unit.get_exchange_point_id_by_unit_id(context, unit_data.unit_id)
            if exchange_point_id > 0:
                exchange_point[exchange_point_id] = exchange_point.get(exchange_point_id, 0) + 1

        member_count = member_count + 1

    await unit.remove_unit(context, current_user, *material_units)

    for supp_unit in request.unit_support_list:
        if supp_unit.amount > 0:
            unit_info = await unit.get_unit_info(context, supp_unit.unit_id)
            if unit_info is None:
                raise idol.error.IdolError(detail="invalid unit id")

            if await unit.sub_supporter_unit(context, current_user, supp_unit.unit_id, supp_unit.amount):
                unit_level_up_pattern = await unit.get_unit_level_up_pattern(
                    context, unit_info.unit_level_up_pattern_id
                )
                unit_stats = unit_level_up_pattern[0]
                merge_cost = merge_cost + unit_stats.merge_cost * supp_unit.amount
                material_exp += unit.get_practice_material_exp(
                    source_unit_attribute, unit_info.attribute_id, unit_stats.merge_exp * supp_unit.amount
                )

                # Give skill EXP
                if unit_info.default_unit_skill_id is not None:
                    skill_level_data = await unit.get_unit_skill_level_data(context, unit_info.default_unit_skill_id, 1)
                    if skill_level_data:
                        skill_exp = skill_exp + skill_level_data.grant_exp * supp_unit.amount
            else:
                raise idol.error.IdolError(detail="invalid unit amount")

            member_count = member_count + supp_unit.amount

    if merge_cost > current_user.game_coin:
        raise idol.error.IdolError(detail="not enough game coin")

    # Determine evolution type
    evolution_type = util.SYSRAND.choices(
        (
            const.EVOLUTION_BONUS_TYPE.NORMAL,
            const.EVOLUTION_BONUS_TYPE.SUPER_SUCCESS,
            const.EVOLUTION_BONUS_TYPE.ULTRA_SUCCESS,
        ),
        (94, 5, 1),
    )[0]
    evolution_bonus = unit.get_exp_multiplier(evolution_type)
    total_exp = math.ceil(math.floor(material_exp) * evolution_bonus)

    # Get unit max EXP and skill EXP
    max_exp = await unit.get_max_exp(context, source_unit, source_unit_info)
    max_skill_exp = await unit.get_max_skill_exp(context, source_unit_info)

    # Update unit
    source_unit.exp = min(source_unit.exp + total_exp, max_exp)
    source_unit.skill_exp = min(source_unit.skill_exp + skill_exp, max_skill_exp)

    # Subtract game coin
    current_user.game_coin = current_user.game_coin - merge_cost

    # Give stickers
    get_exchange_point_list: list[exchange.ExchangePointInfo] = []
    for exchange_point_id, amount in exchange_point.items():
        await exchange.add_exchange_point(context, current_user, exchange_point_id, amount)
        get_exchange_point_list.append(exchange.ExchangePointInfo(rarity=exchange_point_id, exchange_point=amount))

    # Update album
    after_unit, _ = await unit.get_unit_data_full_info(context, source_unit)
    await album.update(context, current_user, source_unit.unit_id, rank_level_max=after_unit.is_level_max)

    # Trigger achievement
    ach_list_to_test = [
        achievement.AchievementUpdateUnitRankUp(unit_ids=[]),
        achievement.AchievementUpdateUnitMerge(
            unit_owning_user_id=source_unit.id, skill_level=after_unit.skill_level, amount=member_count
        ),
    ]
    if after_unit.is_level_max:
        ach_list_to_test.append(achievement.AchievementUpdateUnitMaxLevel())
    achievement_list = await achievement.check(context, current_user, *ach_list_to_test)
    accomplished_rewards = [
        await achievement.get_achievement_rewards(context, ach) for ach in achievement_list.accomplished
    ]
    unaccomplished_rewards = [await achievement.get_achievement_rewards(context, ach) for ach in achievement_list.new]
    accomplished_rewards = await advanced.fixup_achievement_reward(context, current_user, accomplished_rewards)
    unaccomplished_rewards = await advanced.fixup_achievement_reward(context, current_user, unaccomplished_rewards)
    await achievement.process_achievement_reward(
        context, current_user, achievement_list.accomplished, accomplished_rewards
    )

    return UnitMergeResponse(
        before_user_info=before_user,
        after_user_info=await user.get_user_info(context, current_user),
        accomplished_achievement_list=await achievement.to_game_representation(
            context, achievement_list.accomplished, accomplished_rewards
        ),
        unaccomplished_achievement_cnt=await achievement.get_achievement_count(context, current_user, False),
        added_achievement_list=await achievement.to_game_representation(
            context, achievement_list.new, unaccomplished_rewards
        ),
        new_achievement_cnt=len(achievement_list.new),
        before=before_unit,
        after=after_unit,
        use_game_coin=merge_cost,
        evolution_bonus_type=evolution_type,
        bonus_value=evolution_bonus,
        get_exchange_point_list=get_exchange_point_list,
        unit_removable_skill=await unit.get_removable_skill_info_request(context, current_user),
        museum_info=await museum.get_museum_info_data(context, current_user),
        present_cnt=await reward.count_presentbox(context, current_user),
    )


@idol.register("unit", "exchangePointRankUp", batchable=False)
async def unit_exchangepointrankup(
    context: idol.SchoolIdolUserParams, request: UnitExchangePointRankUpRequest
) -> UnitExchangeRankUpResponse:
    current_user = await user.get_current(context)
    source_unit = await unit.get_unit(context, request.base_owning_unit_user_id)
    unit.validate_unit(current_user, source_unit)

    # Get needed data
    source_unit_info = await unit.get_unit_info(context, source_unit.unit_id)
    assert source_unit_info is not None
    if source_unit_info.disable_rank_up > 0:
        raise idol.error.IdolError(detail="cannot idolize this unit")

    source_unit_rarity = await unit.get_unit_rarity(context, source_unit_info.rarity)
    assert source_unit_rarity is not None

    if current_user.game_coin < source_unit_rarity.exchange_point_rank_up_cost:
        raise idol.error.IdolError(detail="not enough game coin")

    # Check sticker eglibility
    need_amount = await exchange.get_exchange_needed_to_idolize(
        context, request.exchange_point_id, source_unit_info.rarity
    )
    if need_amount == 0:
        # Can can but can't
        raise idol.error.IdolError(detail="cannot idolize with this sticker-rarity combination")

    before = await unit.get_unit_data_full_info(context, source_unit)
    before_user = await user.get_user_info(context, current_user)

    if not await exchange.sub_exchange_point(context, current_user, request.exchange_point_id, need_amount):
        raise idol.error.IdolError(detail="not enough sticker")

    # It's paid, now hit it.
    if source_unit.rank < source_unit_info.rank_max:
        # Idolize
        await unit.idolize(context, current_user, source_unit)
    elif source_unit.unit_removable_skill_capacity < source_unit_info.max_removable_skill_capacity:
        # Unlock SIS slot
        source_unit.unit_removable_skill_capacity = source_unit.unit_removable_skill_capacity + 1
    else:
        raise idol.error.IdolError(detail="max SIS reached")

    await album.update(context, current_user, source_unit.unit_id, rank_max=True)
    achievement_list = await achievement.check(
        context, current_user, achievement.AchievementUpdateUnitRankUp(unit_ids=[source_unit.unit_id])
    )
    accomplished_rewards = [
        await achievement.get_achievement_rewards(context, ach) for ach in achievement_list.accomplished
    ]
    unaccomplished_rewards = [await achievement.get_achievement_rewards(context, ach) for ach in achievement_list.new]
    accomplished_rewards = await advanced.fixup_achievement_reward(context, current_user, accomplished_rewards)
    unaccomplished_rewards = await advanced.fixup_achievement_reward(context, current_user, unaccomplished_rewards)
    await achievement.process_achievement_reward(
        context, current_user, achievement_list.accomplished, accomplished_rewards
    )

    # Subtract game coin
    current_user.game_coin = current_user.game_coin - source_unit_rarity.exchange_point_rank_up_cost

    after = await unit.get_unit_data_full_info(context, source_unit)
    after_user = await user.get_user_info(context, current_user)

    return UnitExchangeRankUpResponse(
        accomplished_achievement_list=await achievement.to_game_representation(
            context, achievement_list.accomplished, accomplished_rewards
        ),
        unaccomplished_achievement_cnt=await achievement.get_achievement_count(context, current_user, False),
        added_achievement_list=await achievement.to_game_representation(
            context, achievement_list.new, unaccomplished_rewards
        ),
        new_achievement_cnt=len(achievement_list.new),
        before=before[0],
        after=after[0],
        before_user_info=before_user,
        after_user_info=after_user,
        after_exchange_point=await exchange.get_exchange_point_amount(context, current_user, request.exchange_point_id),
        museum_info=await museum.get_museum_info_data(context, current_user),
        present_cnt=await reward.count_presentbox(context, current_user),
    )


@idol.register("unit", "favorite")
async def unit_favorite(context: idol.SchoolIdolUserParams, request: UnitFavoriteRequest) -> None:
    current_user = await user.get_current(context)
    source_unit = await unit.get_unit(context, request.unit_owning_user_id)
    unit.validate_unit(current_user, source_unit)
    source_unit.favorite_flag = request.favorite_flag > 0


@idol.register("unit", "removableSkillSell")
async def unit_removableskillsell(
    context: idol.SchoolIdolUserParams, request: UnitRemovableSkillSellRequest
) -> UnitRemovableSkillSellResponse:
    current_user = await user.get_current(context)
    before_user_info = await user.get_user_info(context, current_user)
    current_sis_info = await unit.get_removable_skill_info_request(context, current_user)
    unequipped_sis_amount = dict(
        (sis.unit_removable_skill_id, sis.total_amount - sis.equipped_amount) for sis in current_sis_info.owning_info
    )
    total = 0

    for info in request.selling_list:
        sis = await unit.get_removable_skill_game_info(context, info.unit_removable_skill_id)
        if sis is not None:
            if info.amount <= 0 or info.amount > unequipped_sis_amount.get(info.unit_removable_skill_id, 0):
                raise idol.error.by_code(idol.error.ERROR_CODE_GAME_LOGIC_ERROR)

            new_amount = await unit.sub_unit_removable_skill(
                context, current_user, info.unit_removable_skill_id, info.amount
            )
            if new_amount < 0:
                raise idol.error.IdolError(
                    detail=f"cannot sell SIS {info.unit_removable_skill_id} amount {-new_amount}"
                )

            unequipped_sis_amount[info.unit_removable_skill_id] = (
                unequipped_sis_amount[info.unit_removable_skill_id] - info.amount
            )
            total = total + sis.selling_price * info.amount

    success_add = bool(await advanced.add_item(context, current_user, item.game_coin(total)))
    return UnitRemovableSkillSellResponse(
        total=total,
        reward_box_flag=not success_add,
        before_user_info=before_user_info,
        after_user_info=await user.get_user_info(context, current_user),
    )


@idol.register("unit", "removableSkillRankUp")
async def unit_removableskillrankup(
    context: idol.SchoolIdolUserParams, request: UnitRemovableSkillRankUpRequest
) -> UnitRemovableSkillRankUpResponse:
    current_user = await user.get_current(context)

    exchange = await context.db.unit.get(unit_db.RemovableSkillExchange, request.before_unit_removable_skill_id)
    if exchange is None:
        raise idol.error.by_code(idol.error.ERROR_CODE_GAME_LOGIC_ERROR)

    unequipped = await unit.get_unequipped_removable_skill_count(
        context, current_user, request.before_unit_removable_skill_id
    )
    if unequipped < exchange.amount * request.exchange_count:
        raise idol.error.by_code(idol.error.ERROR_CODE_GAME_LOGIC_ERROR)

    if current_user.game_coin < exchange.game_coin_amount * request.exchange_count:
        raise idol.error.by_code(idol.error.ERROR_CODE_NOT_ENOUGH_GAME_COIN)

    before_user_info = await user.get_user_info(context, current_user)
    await unit.rank_up_removable_skill(
        context, current_user, request.before_unit_removable_skill_id, request.exchange_count
    )
    changed_ids = (exchange.unit_removable_skill_id, exchange.next_unit_removable_skill_id)
    sis_info = await unit.get_removable_skill_info_request(context, current_user)
    return UnitRemovableSkillRankUpResponse(
        owning_info=[sis for sis in sis_info.owning_info if sis.unit_removable_skill_id in changed_ids],
        before_user_info=before_user_info,
        after_user_info=await user.get_user_info(context, current_user),
    )
