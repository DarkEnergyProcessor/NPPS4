import enum

import pydantic
import pydantic_core.core_schema

from typing import Any

# https://w.atwiki.jp/lovelive-sif/pages/38.html
LIVE_EXP_DROP = [12, 26, 43, 83]
LIVE_GOLD_DROP = [
    [2250, 1800, 1200, 600, 300],
    [3000, 2400, 1600, 800, 400],
    [3750, 3000, 2000, 1000, 500],
    [4500, 3600, 2400, 1200, 600],
]

SUBSCENARIO_LOVECA_REWARD_AMOUNT = 1
SUBSCENARIO_GAME_COIN_REWARD_AMOUNT = 20000
SUBSCENARIO_REWARD_COMMENT_EN = "Side story cleared!"
SUBSCENARIO_REWARD_COMMENT_JP = "サイドストーリークリア！"
SCENARIO_KEY_ITEM_CATEGORY_ID = 1200
UNIT_ENHANCE_TYPE_MAX_LEVEL = 1

COMMON_UNIT_EXPIRY = 86400 * 60  # 60 days
MAX_EFFORT_SCORE = 300000000  # 300 million


class _IntEnumWithNameValidation(enum.IntEnum):
    @classmethod
    def __get_pydantic_core_schema__(
        cls,
        source_type: Any,
        handler: pydantic.GetCoreSchemaHandler,
    ) -> pydantic_core.core_schema.CoreSchema:
        schema = handler(source_type)

        def validate_name(value: Any) -> Any:
            if isinstance(value, str) and value in cls.__members__:
                return cls[value]

            return value

        return pydantic_core.core_schema.no_info_before_validator_function(
            validate_name,
            schema,
            json_schema_input_schema=pydantic_core.core_schema.union_schema(
                [schema, pydantic_core.core_schema.literal_schema(list(cls.__members__))]
            ),
        )


class ADD_TYPE(_IntEnumWithNameValidation):
    NONE = 0
    ITEM = 1000
    UNIT = 1001
    ACCESSORY = 1002
    GAME_COIN = 3000
    LOVECA = 3001
    SOCIAL_POINT = 3002
    INVITE_POINT = 3003
    PLAYER_EXP = 3004
    UNIT_MAX = 3005
    EXCHANGE_POINT = 3006
    FRIEND_MAX = 3007
    WAITING_UNIT_MAX = 3008
    TRAINING_MAX = 3009
    LIVE = 5000
    AWARD = 5100
    BACKGROUND = 5200
    SCENARIO = 5300
    EVENT_SCENARIO = 5330
    MULTI_UNIT_SCENARIO = 5340
    LIVE_SE = 5400
    LIVE_ICON = 5410
    SCHOOL_IDOL_SKILL = 5500
    STAMP = 5600
    EVENT_POINT = 6100
    EVENT_ICON = 6200
    QUEST_EXCHANGE_POINT = 6300
    SELECTABLE_REWARD = 7000
    LOTTERY_TICKET = 7500
    RECOVER_LP_ITEM = 8000
    TRADE_CAPITAL = 10000
    FEVER_SKILL = 11000
    PASSIVE_EFFECT = 12000
    MUSEUM = 14000
    AD_REWARD = 50000


class LIVE_TYPE(enum.IntEnum):
    NORMAL = 1
    SPECIAL = 2
    MARATHON = 3
    BATTLE = 4
    FESTIVAL = 5
    CHALLENGE = 6
    QUEST = 7
    DUTY = 8
    DUEL = 10
    COLLAB_SOLO = 15
    CLASS = 20
    COMPETITION_GENERAL = 25
    COMPETITION_OWN_DECK = 26
    ARENA = 30
    CONCERT = 40
    RANDOM = 101
    ONLINE = 102
    FREE = 103


class CAPITAL_TYPE(enum.IntEnum):
    USE_LP = 1
    USE_EP = 2


class LIVE_GOAL_TYPE(enum.IntEnum):
    SCORE = 1
    COMBO = 2
    CLEAR = 3


