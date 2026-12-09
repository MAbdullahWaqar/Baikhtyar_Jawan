import pytest

from auth_validation import AuthError, clean_phone, phone_variants, validate_registration

GOOD = {
    "firstName": "Ayesha", "lastName": "Khan", "city": "Lahore", "phone": "0300-1234567",
    "cnic": "3520212345671", "email": " Ayesha@Example.com ", "password": "secret1",
}


def error_of(**changes):
    with pytest.raises(AuthError) as caught:
        validate_registration({**GOOD, **changes})
    return caught.value


def test_good_input_is_cleaned():
    clean = validate_registration(GOOD)
    assert clean["email"] == "ayesha@example.com"
    assert clean["phone"] == "03001234567"


@pytest.mark.parametrize("raw", ["0300 1234567", "+92 300 1234567", "923001234567", "3001234567", "0092-300-1234567"])
def test_every_common_phone_form_becomes_the_same_number(raw):
    assert clean_phone(raw) == "03001234567"


def test_stored_phone_variants_are_all_checked_for_duplicates():
    assert {"03001234567", "923001234567", "+923001234567", "3001234567"} <= set(phone_variants("03001234567"))


@pytest.mark.parametrize("phone", ["abc", "12345", "03001234567890123", "0300-12345x7", ""])
def test_bad_phone_numbers_are_rejected(phone):
    assert error_of(phone=phone).field == "phone"


@pytest.mark.parametrize("cnic", ["12345", "123456789012a", "0000000000000", "1111111111111", "0123456789012", "٣٥٢٠٢١٢٣٤٥٦٧١"])
def test_bad_cnics_are_rejected(cnic):
    assert error_of(cnic=cnic).code == "invalid_cnic"


@pytest.mark.parametrize("email", ["bad", "bad@", "@x.com", "a@b", "a b@x.com", "a@x..com", "a@@x.com", "x" * 65 + "@x.com"])
def test_bad_emails_are_rejected(email):
    assert error_of(email=email).field == "email"


@pytest.mark.parametrize("name", ["A1", "<script>", "-Ali", "", "x" * 51])
def test_bad_names_are_rejected(name):
    assert error_of(firstName=name).field == "firstName"


def test_urdu_and_punctuated_names_are_accepted():
    assert validate_registration({**GOOD, "firstName": "عائشہ", "lastName": "O'Neil-Smith Jr."})["firstName"] == "عائشہ"


def test_city_must_be_from_the_list():
    assert error_of(city="Atlantis").code == "invalid_city"


@pytest.mark.parametrize("password,code", [("abc", "password_too_short"), ("é" * 40, "password_too_long"), ("      ", "missing_field")])
def test_password_rules(password, code):
    assert error_of(password=password).code == code


def test_password_cannot_be_the_email_or_cnic():
    assert error_of(password="ayesha@example.com").code == "password_guessable"
    assert error_of(password="3520212345671").code == "password_guessable"


@pytest.mark.parametrize("field", ["firstName", "lastName", "city", "phone", "cnic", "email", "password"])
def test_missing_and_non_text_fields_are_rejected_without_crashing(field):
    assert error_of(**{field: None}).field == field
    assert error_of(**{field: 12345}).field == field


def test_non_object_body_is_rejected():
    with pytest.raises(AuthError):
        validate_registration(["not", "an", "object"])
