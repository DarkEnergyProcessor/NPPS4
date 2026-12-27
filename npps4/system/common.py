import collections.abc
import functools

import pydantic

from . import item_model
from . import live_model
from . import scenario_model
from . import unit_model
from .. import idol
from .. import util

from typing import Any, Callable, Hashable, cast

AnyItem = unit_model.AnyUnitItem | scenario_model.ScenarioItem | live_model.LiveItem | item_model.Item


class BeforeAfter[_T](pydantic.BaseModel):
    before: _T
    after: _T


class BaseRewardInfo(pydantic.BaseModel):
    game_coin: int
    game_coin_reward_box_flag: bool


class ItemCount(pydantic.BaseModel):
    item_id: int
    amount: int


class TimestampMixin(pydantic.BaseModel):
    server_timestamp: int = pydantic.Field(default_factory=util.time)


class CenterUnitInfo(unit_model.CostumeMixin):
    unit_id: int
    level: int
    love: int
    rank: int
    display_rank: int
    smile: int
    cute: int
    cool: int
    is_love_max: bool
    is_rank_max: bool
    is_level_max: bool
    unit_skill_exp: int
    removable_skill_ids: list[int]
    unit_removable_skill_capacity: int


async def get_cached[T: Hashable, U](
    context: idol.BasicSchoolIdolContext,
    key: str,
    id: T,
    miss: Callable[[idol.BasicSchoolIdolContext, T], collections.abc.Awaitable[U]],
    /,
):
    result: U | None = context.get_cache(key, id)

    if result is None:
        result = await miss(context, id)
        context.set_cache(key, id, result)

    return result


def context_cacheable(cache_key: str | None = None):
    """Decorator to allow caching result based on current idol context."""

    def wrap0[F: Callable[[idol.BasicSchoolIdolContext, Any], collections.abc.Awaitable[object]]](f: F) -> F:
        k = cache_key if cache_key is not None else f.__name__

        @functools.wraps(f)
        async def wrap(context: idol.BasicSchoolIdolContext, identifier: Hashable, /) -> object:
            return await get_cached(context, k, identifier, f)

        return cast(F, wrap)

    return wrap0
