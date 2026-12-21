# Проверки длин текста, координат, IP и идентификаторов

import math
import sys
from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.validators import validate_ipv46_address

NAME_MAX = 100
LABEL_MAX = 100
DESCRIPTION_MAX = 2000


def validate_name(value: str) -> None:
    length = len((value or "").strip())
    if length == 0:
        raise ValidationError("Укажите название.", code="blank")
    if length > NAME_MAX:
        raise ValidationError(f"Название не длиннее {NAME_MAX} символов.", code="too_long")


def validate_label(value: str) -> None:
    if len((value or "").strip()) > LABEL_MAX:
        raise ValidationError(f"Подпись не длиннее {LABEL_MAX} символов.", code="too_long")


def validate_description(value: str) -> None:
    if len((value or "").strip()) > DESCRIPTION_MAX:
        raise ValidationError(f"Описание не длиннее {DESCRIPTION_MAX} символов.", code="too_long")


def validate_coordinate(value: float) -> None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValidationError("Координата должна быть числом.", code="invalid")
    if abs(value) > sys.float_info.max or not math.isfinite(value):
        raise ValidationError("Координата должна быть конечным числом.", code="not_finite")


def validate_ip(value: str) -> None:
    try:
        validate_ipv46_address(value)
    except ValidationError as error:
        raise ValidationError(
            "Введите корректный IPv4 или IPv6 адрес.", code="invalid_ip"
        ) from error


def parse_uuid(value: str) -> UUID:
    try:
        return UUID(str(value))
    except (ValueError, TypeError, AttributeError) as error:
        raise ValidationError("Некорректный идентификатор.", code="invalid_id") from error
