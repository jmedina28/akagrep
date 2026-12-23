import bz2
import gzip
import io
import lzma
import os
import zipfile
from pathlib import Path

import pytest

from akagrep.files import read_lines, walk

TEXT = "caf\u00e9 10.1.2.3\nsecond\n"


def read(data):
    return list(read_lines(io.BufferedReader(io.BytesIO(data))))


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16", "utf-32"])
def test_the_encoding_is_recognised(encoding):
    assert read(TEXT.encode(encoding)) == ["caf\u00e9 10.1.2.3", "second"]


def test_other_encodings_lose_letters_but_not_numbers():
    assert read(TEXT.encode("latin-1")) == ["caf\ufffd 10.1.2.3", "second"]


def test_every_kind_of_line_ending_works():
    assert read(b"a\r\nb\nc\rd") == ["a", "b", "c", "d"]
    assert read(b"") == []


def test_the_caller_can_close_the_file_before_the_end():
    file = io.BufferedReader(io.BytesIO(b"a\nb\n"))
    lines = read_lines(file)
    assert next(lines) == "a"
    file.close()
    lines.close()


def test_a_file_that_grows_is_read_up_to_its_old_end(tmp_path):
    path = tmp_path / "results.txt"
    path.write_text("old\n" * 5000, encoding="utf-8")
    with path.open("rb") as file, path.open("a", encoding="utf-8") as results:
        lines = []
        for line in read_lines(file, path.stat().st_size):
            lines.append(line)
            results.write("new\n" * 10)
            results.flush()
    assert lines.count("old") == 5000
    assert len(lines) < 50_000


def as_zip(data):
    file = io.BytesIO()
    with zipfile.ZipFile(file, "w") as archive:
        archive.writestr("app.log", data)
    return file.getvalue()


def as_lzma(data):
    return lzma.compress(data, format=lzma.FORMAT_ALONE)


@pytest.mark.parametrize(
    "compress", [gzip.compress, bz2.compress, lzma.compress, as_lzma, as_zip], ids=str
)
def test_compressed_files_do_not_look_like_empty_ones(compress):
    with pytest.raises(OSError, match="compressed"):
        read(compress(TEXT.encode()))


@pytest.mark.parametrize(
    "start",
    [b"\x1f\x9d\x90p", b"\x28\xb5\x2f\xfd\x24", b"\x04\x22\x4d\x18\x64", b"7z\xbc\xaf\x27\x1c"],
    ids=["compress", "zstd", "lz4", "7z"],
)
def test_other_compressed_files_are_known_by_their_start(start):
    with pytest.raises(OSError, match="compressed"):
        read(start + b"\0\x01\n")


@pytest.fixture
def folder(tmp_path):
    for name in ["b.log", "a/2.log", "a/.hidden", "a/b/1.log"]:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).touch()
    return tmp_path


def names(folder, on_error=pytest.fail):
    """Return the names below a folder. Only files that would be read have no slash at the end."""
    paths = [
        path.relative_to(folder).as_posix() + ("" if is_file else "/")
        for path, is_file in walk(folder, on_error)
    ]
    assert paths[0] == "./"
    return paths[1:]


def test_folders_are_searched_to_the_bottom_in_order(folder):
    (folder / "empty").mkdir()
    assert names(folder) == [
        "a/",
        "a/.hidden",
        "a/2.log",
        "a/b/",
        "a/b/1.log",
        "b.log",
        "empty/",
    ]


@pytest.mark.skipif(os.name != "nt", reason="needs the devices of Windows")
def test_a_file_that_is_called_like_a_device_is_reported(folder):
    errors = []
    monkey = folder / "a" / "nul"
    with open(f"\\\\?\\{monkey}", "wb") as file:  # noqa: PTH123, a Path would mean the device
        file.write(b"10.1.2.3")
    try:
        assert "a/nul/" in names(folder, errors.append)
        assert "device" in str(errors[0])
    finally:
        os.remove(f"\\\\?\\{monkey}")  # noqa: PTH107


def test_a_path_can_be_a_file_or_a_device(folder):
    for path in (folder / "b.log", Path(os.devnull)):
        assert list(walk(path, pytest.fail)) == [(path, True)]


def test_links_are_followed_once(folder):
    try:
        (folder / "a/b/up").symlink_to(folder, target_is_directory=True)
        (folder / "a/link.log").symlink_to(folder / "b.log")
        (folder / "a/nowhere").symlink_to(folder / "missing")
    except OSError:
        pytest.skip("this system does not allow links")
    assert names(folder) == [
        "a/",
        "a/.hidden",
        "a/2.log",
        "a/b/",
        "a/b/1.log",
        "a/b/up/",
        "a/link.log",
        "a/nowhere/",
        "b.log",
    ]


def test_a_missing_path_is_reported(tmp_path):
    errors = []
    assert list(walk(tmp_path / "missing", errors.append)) == [(tmp_path / "missing", False)]
    assert isinstance(errors[0], FileNotFoundError)


@pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0, reason="needs permissions that work")
def test_files_and_folders_without_permission_are_reported(folder):
    (folder / "a/b").chmod(0o444)  # the names can be read, the files cannot
    errors = []
    try:
        assert names(folder, errors.append)[3:5] == ["a/b/", "a/b/1.log/"]
    finally:
        (folder / "a/b").chmod(0o755)
    assert [error.errno for error in errors] == [13]
