import pytest

from mediacenter import main


def test_main_prints_hello(capsys: pytest.CaptureFixture[str]) -> None:
    main()
    assert capsys.readouterr().out == "Hello from mediacenter!\n"
