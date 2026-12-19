import base64
import re

from reproguard.redact import REDACTED, redact


def test_redacts_nested_keys_case_insensitively_and_unicode_lookalikes():
    value = {"nested": [{"PassWord": "plain", "pаssword": "lookalike"}]}

    cleaned, count = redact(value)

    assert cleaned == {"nested": [{"PassWord": REDACTED, "pаssword": REDACTED}]}
    assert count == 2


def test_redacts_token_values_inside_innocent_fields():
    cleaned, count = redact({"note": "send Bearer abc.def.ghi to the service"})

    assert cleaned["note"] == f"send {REDACTED} to the service"
    assert count == 1


def test_redacts_base64_encoded_credential_string():
    secret = base64.b64encode(b"password=example-secret").decode("ascii")

    cleaned, count = redact({"note": secret})

    assert cleaned["note"] == REDACTED
    assert count == 1


def test_custom_keys_and_patterns_are_applied():
    cleaned, _ = redact(
        {"ssn_number": "123", "note": "ref=ABC-123"},
        extra_keys=("ssn_number",),
        extra_patterns=(re.compile(r"ABC-\d+"),),
    )

    assert cleaned == {"ssn_number": REDACTED, "note": f"ref={REDACTED}"}


def test_redacts_sensitive_key_value_in_malformed_json_text():
    cleaned, count = redact('{"password":"malformed-json-secret", "items":')

    assert "malformed-json-secret" not in cleaned
    assert REDACTED in cleaned
    assert count == 1
