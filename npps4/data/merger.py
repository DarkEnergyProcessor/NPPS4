import pydantic

from . import schema
from .. import const
from .. import util
from ..system import item_model

from typing import Any, Literal


class AddOrRemove[T](pydantic.BaseModel):
    add: set[T] = pydantic.Field(default_factory=set)
    remove: set[T] = pydantic.Field(default_factory=set)

    def normalized(self):
        intersect = self.add & self.remove
        return AddOrRemove[T](add=self.add - intersect, remove=self.remove - intersect)


type SetDiff[T] = set[T] | AddOrRemove[T]


class AchievementRewardModify(pydantic.BaseModel):
    achievement_id: int
    mode: Literal["add", "replace", "remove"] = "add"
    """'add' = Append rewards. 'replace' = Overwrite base item list. 'remove' = Delete this entry."""
    rewards: list[item_model.BaseItem] = pydantic.Field(default_factory=list)


class LiveUnitDropChanceDiff(pydantic.BaseModel):
    common: int | None = None
    live_specific: int | None = None


class LiveSpecificLiveUnitDropDiff(pydantic.BaseModel):
    live_setting_id: int
    mode: Literal["update", "remove"] = "update"
    """'update' = Modify drop list based on their unit ID and weight. 'remove' = Delete this entry."""
    drops: list[schema.LiveUnitDrop] = pydantic.Field(default_factory=list)
    """Setting weight to 0 removes the specified 'unit_id' from the list."""


class LiveEffortRewardDropsDiff(pydantic.BaseModel):
    live_effort_point_box_spec_id: int
    mode: Literal["add", "replace", "remove"] = "add"
    """'add' = Append rewards. 'replace' = Overwrite base item list. 'remove' = Delete this entry."""
    drops: list[schema.BaseItemWithWeight] = pydantic.Field(default_factory=list)


class SecretboxRarityOverride(pydantic.BaseModel):
    mode: Literal["override"]
    rarity_names: list[str]
    rarity_rates: list[int]
    rarity_pools: list[list[int]]  # List of unit IDs in each pool


class SecretboxRarityRateOrPoolChange(pydantic.BaseModel):
    mode: Literal["update"]
    rarity_rates: dict[str, int] = pydantic.Field(default_factory=dict)
    """Key is rarity_name, value is new rate."""
    rarity_pools: dict[str, SetDiff[int]] = pydantic.Field(default_factory=dict)
    """Key is rarity_name, value is new/updated pool."""


class SecretboxDataDiff(pydantic.BaseModel):
    id_string: str
    mode: Literal["update", "remove"] = "update"
    """If mode is 'update' and the 'id_string' doesn't exist, it's treated as add"""
    name: str | None = None
    name_en: str | None = None
    """If absent, not changed. If set to null explicitly, override."""
    member_category: int | None = None
    secretbox_type: const.SECRETBOX_LAYOUT_TYPE | None = None
    parcel_type: int | None = None  # 1 for regular, 2 for honor
    order: int | None = None
    start_time: int | None = None
    end_time: int | None = None
    achievement_secretbox_id: int | None = None

    add_gauge: int | None = None
    free_once_a_day_display: schema.SecretboxCost | None = None  # Always scout 1. None = no free once a day.
    """If absent, not changed. If set to null, override."""
    buttons: list[schema.SecretboxButton] | None = None
    """Button list always overrides, be careful!"""

    animation_layout_type: const.SECRETBOX_ANIMATION_TYPE | None = None
    animation_asset_layout: list[str] | None = None
    """Always overrides, be careful!"""
    animation_asset_layout_en: list[str | None] | None = None
    """Always overrides, be careful!"""
    menu_asset: str | None = None
    menu_asset_en: str | None = None
    """If absent, not changed. If set to null, override."""

    rarity_update: SecretboxRarityRateOrPoolChange | SecretboxRarityOverride | None = None

    @property
    def secretbox_id(self) -> int:
        return util.java_hash_code(self.id_string)


class StickerShopDiff(pydantic.BaseModel):
    id_string: str
    mode: Literal["update", "remove"] = "update"
    add_type: const.ADD_TYPE | None = None
    item_id: int | None = None
    amount: int = 1
    extra_data: dict[str, Any] | None = None
    name: str | None = None
    name_en: str | None = None
    costs: list[schema.ExchangeCost] | None = None
    limit: int = 0
    end_time: int = 0