class SECRETBOX_COST_TYPE(_IntEnumWithNameValidation):
    NON_COST = 0
    LOVECA = 3001
    ITEM_TICKET = 1000
    FRIEND = 3002
    FREE_TICKET = 100
    GAME_COIN = 3000


class SECRETBOX_LAYOUT_TYPE(_IntEnumWithNameValidation):
    DEFAULT = 0
    STEP_UP = 1
    EXTRA = 2
    BOX = 3
    BOX_TYPE = 4
    STUB = 5
    SELECT = 6
    LUCKY_BAG = 8
    SELECT_UNIT = 9
    PICKUP_BOOST = 10


class SECRETBOX_BUTTON_TYPE(_IntEnumWithNameValidation):
    DEFAULT_SINGLE = 1
    DEFAULT_MULTI = 2
    MULTI_COST = 3
    LIMIT_SINGLE = 4
    LIMIT_MULTI = 5
    NORMAL_FREE = 6
    NORMAL_SINGLE = 7
    NORMAL_MULTI = 8
    STUB_A = 9
    STUB_B = 10
    STUB_C = 11
    FREE_SINGLE = 12
    FREE_MULTI = 13
    DEFAULT_TICKET_SINGLE = 14
    DEFAULT_TICKET_MULTI1 = 15
    DEFAULT_TICKET_MULTI2 = 16
    LIMIT_TICKET_SINGLE = 17
    LIMIT_TICKET_MULTI1 = 18
    LIMIT_TICKET_MULTI2 = 19


class SECRETBOX_ANIMATION_TYPE(_IntEnumWithNameValidation):
    DEFAULT_TYPE_A = 1
    DEFAULT_TYPE_B = 2
    SIMPLE = 3
    SELECT = 4
    BOX_TYPE_A = 5
    BOX_TYPE_B = 6
    DEFAULT_TYPE_C = 7


class SECRETBOX_STAMP_REWARD_TYPE(enum.IntEnum):
    ITEM = 1
    FIX_RARITY_ORIGINAL_PROB = 2
    FIX_PICK_UP_CONSTANT = 3
    COST = 4
    FIX_PICK_UP_ORIGINAL_PROB = 6
    ADDITIONAL_FIX_RARITY_CONSTANT = 7
    ADDITIONAL_FIX_PICK_UP_CONSTANT = 8


class EVOLUTION_BONUS_TYPE(enum.IntEnum):
    NORMAL = 1
    """EXP x1"""
    SUPER_SUCCESS = 2
    """EXP x1.5"""
    ULTRA_SUCCESS = 3
    """EXP x2"""


class NOTICE_FILTER_ID(enum.IntEnum):
    ALL = 0
    MAIN_STORY = 1
    SIDE_STORY = 2
    NEW_MEMBER = 3
    LIVE_CLEAR = 4
    EVENT_CLEAR = 5
    FRIENDS = 6
    UNKNOWN = 99


class UNIT_CATEGORY(enum.IntEnum):
    NORMAL = 0
    MATERIAL = 1
    SKILL_UP = 3
    REMOVABLE_SKILL_CAPACITY_UP = 4
    COSTUME = 5
    SYSTEM = 6


class FRIEND_STATUS(enum.IntEnum):
    OTHER = 0
    FRIEND = 1
    APPROVAL_WAIT = 2
    PENDING = 3


class LIVE_LIMITED_BONUS(enum.IntEnum):
    LP = 1
    """Value is multiplier."""
    UNIT = 2
    """Value is multiplier."""
    EXP = 3
    """Value is multiplier."""
    LOVE = 4
    """Value is multiplier."""
    GOLD = 5
    """Value is multiplier."""


class NORMAL_LIVE_BONUS(enum.IntEnum):
    SKILL_RATE_UP = 2010
    """Value is multiplier."""
    SCORE_UP = 2020
    """Value is multiplier."""
    PERFECT_SUPPORT = 2030
    """Value is number of uses."""
    DAMAGE_GUARD = 2040
    """Value is number of uses."""
    EXP_UP = 3010
    """Value is multiplier."""
    GOLD_UP = 3020
    """Value is multiplier."""
