# Проверки валидаторов

import pytest
from django.core.exceptions import ValidationError

from maps.validators import (
    validate_coordinate,
    validate_description,
    validate_label,
    validate_name,
)


@pytest.mark.parametrize("value", ["", "   ", "\t\n", None])
def test_name_rejects_blank(value):
    with pytest.raises(ValidationError):
        validate_name(value)


@pytest.mark.parametrize("value", ["А", "  А  ", "я" * 100, "  " + "я" * 100 + "  "])
def test_name_accepts_valid(value):
    validate_name(value)


def test_name_rejects_too_long():
    with pytest.raises(ValidationError):
        validate_name("я" * 101)


@pytest.mark.parametrize("value", ["", "  ", "я" * 2000])
def test_description_accepts_valid(value):
    validate_description(value)


def test_description_rejects_too_long():
    with pytest.raises(ValidationError):
        validate_description("я" * 2001)


@pytest.mark.parametrize("value", ["", "ETH 1/0/24", "я" * 100])
def test_label_accepts_valid(value):
    validate_label(value)


def test_label_rejects_too_long():
    with pytest.raises(ValidationError):
        validate_label("я" * 101)


@pytest.mark.parametrize("value", [0, -12.5, 1e308, 1000000])
def test_coordinate_accepts_finite(value):
    validate_coordinate(value)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_coordinate_rejects_non_finite(value):
    with pytest.raises(ValidationError):
        validate_coordinate(value)


@pytest.mark.parametrize("value", ["12", None, True, [1]])
def test_coordinate_rejects_non_number(value):
    with pytest.raises(ValidationError):
        validate_coordinate(value)
