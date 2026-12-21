import base64
import hashlib

import Crypto.Cipher.AES
import Crypto.Hash.SHA256
import Crypto.Protocol.KDF
import pydantic

from .. import const
from .. import util
from ..system import item_model

from typing import Annotated, Literal, cast


class LiveUnitDrop(pydantic.BaseModel):
    unit_id: int
    weight: int


class LiveSpecificLiveUnitDrop(pydantic.BaseModel):
    live_setting_id: int
    drops: list[LiveUnitDrop]


class LiveUnitDropChance(pydantic.BaseModel):
    common: int
    live_specific: int


class BaseItemWithWeight(item_model.BaseItem):
    weight: int


class LiveEffortRewardDrops(pydantic.BaseModel):
    live_effort_point_box_spec_id: int
    drops: list[BaseItemWithWeight]


class SecretboxCost(pydantic.BaseModel):
    cost_type: const.SECRETBOX_COST_TYPE
    cost_item_id: int | None = None
    cost_amount: int


class SecretboxButton(pydantic.BaseModel):
    name: str | None = None
    name_en: str | None = None
    button_type: const.SECRETBOX_BUTTON_TYPE
    costs: list[SecretboxCost]
    unit_count: int
    guarantee_specific_rarity_amount: int = 0  # 0 = no guarantee
    guaranteed_rarity: int = 0  # 0 = no guarantee, > 0 = 1-based index of rarity_pools
    rate_modifier: list[int] | None = None
    balloon_asset: str | None = None  # For stub types (9, 10, 11)
    balloon_asset_en: str | None = None  # For stub types (9, 10, 11)


class HasIDString(pydantic.BaseModel):
    id_string: str

    @property
    def _internal_id(self) -> int:
        return util.java_hash_code(self.id_string)


class SecretboxData(HasIDString):
    name: str
    name_en: str | None
    member_category: int
    secretbox_type: const.SECRETBOX_LAYOUT_TYPE
    parcel_type: int  # 1 for regular, 2 for honor
    order: int
    start_time: int
    end_time: int
    achievement_secretbox_id: int = 0

    add_gauge: int
    free_once_a_day_display: SecretboxCost | None = None  # Always scout 1. None = no free once a day.
    buttons: list[SecretboxButton]

    animation_layout_type: const.SECRETBOX_ANIMATION_TYPE
    animation_asset_layout: list[str]
    animation_asset_layout_en: list[str | None]
    menu_asset: str
    menu_asset_en: str | None

    rarity_names: list[str]
    rarity_rates: list[int]
    rarity_pools: list[list[int]]  # List of unit IDs in each pool

    @property
    def secretbox_id(self) -> int:
        return self._internal_id


class SerialCodeHashed(pydantic.BaseModel):
    salt: Annotated[pydantic.Base64UrlBytes, pydantic.Field(description="Salt used to encrypt the serial code.")]
    hash: Annotated[str, pydantic.Field(description="Encrypted serial code string.")]


