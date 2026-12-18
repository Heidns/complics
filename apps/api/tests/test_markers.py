from complics_api.ingest.markers import alpha_key, candidate_keys, num_key, roman_key


def test_numeric_insertions_follow_their_base() -> None:
    assert num_key("1A").is_next_after(num_key("1"))
    assert num_key("2").is_next_after(num_key("1A"))
    assert num_key("3").gap_after(num_key("1")) == 1


def test_alpha_insertions() -> None:
    assert alpha_key("aa").is_next_after(alpha_key("a"))
    assert alpha_key("b").is_next_after(alpha_key("aa"))


def test_roman_values_and_insertions() -> None:
    iv = roman_key("iv")
    assert iv is not None and iv.base == 4
    ia = roman_key("ia")
    i = roman_key("i")
    assert ia is not None and i is not None and ia.is_next_after(i)


def test_ambiguous_tokens_have_both_readings() -> None:
    types = {k.type for k in candidate_keys("i")}
    assert types == {"roman", "alpha"}
    assert {k.type for k in candidate_keys("I")} == {"uroman", "upper"}
