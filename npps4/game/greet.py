import pydantic

from .. import idol
from ..config import config
from ..system import greet
from ..system import user


class GreetUserRequest(pydantic.BaseModel):
    to_user_id: int
    message: str
    replied_notice_id: int | None = None


class GreetDeleteRequest(pydantic.BaseModel):
    mail_notice_id: int
    is_send_mail: bool = False


@idol.register("greet", "user")
async def greet_user(context: idol.SchoolIdolUserParams, request: GreetUserRequest) -> None:
    current_user = await user.get_current(context)
    target_user = await user.get(context, request.to_user_id)
    if target_user is None:
        raise idol.error.by_code(idol.error.ERROR_CODE_FRIEND_USER_NOT_EXISTS)

    message = request.message.strip()
    if not message or len(message.translate(str.maketrans("", "", " \n　"))) > 69:
        raise idol.error.by_code(idol.error.ERROR_CODE_GREET_INVALID_CHARACTOR)
    if any(ord(c) < 32 and c != "\n" for c in message):
        raise idol.error.by_code(idol.error.ERROR_CODE_UNAVAILABLE_WORDS)
    if await config.contains_badwords(message, context):
        raise idol.error.by_code(idol.error.ERROR_CODE_NG_WORDS)

    if not await greet.send(context, current_user, target_user, message, request.replied_notice_id):
        raise idol.error.by_code(idol.error.ERROR_CODE_LIB_ERROR)


@idol.register("greet", "delete")
async def greet_delete(context: idol.SchoolIdolUserParams, request: GreetDeleteRequest) -> None:
    current_user = await user.get_current(context)
    if not await greet.delete(context, current_user, request.mail_notice_id, request.is_send_mail):
        raise idol.error.by_code(idol.error.ERROR_CODE_LIB_ERROR)
