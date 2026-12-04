import pytest
from pydantic import ValidationError

from auth_models import SignupRequest


@pytest.fixture
def signup_data():
    return dict(
        username="student_1",
        first_name="Test",
        last_name="Student",
        dob="2000-01-01",
        zipcode="67260",
        password="Goodpass1!",
        scorecard_id=1,
        captcha="test",
        is_primary=True,
    )


@pytest.mark.parametrize("username", ["abcde", "a" * 30, "ab_,@!-9"])
def test_valid_usernames(signup_data, username):
    SignupRequest(**(signup_data | {"username": username}))


@pytest.mark.parametrize(
    "username", ["abcd", "a" * 31, "some.name", "ab cd", "éabcd", "xAdMiNx", "SYSTEM_1", "aLeRt99"]
)
def test_invalid_usernames(signup_data, username):
    with pytest.raises(ValidationError):
        SignupRequest(**(signup_data | {"username": username}))


@pytest.mark.parametrize("password", ["Aa1!xxxx", "Aa1!" + "x" * 124])
def test_valid_password_boundaries(signup_data, password):
    SignupRequest(**(signup_data | {"password": password}))


@pytest.mark.parametrize(
    "password",
    ["Aa1!xxx", "Aa1!" + "x" * 125, "lowercase1!", "UPPERCASE1!", "NoDigits!!", "NoSpecial123"],
)
def test_invalid_passwords(signup_data, password):
    with pytest.raises(ValidationError):
        SignupRequest(**(signup_data | {"password": password}))


@pytest.mark.parametrize("special", " !\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~")
def test_each_allowed_special(signup_data, special):
    SignupRequest(**(signup_data | {"password": "Abcdef1" + special}))


def test_location_instead_of_zip(signup_data):
    request = SignupRequest(
        **(
            signup_data
            | {"zipcode": None, "latitude_approx": 37.6872, "longitude_approx": -97.3301}
        )
    )
    assert request.latitude_approx == 37.69
    assert request.longitude_approx == -97.33


@pytest.mark.parametrize(
    "location",
    [
        {},
        {"latitude_approx": 37},
        {"latitude_approx": 91, "longitude_approx": 0},
        {"latitude_approx": 0, "longitude_approx": float("nan")},
    ],
)
def test_missing_or_invalid_location(signup_data, location):
    with pytest.raises(ValidationError):
        SignupRequest(**(signup_data | {"zipcode": None} | location))


def test_optional_subjects_and_nonprimary(signup_data):
    request = SignupRequest(**(signup_data | {"is_primary": False}))
    assert request.majors == request.minors == []
    assert request.is_primary is False


@pytest.mark.parametrize(
    "field",
    ["first_name", "last_name", "dob", "scorecard_id", "is_primary"],
)
def test_required_profile_fields(signup_data, field):
    del signup_data[field]
    with pytest.raises(ValidationError):
        SignupRequest(**signup_data)


@pytest.mark.parametrize(
    "username",
    [
        "smartcampus",
        "Smart_Assistant",
        "campus-assistant",
        "SM4RT_C4MPUS",
        "$m@rt_c@mpus",
        "s_m_a_r_t_c_a_m_p_u_s",
        "SmartCampusAssistant",
        "ssmmaarrtt_ccaampus",
        "support_42",
    ],
)
def test_username_cannot_mix_product_words_or_use_reserved_words(signup_data, username):
    with pytest.raises(ValidationError):
        SignupRequest(**(signup_data | {"username": username}))


@pytest.mark.parametrize("username", ["smart_cookie", "campus_life", "my_assistant", "assistant_7"])
def test_one_product_word_is_fine_in_a_username(signup_data, username):
    SignupRequest(**(signup_data | {"username": username}))


@pytest.mark.parametrize(
    "name",
    ["Admin", "ADMIN Smith", "S Y S T E M", "4dmin", "@dmin", "Administrator", "Notification"]
    + ["Moderator", "Sm4rt Campus", "Smart-Campus", "\u0430dmin"],
)
@pytest.mark.parametrize("field", ["first_name", "last_name"])
def test_names_cannot_be_reserved_or_product_words(signup_data, field, name):
    with pytest.raises(ValidationError):
        SignupRequest(**(signup_data | {field: name}))


@pytest.mark.parametrize("name", ["Padmini", "Smart", "Campus", "Assistant", "Sysoev", "Jos\u00e9"])
@pytest.mark.parametrize("field", ["first_name", "last_name"])
def test_ordinary_names_are_allowed(signup_data, field, name):
    SignupRequest(**(signup_data | {field: name}))


@pytest.mark.parametrize(
    ("first", "last"),
    [("Smart", "Campus"), ("sm4rt", "c@mpus"), ("Campus", "Assist4nt"), ("Smart", "Assistant")],
)
def test_first_and_last_name_together_cannot_mix_product_words(signup_data, first, last):
    with pytest.raises(ValidationError):
        SignupRequest(**(signup_data | {"first_name": first, "last_name": last}))


def test_degree_level_and_program_are_no_longer_accepted_fields(signup_data):
    for field in ("degree_level", "program"):
        with pytest.raises(ValidationError):
            SignupRequest(**(signup_data | {field: "x"}))


def test_majors_and_minors_cannot_repeat(signup_data):
    SignupRequest(**(signup_data | {"majors": ["1107:3", "5202:3"], "minors": ["Music", "Art"]}))

    with pytest.raises(ValidationError):
        SignupRequest(**(signup_data | {"majors": ["1107:3", "1107:3"]}))

    with pytest.raises(ValidationError):
        SignupRequest(**(signup_data | {"minors": ["Music", "music"]}))


@pytest.mark.parametrize(
    "password",
    ["Password_123", "P@ssw0rd!1", "Qwerty123!", "Welcome1!x", "Student_99!", "Xx_student_1_Yy9"],
)
def test_common_passwords_are_rejected(signup_data, password):
    with pytest.raises(ValidationError):
        SignupRequest(**(signup_data | {"password": password}))


@pytest.mark.parametrize("password", ["Zebra!Moon42", "Tr0ub4dor&3x", "Correct-Horse-9-Battery"])
def test_unpredictable_passwords_are_fine(signup_data, password):
    SignupRequest(**(signup_data | {"password": password}))
