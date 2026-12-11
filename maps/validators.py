# Проверки длин текста и координат

import math

from django.core.exceptions import ValidationError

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
        raise ValidationError(
            f"Описание не длиннее {DESCRIPTION_MAX} символов.", code="too_long"
        )


def validate_coordinate(value: float) -> None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValidationError("Координата должна быть числом.", code="invalid")
    if not math.isfinite(value):
        raise ValidationError("Координата должна быть конечным числом.", code="not_finite")