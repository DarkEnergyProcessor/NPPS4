from .. import schema
from ... import const

live_effort_drops = [
    schema.LiveEffortRewardDrops(
        live_effort_point_box_spec_id=1,
        drops=[
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.SOCIAL_POINT, item_id=2, amount=100, weight=4),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.SOCIAL_POINT, item_id=2, amount=300, weight=3),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.GAME_COIN, item_id=3, amount=2000, weight=4),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.GAME_COIN, item_id=3, amount=10000, weight=3),
            *[
                schema.BaseItemWithWeight(add_type=const.ADD_TYPE.SCHOOL_IDOL_SKILL, item_id=i, weight=2)
                for i in range(1, 4)
            ],
        ],
    ),
    schema.LiveEffortRewardDrops(
        live_effort_point_box_spec_id=2,
        drops=[
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.SOCIAL_POINT, item_id=2, amount=100, weight=72),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.SOCIAL_POINT, item_id=2, amount=300, weight=54),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.GAME_COIN, item_id=3, amount=2000, weight=72),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.GAME_COIN, item_id=3, amount=10000, weight=54),
            *[
                schema.BaseItemWithWeight(add_type=const.ADD_TYPE.SCHOOL_IDOL_SKILL, item_id=i, weight=36)
                for i in range(1, 4)
            ],
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.EXCHANGE_POINT, item_id=2, weight=24),
            *[
                schema.BaseItemWithWeight(add_type=const.ADD_TYPE.SCHOOL_IDOL_SKILL, item_id=i, weight=3)
                for i in range(4, 16)
            ],
            *[
                schema.BaseItemWithWeight(add_type=const.ADD_TYPE.SCHOOL_IDOL_SKILL, item_id=i, weight=1)
                for i in range(16, 25)
            ],
        ],
    ),
    schema.LiveEffortRewardDrops(
        live_effort_point_box_spec_id=3,
        drops=[
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.SOCIAL_POINT, item_id=2, amount=100, weight=288),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.SOCIAL_POINT, item_id=2, amount=300, weight=216),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.GAME_COIN, item_id=3, amount=2000, weight=288),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.GAME_COIN, item_id=3, amount=10000, weight=216),
            *[
                schema.BaseItemWithWeight(add_type=const.ADD_TYPE.SCHOOL_IDOL_SKILL, item_id=i, weight=144)
                for i in range(1, 4)
            ],
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.EXCHANGE_POINT, item_id=2, weight=96),
            *[
                schema.BaseItemWithWeight(add_type=const.ADD_TYPE.SCHOOL_IDOL_SKILL, item_id=i, weight=12)
                for i in range(4, 16)
            ],
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=28, weight=8),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=29, weight=8),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=30, weight=8),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=379, weight=6),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=380, weight=6),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=381, weight=6),
            *[
                schema.BaseItemWithWeight(add_type=const.ADD_TYPE.SCHOOL_IDOL_SKILL, item_id=i, weight=4)
                for i in range(16, 28)
            ],
            *[
                schema.BaseItemWithWeight(add_type=const.ADD_TYPE.SCHOOL_IDOL_SKILL, item_id=i, weight=2)
                for i in range(28, 40)
            ],
            *[
                schema.BaseItemWithWeight(add_type=const.ADD_TYPE.SCHOOL_IDOL_SKILL, item_id=i, weight=1)
                for i in range(40, 547)
            ],
        ],
    ),
    schema.LiveEffortRewardDrops(
        live_effort_point_box_spec_id=4,
        drops=[
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.SOCIAL_POINT, item_id=2, amount=100, weight=144),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.SOCIAL_POINT, item_id=2, amount=300, weight=108),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.GAME_COIN, item_id=3, amount=2000, weight=144),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.GAME_COIN, item_id=3, amount=10000, weight=108),
            *[
                schema.BaseItemWithWeight(add_type=const.ADD_TYPE.SCHOOL_IDOL_SKILL, item_id=i, weight=72)
                for i in range(1, 4)
            ],
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.EXCHANGE_POINT, item_id=2, weight=48),
            *[
                schema.BaseItemWithWeight(add_type=const.ADD_TYPE.SCHOOL_IDOL_SKILL, item_id=i, weight=6)
                for i in range(4, 16)
            ],
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=28, weight=4),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=29, weight=4),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=30, weight=4),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=379, weight=3),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=380, weight=3),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=381, weight=3),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=382, weight=3),
            *[
                schema.BaseItemWithWeight(add_type=const.ADD_TYPE.SCHOOL_IDOL_SKILL, item_id=i, weight=2)
                for i in range(16, 28)
            ],
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=383, weight=1),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=384, weight=1),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=385, weight=1),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=386, weight=1),
            *[
                schema.BaseItemWithWeight(add_type=const.ADD_TYPE.SCHOOL_IDOL_SKILL, item_id=i, weight=2)
                for i in range(28, 40)
            ],
            *[
                schema.BaseItemWithWeight(add_type=const.ADD_TYPE.SCHOOL_IDOL_SKILL, item_id=i, weight=1)
                for i in range(40, 547)
            ],
        ],
    ),
    schema.LiveEffortRewardDrops(
        live_effort_point_box_spec_id=5,
        drops=[
            *[
                schema.BaseItemWithWeight(add_type=const.ADD_TYPE.SCHOOL_IDOL_SKILL, item_id=i, weight=72)
                for i in range(1, 4)
            ],
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.EXCHANGE_POINT, item_id=2, weight=48),
            *[
                schema.BaseItemWithWeight(add_type=const.ADD_TYPE.SCHOOL_IDOL_SKILL, item_id=i, weight=6)
                for i in range(4, 16)
            ],
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=28, weight=4),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=29, weight=4),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=30, weight=4),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=379, weight=3),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=380, weight=3),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=381, weight=3),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=382, weight=3),
            *[
                schema.BaseItemWithWeight(add_type=const.ADD_TYPE.SCHOOL_IDOL_SKILL, item_id=i, weight=3)
                for i in range(16, 28)
            ],
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=383, weight=1),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=384, weight=1),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=385, weight=1),
            schema.BaseItemWithWeight(add_type=const.ADD_TYPE.UNIT, item_id=386, weight=1),
            *[
                schema.BaseItemWithWeight(add_type=const.ADD_TYPE.SCHOOL_IDOL_SKILL, item_id=i, weight=2)
                for i in range(28, 40)
            ],
            *[
                schema.BaseItemWithWeight(add_type=const.ADD_TYPE.SCHOOL_IDOL_SKILL, item_id=i, weight=1)
                for i in range(40, 547)
            ],
        ],
    ),
]
