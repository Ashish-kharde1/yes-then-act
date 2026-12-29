from importlib.metadata import version

import yes_then_act


def test_package_is_installed() -> None:
    assert yes_then_act.__doc__
    assert version("yes-then-act")