class SerialCodeUsageLimit(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(validate_by_name=True)

    id: Annotated[str, pydantic.Field(description="Unique ID to identify serial code usage limit")]
    global_: Annotated[
        bool, pydantic.Field(alias="global", description="Is the usage limit shared across all players?")
    ]
    amount: Annotated[int, pydantic.Field(description="Maximum amount this serial code can be used.")]


class SerialCodeGiveItem(pydantic.BaseModel):
    type: Literal["item"] = "item"
    message_en: Annotated[
        str, pydantic.Field(description="Message to be shown for people using English language of the game.")
    ] = "Serial Code Reward"
    message_jp: Annotated[
        str, pydantic.Field(description="Message to be shown for people using Japanese language of the game.")
    ] = "Serial Code Reward"
    items: Annotated[list[item_model.BaseItem], pydantic.Field(description="List of items to be given.")]


class SerialCodeRunFunction(pydantic.BaseModel):
    type: Literal["run"] = "run"
    function: Annotated[
        str,
        pydantic.Field(
            description="Function name to execute. Function name must be registered in `npps4.serialcode:functions`"
        ),
    ]


SerialCodeAction = SerialCodeGiveItem | SerialCodeRunFunction
SERIAL_CODE_ACTION_ADAPTER: pydantic.TypeAdapter[SerialCodeAction] = pydantic.TypeAdapter(
    SerialCodeAction  # pyright: ignore[reportArgumentType]
)


def derive_serial_code_action_key(input_code: str, salt: bytes):
    return Crypto.Protocol.KDF.PBKDF2(
        cast(str, input_code.encode("utf-8")),
        salt,
        16,
        4,
        hmac_hash_module=Crypto.Hash.SHA256,
    )


def initialize_aes_for_action_field(key: bytes, salt: bytes):
    return Crypto.Cipher.AES.new(
        key,
        Crypto.Cipher.AES.MODE_CTR,
        nonce=util.xorbytes(salt[:8], salt[8:]),
        initial_value=0,
    )


class SerialCode(pydantic.BaseModel):
    serial_code: Annotated[
        str | SerialCodeHashed, pydantic.Field(description="Unencrypted or encrypted form of the serial code")
    ]
    usage_limit: SerialCodeUsageLimit | None = None  # Limit per user
    start_time: int = 0  # Code valid start time
    end_time: int = 2147483647  # Code valid end time
    action: Annotated[
        list[str] | SerialCodeGiveItem | SerialCodeRunFunction,
        pydantic.Field(description="What the serial code do? If it's list of string, it means it's a secure action."),
    ]  # list of str means secure action
    caster: Annotated[
        Literal["lower", "upper"] | None,
        pydantic.Field(description='How should the input be transformed in case? "lower" or "upper"'),
    ] = None

    def check_serial_code(self, input_code: str):
        match self.caster:
            case "lower":
                input_code = input_code.lower()
            case "upper":
                input_code = input_code.upper()

        match self.serial_code:
            case str():
                return self.serial_code == input_code
            case SerialCodeHashed():
                input_bytes = input_code.encode("utf-8")
                digest = hashlib.sha256(self.serial_code.salt + input_bytes, usedforsecurity=False)
                return digest.hexdigest().lower() == self.serial_code.hash.lower()
            case _:
                raise ValueError("invalid serial code type")

    def get_action(self, input_code: str):
        if isinstance(self.action, list):
            if not isinstance(self.serial_code, SerialCodeHashed):
                raise ValueError("cannot have secure action without secure serial code")

            # Need to decrypt
            key = derive_serial_code_action_key(input_code, self.serial_code.salt)
            aes = initialize_aes_for_action_field(key, self.serial_code.salt)
            base64_data = base64.urlsafe_b64decode("".join(self.action))
            secure_action = aes.decrypt(base64_data)
            return SERIAL_CODE_ACTION_ADAPTER.validate_json(secure_action)

        return self.action


class AchievementReward(pydantic.BaseModel):
    achievement_id: int
    rewards: list[item_model.BaseItem]


class ExchangeCost(pydantic.BaseModel):
    rarity: int
    cost: int


class StickerShop(item_model.BaseItem, HasIDString):
    name: str
    name_en: str | None = None
    costs: list[ExchangeCost]  # user can pay with one of cost in here
    limit: int = 0  # 0 means unlimited although some have hardcoded limit of 1 (e.g. backgrounds)
    end_time: int = 0  # 0 means no expiration date

    @property
    def exchange_item_id(self) -> int:
        return self._internal_id


class LiveRotationSchedulePeriodic(pydantic.BaseModel):
    """This live show will come in rotation with periodic days."""

    start_day: int
    """Days since January 1st 1970 used for baseline rotation."""
    period: int
    """Period of this song coming again (e.g. 7 means every 7 days)."""


class LiveRotationScheduleRange(pydantic.BaseModel):
    start_time: int
    """Unix timestamp when this song should show up. Timestamp relative to JST."""
    end_time: int | None = None
    """Unix timestamp when this song should be hidden again. Timestamp relative to JST."""


class LiveRotation(HasIDString):
    schedule: LiveRotationSchedulePeriodic | list[LiveRotationScheduleRange]
    live_difficulty_ids: list[int]


class SerializedServerData(pydantic.BaseModel):
    badwords: set[str]
    achievement_reward: list[AchievementReward]
    live_unit_drop_chance: LiveUnitDropChance
    common_live_unit_drops: list[LiveUnitDrop]
    live_specific_live_unit_drops: list[LiveSpecificLiveUnitDrop]
    live_effort_drops: list[LiveEffortRewardDrops]
    secretbox_data: list[SecretboxData]
    serial_codes: list[SerialCode]
    sticker_shop: list[StickerShop]
    live_rotation: list[LiveRotation]
