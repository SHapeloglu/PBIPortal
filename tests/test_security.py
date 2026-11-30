from pbikit.security import find_secret_keys, mask_secrets


def test_finds_key_names_only():
    text = 'Sql.Database("x", "y", [Password="abc"]); Server=a;Pwd=zzz;'
    assert find_secret_keys(text) == ["password", "pwd"]


def test_mask_removes_values_keeps_keys():
    text = 'Sql.Database("x", "y", [Password="abc"]); Server=a;Pwd=zzz;'
    masked = mask_secrets(text)
    assert "abc" not in masked
    assert "zzz" not in masked
    assert "Password=***" in masked
    assert "Server=a" in masked


def test_plain_text_untouched():
    text = 'let Kaynak = Sql.Database("sunucu", "db") in Kaynak'
    assert find_secret_keys(text) == []
    assert mask_secrets(text) == text


def test_handles_none_and_empty():
    assert find_secret_keys(None) == []
    assert mask_secrets(None) == ""
    assert mask_secrets("") == ""
