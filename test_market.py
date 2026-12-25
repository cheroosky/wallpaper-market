import io, json, tempfile, unittest
from pathlib import Path
from unittest import mock
import market

CARD = ('<a title="Rainy Street live wallpaper" href=/rainy-street> <figure><img src=/i/c/364x205/media/12/rainy-street.3840x2160.jpg width=364></figure>'
        ' <span class=ttl>Rainy &amp; Street</span> <span class=frm> 4K </span> </a>')


class Res(io.BytesIO):
    def __init__(self, data, kind="video/mp4", length=None):
        super().__init__(data)
        self.headers = {"Content-Type": kind, "Content-Length": str(len(data) if length is None else length)}


class Tests(unittest.TestCase):
    def test_list(self):
        cards, nxt = market.parse_list("<link href=https://motionbgs.com/tag:rain/2/ rel=next>" + CARD * 2)
        self.assertEqual(len(cards), 1)
        self.assertEqual((cards[0]["title"], cards[0]["id"], cards[0]["is4k"]), ("Rainy & Street", "12", True))
        self.assertEqual(cards[0]["preview"], "https://motionbgs.com/media/12/rainy-street.960x540.mp4")
        self.assertEqual(nxt, "https://motionbgs.com/tag:rain/2/")

    def test_details(self):
        d = market.parse_details("<a href=/dl/hd/12>HD (13.1Mb)</a>" + " " * 1600 + "<a href=/dl/4k/12>4K (24.8Mb)</a>")
        self.assertEqual([(x["quality"], x["size"]) for x in d], [("4K", "24.8 MB"), ("HD", "13.1 MB")])

    def test_only_the_site(self):
        for bad in ("http://motionbgs.com/x", "https://motionbgs.com.evil.example/x", "file:///etc/passwd"):
            with self.assertRaises(ValueError):
                market.fetch(bad)

    def test_download(self):
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.object(market, "fetch", return_value=Res(b"v" * 500)):
                f = market.download("u", "../../Bad Name", "4K", folder=d)
            self.assertEqual((f.parent, f.name, f.stat().st_size), (Path(d), "bad-name-4k.mp4", 500))
            for res in (Res(b"<html>", "text/html"), Res(b"v" * 10, length=99)):
                with mock.patch.object(market, "fetch", return_value=res), self.assertRaises(ValueError):
                    market.download("u", "other", "HD", folder=d)
            with mock.patch.object(market, "fetch", return_value=Res(b"v" * 10)), self.assertRaises(InterruptedError):
                market.download("u", "other", "HD", folder=d, cancelled=lambda: True)
            self.assertEqual([p.name for p in Path(d).iterdir()], ["bad-name-4k.mp4"])


if __name__ == "__main__":
    unittest.main()
