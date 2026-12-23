from gpf_validation.core.auth import resolve_authcfg


def test_explicit_choice_wins():
    assert resolve_authcfg("aaa", "bbb", ["aaa", "bbb"]) == "aaa"


def test_stale_choice_falls_back_to_official_plugin():
    assert resolve_authcfg("old", "new", ["new", "autre"]) == "new"


def test_no_setting_needed_when_official_plugin_is_connected():
    assert resolve_authcfg("", "new", ["new"]) == "new"


def test_nothing_usable():
    assert resolve_authcfg("old", "", ["autre"]) == ""
    assert resolve_authcfg(None, None, []) == ""
