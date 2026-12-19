import base64
import re

from reproguard.capture import request_snapshot
from reproguard.config import ReproGuardConfig
from reproguard.redact import REDACTED, redact


def test_redacts_nested_keys_case_insensitively_and_unicode_lookalikes():
    value = {"nested": [{"PassWord": "plain", "pаssword": "lookalike"}]}

    cleaned, count = redact(value)

    assert cleaned == {"nested": [{"PassWord": REDACTED, "pаssword": REDACTED}]}
    assert count == 2


def test_redacts_deeply_nested_secret_key():
    cleaned, _ = redact({"a": {"b": [{"c": {"password": "deep-secret"}}]}})

    assert cleaned["a"]["b"][0]["c"]["password"] == REDACTED


def test_redacts_duplicate_form_and_header_values():
    snapshot = request_snapshot(
        {
            "method": "POST",
            "path": "/submit",
            "query_string": b"token=first&token=second",
            "headers": [
                (b"content-type", b"application/x-www-form-urlencoded"),
                (b"cookie", b"first-cookie"),
                (b"cookie", b"second-cookie"),
            ],
        },
        b"password=first-pass&password=second-pass&name=demo",
        truncated=False,
    )

    cleaned, _ = redact(snapshot)

    assert cleaned["query"]["token"] == REDACTED
    assert cleaned["headers"]["cookie"] == REDACTED
    assert cleaned["body"]["content"]["password"] == REDACTED
    assert cleaned["body"]["content"]["name"] == "demo"


def test_redacts_token_values_inside_innocent_fields():
    cleaned, count = redact({"note": "send Bearer abc.def.ghi to the service"})

    assert cleaned["note"] == f"send {REDACTED} to the service"
    assert count == 1


def test_redacts_jwt_and_aws_access_key_values():
    cleaned, count = redact({"note": "jwt=eyJabcdefgh.abcdefgh.abcdefgh key=AKIA1234567890ABCDEF"})

    assert "eyJabcdefgh" not in cleaned["note"]
    assert "AKIA1234567890ABCDEF" not in cleaned["note"]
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


def test_custom_pattern_can_be_a_regex_string():
    cleaned, _ = redact({"note": "private-ABC123"}, extra_patterns=(r"private-[A-Z0-9]+",))

    assert cleaned["note"] == f"{REDACTED}"


def test_redacts_sensitive_key_value_in_malformed_json_text():
    cleaned, count = redact('{"password":"malformed-json-secret", "items":')

    assert "malformed-json-secret" not in cleaned
    assert REDACTED in cleaned
    assert count == 1


def test_redacts_long_high_entropy_secret_in_an_innocent_value():
    secret = "Ab3dEf7hJk9Lm2NpQr4St6UvWx8Yz0AaBcDeFgHi"

    cleaned, count = redact({"note": f"correlation={secret}"})

    assert secret not in cleaned["note"]
    assert count == 1


def test_redacts_urlsafe_base64_encoded_credential():
    secret = base64.urlsafe_b64encode(b"authorization=Bearer hidden-token-value").decode()

    cleaned, _ = redact({"note": secret})

    assert cleaned["note"] == REDACTED


def test_redacts_base64_secret_even_when_decoded_bytes_are_not_utf8():
    secret = base64.b64encode(b"password=partial-secret\xff").decode("ascii")

    cleaned, _ = redact({"note": secret})

    assert cleaned["note"] == REDACTED


def test_config_normalizes_user_redaction_rules():
    config = ReproGuardConfig(extra_keys=["tax_id"], extra_patterns=[r"case-[A-Z]+"])

    cleaned, _ = redact(
        {"tax_id": "123", "description": "case-PRIVATE"},
        extra_keys=config.extra_keys,
        extra_patterns=config.extra_patterns,
    )

    assert cleaned == {"tax_id": REDACTED, "description": REDACTED}