class SerialCodeRemove(pydantic.BaseModel):
    mode: Literal["remove"]
    serial_code: str | schema.SerialCodeHashed


class LiveRotationSchedulePeriodicDiff(pydantic.BaseModel):
    """This live show will come in rotation with periodic days."""

    start_day: int | None = None
    """Days since January 1st 1970 used for baseline rotation."""
    period: int | None = None
    """Period of this song coming again (e.g. 7 means every 7 days)."""


class LiveRotationScheduleRangeUpdate(pydantic.BaseModel):
    mode: Literal["add", "replace"]
    schedule: list[schema.LiveRotationScheduleRange]


class LiveRotationDiff(pydantic.BaseModel):
    id_string: str
    mode: Literal["update", "remove"] = "update"
    schedule: LiveRotationSchedulePeriodicDiff | LiveRotationScheduleRangeUpdate | None = None
    live_difficulty_ids: SetDiff[int] = pydantic.Field(default_factory=AddOrRemove[int])


class SerializedServerDataDiff(pydantic.BaseModel):
    badwords: SetDiff[str] = pydantic.Field(default_factory=AddOrRemove[str])
    """
    List of badwords.
    
    If list is given, it will replace all list. If object with `add` or `remove` is given, the list there is either
    added or removed.
    """

    achievement_reward: list[AchievementRewardModify] = pydantic.Field(default_factory=list)
    """
    List of achievement reward to add, replace, or remove.

    If the given achievement ID doesn't exist but given 'mode' other than remove, it act as new entries added.
    """

    live_unit_drop_chance: LiveUnitDropChanceDiff | None = None

    common_live_unit_drops: list[schema.LiveUnitDrop] = pydantic.Field(default_factory=list)
    """Setting weight to 0 removes the specified 'unit_id' from the list."""

    live_specific_live_unit_drops: list[LiveSpecificLiveUnitDropDiff] = pydantic.Field(default_factory=list)
    live_effort_drops: list[LiveEffortRewardDropsDiff] = pydantic.Field(default_factory=list)
    """
    List of live effort drops to add, replace, or remove.

    If the given live effort ID doesn't exist but given 'mode' other than remove, it act as new entries added.
    """

    secretbox_data: list[SecretboxDataDiff] = pydantic.Field(default_factory=list)
    """
    List of secretbox/gacha to add, update, or remove.
    
    If the given secretbox ID doesn't exist but given 'mode' other than remove, it act as new entries added.
    """

    sticker_shop: list[StickerShopDiff] = pydantic.Field(default_factory=list)
    """
    List of sticker shop to add, update, or remove.

    If the given sticker shop ID doesn't exist but given 'mode' other than remove, it act as new entries added.
    """

    serial_codes: list[SerialCodeRemove | schema.SerialCode] = pydantic.Field(default_factory=list)
    """
    List of serial codes to add, update, or remove.

    If the given serial code doesn't exist but given 'mode' other than remove, it act as new entries added.
    """

    live_rotation: list[LiveRotationDiff] = pydantic.Field(default_factory=list)
    """
    List of live rotation groups to add, update, or remove.

    An update for a new group requires a complete schedule and difficulty IDs.
    """


