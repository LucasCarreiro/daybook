import os
import stat
from pathlib import Path

import pytest

from daybook import config
from daybook.config import ConfigError


@pytest.mark.parametrize("raw", ["1", "true", "TRUE", " yes ", "on"])
def test_env_flag_true_words(raw):
    assert config.env_flag({"X": raw}, "X") is True


@pytest.mark.parametrize("raw", ["0", "false", "No", "off", ""])
def test_env_flag_false_words(raw):
    assert config.env_flag({"X": raw}, "X", default=True) is False


def test_env_flag_missing_uses_default():
    assert config.env_flag({}, "X") is False
    assert config.env_flag({}, "X", default=True) is True


def test_env_flag_rejects_other_words():
    with pytest.raises(ConfigError, match="X must be one of"):
        config.env_flag({"X": "maybe"}, "X")


def test_env_list_splits_and_trims():
    assert config.env_list({"H": " a.example , b.example,, "}, "H", []) == ["a.example", "b.example"]


def test_env_list_default_when_missing_or_blank():
    assert config.env_list({}, "H", ["x"]) == ["x"]
    assert config.env_list({"H": "  "}, "H", ["x"]) == ["x"]


def test_env_list_returns_a_copy_of_the_default():
    default = ["x"]
    result = config.env_list({}, "H", default)
    result.append("y")
    assert default == ["x"]


def test_env_int_reads_and_checks_range():
    assert config.env_int({"N": " 30 "}, "N", 15, 1, 200) == 30
    assert config.env_int({}, "N", 15, 1, 200) == 15
    with pytest.raises(ConfigError, match="whole number"):
        config.env_int({"N": "ten"}, "N", 15, 1, 200)
    with pytest.raises(ConfigError, match="between 1 and 200"):
        config.env_int({"N": "0"}, "N", 15, 1, 200)


def test_time_zone_default_and_valid():
    assert config.time_zone({}) == "UTC"
    assert config.time_zone({"DAYBOOK_TIME_ZONE": "America/Sao_Paulo"}) == "America/Sao_Paulo"


@pytest.mark.parametrize("name", ["Mars/Olympus", "../etc/passwd"])
def test_time_zone_rejects_unknown_names(name):
    with pytest.raises(ConfigError, match="not a known time zone"):
        config.time_zone({"DAYBOOK_TIME_ZONE": name})


def test_first_weekday():
    assert config.first_weekday({}) == 0
    assert config.first_weekday({"DAYBOOK_WEEK_STARTS": "Sunday"}) == 6
    with pytest.raises(ConfigError, match="monday or sunday"):
        config.first_weekday({"DAYBOOK_WEEK_STARTS": "friday"})


def test_default_data_dir_on_linux_uses_xdg(tmp_path):
    assert config.default_data_dir({"XDG_DATA_HOME": str(tmp_path)}, "linux") == tmp_path / "daybook"


def test_default_data_dir_on_linux_without_xdg():
    assert config.default_data_dir({}, "linux") == Path.home() / ".local" / "share" / "daybook"


def test_default_data_dir_on_windows():
    found = config.default_data_dir({"LOCALAPPDATA": "C:/Users/ana/AppData/Local"}, "win32")
    assert found == Path("C:/Users/ana/AppData/Local") / "daybook"
    assert config.default_data_dir({}, "win32") == Path.home() / "AppData" / "Local" / "daybook"


def test_data_dir_prefers_the_variable(tmp_path):
    assert config.data_dir({"DAYBOOK_DATA_DIR": str(tmp_path / "x")}) == tmp_path / "x"


def test_data_dir_expands_home():
    assert config.data_dir({"DAYBOOK_DATA_DIR": "~/journal"}) == Path.home() / "journal"


def test_secret_key_from_environment(tmp_path):
    key = "k" * 40
    assert config.secret_key({"DAYBOOK_SECRET_KEY": key}, tmp_path) == key
    assert not (tmp_path / config.SECRET_FILE_NAME).exists()


def test_secret_key_from_environment_must_be_long(tmp_path):
    with pytest.raises(ConfigError, match="at least 32"):
        config.secret_key({"DAYBOOK_SECRET_KEY": "short"}, tmp_path)


def test_secret_key_is_generated_once_and_kept(tmp_path):
    folder = tmp_path / "data"
    first = config.secret_key({}, folder)
    second = config.secret_key({}, folder)
    assert first == second
    assert len(first) >= 50
    stored = folder / config.SECRET_FILE_NAME
    assert stored.read_text().strip() == first


@pytest.mark.skipif(os.name == "nt", reason="POSIX permissions")
def test_generated_secret_key_is_private(tmp_path):
    config.secret_key({}, tmp_path)
    mode = stat.S_IMODE((tmp_path / config.SECRET_FILE_NAME).stat().st_mode)
    assert mode == 0o600


def test_short_stored_key_is_an_error(tmp_path):
    (tmp_path / config.SECRET_FILE_NAME).write_text("tiny\n")
    with pytest.raises(ConfigError, match="shorter than 32"):
        config.secret_key({}, tmp_path)


def test_secret_keys_differ_between_folders(tmp_path):
    assert config.secret_key({}, tmp_path / "a") != config.secret_key({}, tmp_path / "b")
