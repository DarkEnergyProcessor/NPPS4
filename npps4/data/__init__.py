import dataclasses
import pathlib

import yaml

from . import merger
from . import schema
from .. import util
from ..system import item_model

from typing import Callable, ClassVar, TYPE_CHECKING

# This import is last to reduce lag when editing this file in VS Code.
if TYPE_CHECKING:

    class baseline:
        server_data: ClassVar[schema.SerializedServerData]

else:
    from . import baseline


@dataclasses.dataclass
class ServerData:
    json_schema_link: str | None
    badwords: set[str]
    achievement_reward: dict[int, list[item_model.BaseItem]]
    live_unit_drop_chance: schema.LiveUnitDropChance
    common_live_unit_drops: list[schema.LiveUnitDrop]
    live_specific_live_unit_drops: dict[int, list[schema.LiveUnitDrop]]
    live_effort_drops: dict[int, list[schema.BaseItemWithWeight]]
    secretbox_data: dict[int, schema.SecretboxData]
    serial_codes: list[schema.SerialCode]
    sticker_shop: list[schema.StickerShop]


def ensure_no_conflict[T: schema.HasIDString, E: Exception](
    items: list[T], exc_type: Callable[[str], E] = Exception, /
):
    ids: dict[int, str] = {}
    for item in items:
        item_id = item._internal_id
        if item_id in ids:
            raise exc_type(
                f"conflict item id string between '{item.id_string}' and '{ids[item_id]}' (id number is {item_id})"
            )
        ids[item_id] = item.id_string
    return items


def _load_serverdata(serialized_data: schema.SerializedServerData):
    return ServerData(
        json_schema_link=serialized_data.json_schema_link,
        badwords=serialized_data.badwords,
        achievement_reward=dict((k.achievement_id, k.rewards) for k in serialized_data.achievement_reward),
        live_unit_drop_chance=serialized_data.live_unit_drop_chance,
        common_live_unit_drops=serialized_data.common_live_unit_drops,
        live_specific_live_unit_drops=dict(
            (d.live_setting_id, d.drops) for d in serialized_data.live_specific_live_unit_drops
        ),
        live_effort_drops=dict((d.live_effort_point_box_spec_id, d.drops) for d in serialized_data.live_effort_drops),
        secretbox_data={sb.secretbox_id: sb for sb in ensure_no_conflict(serialized_data.secretbox_data)},
        serial_codes=serialized_data.serial_codes,
        sticker_shop=ensure_no_conflict(serialized_data.sticker_shop),
    )


server_data: ServerData = _load_serverdata(baseline.server_data.model_copy(deep=True))
_last_override_mtime: int | None = None


def get() -> ServerData:
    from ..config import config

    global server_data, _last_override_mtime

    override_path = pathlib.Path(config.get_data_directory()) / config.CONFIG_DATA.main.server_data_override
    try:
        override_mtime = override_path.stat().st_mtime_ns
    except FileNotFoundError:
        override_mtime = None

    if override_mtime != _last_override_mtime:
        try:
            serialized_data = baseline.server_data.model_copy(deep=True)
            if override_mtime is not None:
                try:
                    override_text = override_path.read_text(encoding="utf-8")
                except FileNotFoundError:
                    override_mtime = None
                else:
                    override = yaml.safe_load(override_text)
                    if override is not None:
                        override_data = merger.SerializedServerDataDiff.model_validate(
                            override, by_alias=True, by_name=False
                        )
                        merger.merge(serialized_data, override_data)

            for sb in serialized_data.secretbox_data:
                print(sb.id_string, sb._internal_id)
            new_server_data = _load_serverdata(serialized_data)
            server_data = new_server_data
            _last_override_mtime = override_mtime
        except Exception as e:
            util.log("Cannot load new data, using old data for now", severity=util.logging.ERROR, e=e)

    return server_data