def _merge_live_rotation(change: LiveRotationDiff, existing: schema.LiveRotation | None):
    schedule = existing.schedule if existing is not None else None
    update = change.schedule

    if isinstance(update, LiveRotationSchedulePeriodicDiff):
        start_day = update.start_day
        period = update.period

        if isinstance(schedule, schema.LiveRotationSchedulePeriodic):
            if start_day is None:
                start_day = schedule.start_day
            if period is None:
                period = schedule.period

        if start_day is None or period is None or period <= 0:
            raise ValueError(f"live rotation '{change.id_string}' requires a start_day and a positive period")

        schedule = schema.LiveRotationSchedulePeriodic(start_day=start_day, period=period)
    elif isinstance(update, LiveRotationScheduleRangeUpdate):
        if update.mode == "add" and isinstance(schedule, schema.LiveRotationSchedulePeriodic):
            raise ValueError(f"live rotation '{change.id_string}' requires 'replace' to switch to a range schedule")

        if any(window.end_time is not None and window.start_time >= window.end_time for window in update.schedule):
            raise ValueError(f"live rotation '{change.id_string}' requires start_time before end_time")

        if update.mode == "add" and isinstance(schedule, list):
            schedule = [*schedule, *update.schedule]
        else:
            schedule = update.schedule.copy()

    if schedule is None or schedule == []:
        raise ValueError(f"live rotation '{change.id_string}' requires a schedule")

    if isinstance(change.live_difficulty_ids, set):
        difficulty_ids = change.live_difficulty_ids
    else:
        difficulty_ids = set(existing.live_difficulty_ids) if existing is not None else set()
        id_update = change.live_difficulty_ids.normalized()
        difficulty_ids.difference_update(id_update.remove)
        difficulty_ids.update(id_update.add)

    if not difficulty_ids:
        raise ValueError(f"live rotation '{change.id_string}' requires at least one live difficulty ID")

    return schema.LiveRotation(
        id_string=change.id_string, schedule=schedule, live_difficulty_ids=sorted(difficulty_ids)
    )


def _required_secretbox_value[T](value: T | None, fallback: T | None, field: str) -> T:
    if value is not None:
        return value
    if fallback is None:
        raise ValueError(f"new secretbox requires '{field}'")
    return fallback


def _merge_secretbox_rarities(box: SecretboxDataDiff, existing: schema.SecretboxData | None):
    change = box.rarity_update

    if isinstance(change, SecretboxRarityOverride):
        names, rates, pools = change.rarity_names, change.rarity_rates, change.rarity_pools
    elif existing is not None:
        names, rates, pools = existing.rarity_names, existing.rarity_rates, existing.rarity_pools
    else:
        raise ValueError(f"new secretbox '{box.id_string}' requires a rarity override")

    if not len(names) == len(rates) == len(pools):
        raise ValueError(f"secretbox '{box.id_string}' must have one name, rate, and pool per rarity")

    if isinstance(change, SecretboxRarityRateOrPoolChange):
        unknown = (change.rarity_rates.keys() | change.rarity_pools.keys()) - set(names)
        if unknown:
            raise ValueError(f"secretbox '{box.id_string}' has unknown rarities: {sorted(unknown)}")

        rates = [change.rarity_rates.get(name, rate) for name, rate in zip(names, rates)]
        pools = pools.copy()
        for index, name in enumerate(names):
            update = change.rarity_pools.get(name)
            if isinstance(update, set):
                pools[index] = sorted(update)
            elif isinstance(update, AddOrRemove):
                delta = update.normalized()
                pool = pools[index]
                pools[index] = [unit for unit in pool if unit not in delta.remove] + sorted(delta.add.difference(pool))

    return names, rates, pools


