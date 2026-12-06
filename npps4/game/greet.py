import pydantic

from . import models
from .. import const
from .. import idol
from .. import util
from ..db import main
from ..system import common
from ..system import friend
from ..system import unit
from ..system import unit_model
from ..system import user

from typing import Literal


class GreetUserRequest(pydantic.BaseModel):
    to_user_id: int
    message: str
    replied_notice_id: int | None = None


class GreetDeleteRequest(pydantic.BaseModel):
    mail_notice_id: int
    is_send_mail: bool


@idol.register("greet", "user")
async def greet_user(context: idol.SchoolIdolUserParams, request: GreetUserRequest) -> None:
    util.stub("greet", "user", request)
    pass


@idol.register("greet", "delete")
async def greet_delete(context: idol.SchoolIdolUserParams, request: GreetDeleteRequest) -> None:
    util.stub("greet", "delete", request)
    pass
