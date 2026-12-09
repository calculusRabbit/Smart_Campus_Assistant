import re
from datetime import date
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,  # restricts password display
    StrictBool,
    StringConstraints,
    field_validator,
    model_validator,
)

from models import Interest
from services.username_policy import (
    validate_display_name,
    validate_full_name,
    validate_student_username,
    weak_password_reason,
)


def normalize_email(value: str) -> str:
    value = value.lower()

    if re.fullmatch(r"^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z0-9\-]{2,}$", value) is None:
        raise ValueError(
            "email contains unsupported characters. "
            "Allowed characters: letters, digits, ., _, %, +, -."
        )
    return value


type AccountEmail = Annotated[EmailStr, AfterValidator(normalize_email)]


def check_new_password(value: SecretStr) -> SecretStr:
    password = value.get_secret_value()
    special = " !\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~"
    if not all(
        (
            any("A" <= c <= "Z" for c in password),
            any("a" <= c <= "z" for c in password),
            any("0" <= c <= "9" for c in password),
            any(c in special for c in password),
        )
    ):
        raise ValueError("Password requires uppercase, lowercase, digit and special character")

    reason = weak_password_reason(password)

    if reason:
        raise ValueError(reason)

    return value


type NewPassword = Annotated[
    SecretStr,
    Field(min_length=8, max_length=128),
    AfterValidator(check_new_password),
]


class SignupRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")  # reject extra JSON fiellds

    accepted_terms: StrictBool
    username: str = Field(
        min_length=5,
        max_length=30,
        pattern=r"^[A-Za-z0-9_,@!\-]+$",
    )
    first_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)
    ]
    last_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
    dob: date
    zipcode: str | None = Field(default=None, pattern=r"^[0-9]{5}(-[0-9]{4})?$")
    latitude_approx: float | None = Field(default=None, ge=-90, le=90, allow_inf_nan=False)
    longitude_approx: float | None = Field(default=None, ge=-180, le=180, allow_inf_nan=False)
    is_primary: bool
    majors: list[
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    ] = Field(default_factory=list, max_length=20)
    minors: list[
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    ] = Field(default_factory=list, max_length=20)
    password: NewPassword
    interests: list[Interest] = Field(default_factory=list, max_length=50)
    scorecard_id: int = Field(gt=0)
    captcha: str = Field(max_length=8192)

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        return validate_student_username(value)

    @field_validator("first_name", "last_name")
    @classmethod
    def validate_names(cls, value: str) -> str:
        return validate_display_name(value)

        password = value.get_secret_value()
        special = " !\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~"
        if not all(
            (
                any("A" <= c <= "Z" for c in password),
                any("a" <= c <= "z" for c in password),
                any("0" <= c <= "9" for c in password),
                any(c in special for c in password),
            )
        ):
            raise ValueError("Password requires uppercase, lowercase, digit and special character")
        return value

    @model_validator(mode="after")
    def validate_name_and_subjects(self) -> Self:
        validate_full_name(self.first_name, self.last_name)

        if len(set(self.majors)) != len(self.majors):
            raise ValueError("Each major can only be added once")

        if len({minor.casefold() for minor in self.minors}) != len(self.minors):
            raise ValueError("Each minor can only be added once")

        return self

        reason = weak_password_reason(
            self.password.get_secret_value(),
        )

        if reason:
            raise ValueError(reason)

        return self

    @model_validator(mode="after")
    def validate_location(self) -> Self:
        lat = self.latitude_approx
        lon = self.longitude_approx

        if (lat is None) != (lon is None):
            raise ValueError("Provide both coordinates")

        if self.zipcode is None and lat is None:
            raise ValueError("Provide a zipcode or browser location")

        if lat is not None and lon is not None:
            self.latitude_approx = round(lat, 2)
            self.longitude_approx = round(lon, 2)

        return self

    @field_validator("dob")
    @classmethod
    def validate_dob(cls, value: date) -> date:

        today = date.today()
        age = today.year - value.year
        if (today.month, today.day) < (value.month, value.day):
            age -= 1

        if value < date(1940, 1, 1) or age < 14:
            raise ValueError("DOB must be after 1939 and you must be at least 14")

        return value


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str = Field(min_length=5, max_length=30)
    password: SecretStr = Field(min_length=8, max_length=128)
    captcha: str | None = Field(default=None, max_length=8192)


class ReauthenticateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password: SecretStr = Field(min_length=8, max_length=128)


class DeactivateRequest(ReauthenticateRequest):
    captcha: str = Field(max_length=8192)


class ChangePasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: SecretStr = Field(min_length=8, max_length=128)
    new_password: NewPassword


class ResetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str = Field(min_length=5, max_length=30)
    captcha: str = Field(max_length=8192)


class ResetConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=20, max_length=200)
    new_password: NewPassword
