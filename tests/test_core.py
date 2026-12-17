import math

from whirl import formats, geometry as g
from whirl.engines.base import Engine
from whirl.registry import targets_for
from whirl.selection import parse_uri_list


def test_wheel_slices_clockwise_from_top():
    assert [g.slice_at(x, y, 4, 50, 150) for x, y in [(0, -100), (100, 0), (0, 100), (-100, 0)]] == [0, 1, 2, 3]
    assert g.slice_at(5, 5, 4, 50, 150) == g.HUB
    assert g.slice_at(300, 0, 4, 50, 150) is None


def test_every_angle_hits_the_nearest_slice():
    for n in range(1, 9):
        for deg in range(0, 360, 3):
            i = g.slice_at(*g.point_at(deg, 100), n, 50, 150)
            assert abs((deg - g.center_angle(i, n) + 180) % 360 - 180) <= g.span(n) / 2 + 1e-6


def test_clamp_keeps_wheel_on_screen():
    assert g.clamp(5, 5, 1920, 1080, 160) == (160, 160)
    assert g.clamp(1919, 1079, 1920, 1080, 160) == (1760, 920)


def test_detect_trusts_content_over_extension(png, tmp_path):
    fake = tmp_path / "aslinda.jpg"
    fake.write_bytes(png.read_bytes())
    assert formats.detect(fake).id == "png"
    unknown = tmp_path / "x.zzz"
    unknown.write_bytes(b"hello")
    assert formats.detect(unknown) is None


class Fake(Engine):
    def __init__(self, conv, ok, package="pkg"):
        self.conversions, self.ok, self.package, self.name = conv, ok, package, package

    def available(self):
        return self.ok


def test_targets_for_mixed_selection_and_missing_tools():
    e = [Fake({"png": frozenset({"jpg", "webp"}), "jpg": frozenset({"png", "webp"})}, True)]
    assert [t.fmt for t in targets_for({"png"}, e)] == ["jpg", "webp"]
    assert [t.fmt for t in targets_for({"png", "jpg"}, e)] == ["png", "jpg", "webp"]
    [t] = targets_for({"mp4"}, [Fake({"mp4": frozenset({"webm"})}, False, "ffmpeg")])
    assert not t.ready and t.missing == "ffmpeg"


def test_parse_uri_list():
    data = b"# comment\r\nfile:///home/u/iki%20kelime.png\r\nfile://localhost/tmp/%C3%A7.jpg\r\nhttps://x.org/a.png\r\n"
    assert [str(p) for p in parse_uri_list(data)] == ["/home/u/iki kelime.png", "/tmp/ç.jpg"]