def merge(svdata: schema.SerializedServerData, diff: SerializedServerDataDiff) -> schema.SerializedServerData:
    """
    Merge serialized server data.

    Args:
        svdata (schema.SerializedServerData): Server data to update. **Will be mutated, make copy first!**
        diff (SerializedServerDataDiff): Server data diff.

    Raises:
        TypeError:
        ValueError:

    Returns:
        schema.SerializedServerData: The `svdata` (already mutated)
    """

    # Process badwords
    match diff.badwords:
        case set():
            svdata.badwords = diff.badwords
        case AddOrRemove():
            svdata.badwords.difference_update(diff.badwords.remove)
            svdata.badwords.update(diff.badwords.add)
        case _:
            raise TypeError("badwords expected set or object")

    # Process achievement rewards
    ach_reward_by_id = {ach.achievement_id: ach for ach in svdata.achievement_reward}
    for ach in diff.achievement_reward:
        if ach.achievement_id in ach_reward_by_id:
            match ach.mode:
                case "add":
                    ach_reward_by_id[ach.achievement_id].rewards.extend(ach.rewards)
                case "replace":
                    if len(ach.rewards) == 0:
                        raise ValueError(f"achievement {ach.achievement_id} has no rewards")
                    ach_reward_by_id[ach.achievement_id].rewards = ach.rewards
                case "remove":
                    del ach_reward_by_id[ach.achievement_id]
        elif ach.mode != "remove":
            if len(ach.rewards) == 0:
                raise ValueError(f"achievement {ach.achievement_id} has no rewards")

            ach_reward_by_id[ach.achievement_id] = schema.AchievementReward(
                achievement_id=ach.achievement_id, rewards=ach.rewards
            )
    svdata.achievement_reward = sorted(ach_reward_by_id.values(), key=lambda k: k.achievement_id)

    # Process live unit drop chance
    if diff.live_unit_drop_chance:
        if diff.live_unit_drop_chance.common is not None:
            svdata.live_unit_drop_chance.common = diff.live_unit_drop_chance.common
        if diff.live_unit_drop_chance.live_specific is not None:
            svdata.live_unit_drop_chance.live_specific = diff.live_unit_drop_chance.live_specific

    # Process common live drop
    common_ld_dict = {d.unit_id: d.weight for d in svdata.common_live_unit_drops if d.weight > 0}
    for drop in diff.common_live_unit_drops:
        if drop.weight < 0:
            raise ValueError(f"common live drop weight of unit_id '{drop.unit_id}' is negative")
        if drop.weight == 0:
            common_ld_dict.pop(drop.unit_id, None)
        else:
            common_ld_dict[drop.unit_id] = drop.weight
    svdata.common_live_unit_drops = [schema.LiveUnitDrop(unit_id=k, weight=v) for k, v in common_ld_dict.items()]

    # Process live-specific live drop
    ls_ld_dict = {
        ls.live_setting_id: {d.unit_id: d.weight for d in ls.drops} for ls in svdata.live_specific_live_unit_drops
    }
    for ls in diff.live_specific_live_unit_drops:
        if ls.mode == "remove":
            ls_ld_dict.pop(ls.live_setting_id, None)
            continue

        drops = ls_ld_dict.setdefault(ls.live_setting_id, {})
        for drop in ls.drops:
            if drop.weight < 0:
                raise ValueError(
                    f"live setting id '{ls.live_setting_id}' drop weight of unit_id '{drop.unit_id}' is negative"
                )
            if drop.weight == 0:
                drops.pop(drop.unit_id, None)
            else:
                drops[drop.unit_id] = drop.weight

    svdata.live_specific_live_unit_drops = sorted(
        (
            schema.LiveSpecificLiveUnitDrop(
                live_setting_id=ls, drops=[schema.LiveUnitDrop(unit_id=k, weight=v) for k, v in ld.items()]
            )
            for ls, ld in ls_ld_dict.items()
        ),
        key=lambda k: k.live_setting_id,
    )

    # Process live effort drop
    le_drop_by_id = {le.live_effort_point_box_spec_id: le for le in svdata.live_effort_drops}
    for le in diff.live_effort_drops:
        if le.live_effort_point_box_spec_id in le_drop_by_id:
            match le.mode:
                case "add":
                    le_drop_by_id[le.live_effort_point_box_spec_id].drops.extend(le.drops)
                case "replace":
                    if len(le.drops) == 0:
                        raise ValueError(f"live effort '{le.live_effort_point_box_spec_id}' has no drops")
                    le_drop_by_id[le.live_effort_point_box_spec_id].drops = le.drops
                case "remove":
                    del le_drop_by_id[le.live_effort_point_box_spec_id]
        elif le.mode != "remove":
            if len(le.drops) == 0:
                raise ValueError(f"live effort '{le.live_effort_point_box_spec_id}' has no drops")

            le_drop_by_id[le.live_effort_point_box_spec_id] = schema.LiveEffortRewardDrops(
                live_effort_point_box_spec_id=le.live_effort_point_box_spec_id, drops=le.drops
            )

    svdata.live_effort_drops = list(le_drop_by_id.values())

    # Process secretbox
    boxes = svdata.secretbox_data.copy()
    for box in diff.secretbox_data:
        index = util.search(boxes, lambda entry: entry.id_string == box.id_string, None)
        if box.mode == "remove":
            if index is not None:
                del boxes[index]
            continue

        existing = boxes[index] if index is not None else None
        rarity_names, rarity_rates, rarity_pools = _merge_secretbox_rarities(box, existing)
        base = existing if existing is not None else box
        merged = schema.SecretboxData(
            id_string=box.id_string,
            name=_required_secretbox_value(box.name, base.name, "name"),
            name_en=box.name_en if "name_en" in box.model_fields_set else base.name_en,
            member_category=_required_secretbox_value(box.member_category, base.member_category, "member_category"),
            secretbox_type=_required_secretbox_value(box.secretbox_type, base.secretbox_type, "secretbox_type"),
            parcel_type=_required_secretbox_value(box.parcel_type, base.parcel_type, "parcel_type"),
            order=_required_secretbox_value(box.order, base.order, "order"),
            start_time=_required_secretbox_value(box.start_time, base.start_time, "start_time"),
            end_time=_required_secretbox_value(box.end_time, base.end_time, "end_time"),
            achievement_secretbox_id=(
                box.achievement_secretbox_id
                if box.achievement_secretbox_id is not None
                else (base.achievement_secretbox_id or 0)
            ),
            add_gauge=_required_secretbox_value(box.add_gauge, base.add_gauge, "add_gauge"),
            free_once_a_day_display=(
                box.free_once_a_day_display
                if "free_once_a_day_display" in box.model_fields_set
                else base.free_once_a_day_display
            ),
            buttons=_required_secretbox_value(box.buttons, base.buttons, "buttons"),
            animation_layout_type=_required_secretbox_value(
                box.animation_layout_type, base.animation_layout_type, "animation_layout_type"
            ),
            animation_asset_layout=_required_secretbox_value(
                box.animation_asset_layout, base.animation_asset_layout, "animation_asset_layout"
            ),
            animation_asset_layout_en=_required_secretbox_value(
                box.animation_asset_layout_en, base.animation_asset_layout_en, "animation_asset_layout_en"
            ),
            menu_asset=_required_secretbox_value(box.menu_asset, base.menu_asset, "menu_asset"),
            menu_asset_en=box.menu_asset_en if "menu_asset_en" in box.model_fields_set else base.menu_asset_en,
            rarity_names=rarity_names,
            rarity_rates=rarity_rates,
            rarity_pools=rarity_pools,
        )
        if index is None:
            boxes.append(merged)
        else:
            boxes[index] = merged
    svdata.secretbox_data = boxes

    # Process sticker shop
    shop = svdata.sticker_shop.copy()
    for entry in diff.sticker_shop:
        index = next((i for i, item in enumerate(shop) if item.id_string == entry.id_string), None)
        if entry.mode == "remove":
            if index is not None:
                del shop[index]
            continue

        base = shop[index] if index is not None else entry
        add_type = entry.add_type if entry.add_type is not None else base.add_type
        item_id = entry.item_id if entry.item_id is not None else base.item_id
        name = entry.name if entry.name is not None else base.name
        costs = entry.costs if entry.costs is not None else base.costs
        if add_type is None or item_id is None or name is None or costs is None:
            raise ValueError(f"new sticker shop entry '{entry.id_string}' requires add_type, item_id, name, and costs")

        supplied = entry.model_fields_set
        shop_item = schema.StickerShop(
            id_string=entry.id_string,
            add_type=add_type,
            item_id=item_id,
            amount=entry.amount if "amount" in supplied else base.amount,
            extra_data=entry.extra_data if "extra_data" in supplied else base.extra_data,
            name=name,
            name_en=entry.name_en if "name_en" in supplied else base.name_en,
            costs=costs,
            limit=entry.limit if "limit" in supplied else base.limit,
            end_time=entry.end_time if "end_time" in supplied else base.end_time,
        )
        if index is None:
            shop.append(shop_item)
        else:
            shop[index] = shop_item
    svdata.sticker_shop = shop

    for change in diff.serial_codes:
        index = next((i for i, code in enumerate(svdata.serial_codes) if code.serial_code == change.serial_code), None)
        if isinstance(change, SerialCodeRemove):
            if index is not None:
                del svdata.serial_codes[index]
        elif index is None:
            svdata.serial_codes.append(change)
        else:
            svdata.serial_codes[index] = change

    rotations = {rotation.id_string: rotation for rotation in svdata.live_rotation}
    for change in diff.live_rotation:
        if change.mode == "remove":
            rotations.pop(change.id_string, None)
        else:
            rotations[change.id_string] = _merge_live_rotation(change, rotations.get(change.id_string))
    svdata.live_rotation = list(rotations.values())

    return svdata
