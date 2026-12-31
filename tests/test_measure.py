import unittest
from formula_kit import measure as m
from formula_kit.fetch import caption_choice


def vids(*views):
    return [{"title": "t", "views": v, "duration": 60} for v in views]


class Measure(unittest.TestCase):
    def test_word_timed_captions(self):
        d = {"events": [{"tStartMs": 1000, "segs": [{"utf8": "hello"}, {"utf8": " world", "tOffsetMs": 500}]},
                        {"tStartMs": 1500, "segs": [{"utf8": "\n"}]}, {"tStartMs": 0}]}
        self.assertEqual(m.words_from_json3(d), [(1.0, "hello"), (1.5, "world")])

    def test_line_timed_captions_are_spread(self):
        d = {"events": [{"tStartMs": 0, "dDurationMs": 4000, "segs": [{"utf8": "a b c d"}]}]}
        self.assertEqual([t for t, _ in m.words_from_json3(d)], [0, 1, 2, 3])

    def test_shots(self):
        s = m.shots([10, 40], 60)
        self.assertEqual((s["cuts"], s["cuts_per_minute"], s["median_shot"], s["longest_shot"], s["cuts_first_30s"]), (2, 2.0, 20, 30, 1))

    def test_movement(self):
        self.assertEqual(m.movement([9, 0, 0, 9]), {"changed_share": 0.5, "longest_still": 2})
        self.assertIsNone(m.movement([]))

    def test_peaks_skip_opening_and_neighbours(self):
        h = [{"start_time": i, "end_time": i + 1, "value": 0.1} for i in range(100)]
        h[0]["value"], h[50]["value"], h[51]["value"], h[80]["value"] = 1, .9, .8, .7
        self.assertEqual([p["start"] for p in m.replay_peaks(h, 2)], [50, 80])
        self.assertEqual(m.replay_peaks(None), [])

    def test_groups_never_overlap(self):
        for n in range(0, 9):
            w, l = m.split_groups([{"id": i, "views": i} for i in range(n)])
            self.assertFalse({v["id"] for v in w} & {v["id"] for v in l})
        self.assertEqual(m.split_groups(vids(5)), ([], []))

    def test_small_groups_never_marked(self):
        c = m.compare_groups([{"title": "5 ways", "duration": 1}] * 7, [{"title": "x", "duration": 1}] * 7)
        self.assertFalse(any(r["differs"] for r in c["titles"]))
        c = m.compare_groups([{"title": "5 ways", "duration": 1}] * 8, [{"title": "x", "duration": 1}] * 8)
        self.assertEqual([r["feature"] for r in c["titles"] if r["differs"]], ["number"])

    def test_turning_point(self):
        t = m.turning_point(vids(*[10] * 6, *[100] * 6))
        self.assertEqual((t["index"], t["ratio"]), (6, 10.0))
        self.assertIsNone(m.turning_point(vids(*[10] * 12)))
        self.assertIsNone(m.turning_point(vids(1, 100)))

    def test_links(self):
        self.assertEqual(m.links_in("see (https://a.co/x)."), ["https://a.co/x"])
        self.assertEqual(m.classify_link("https://www.skool.com/x"), "membership")
        self.assertEqual(m.classify_link("https://github.com/sponsors/x"), "donation")
        self.assertEqual(m.classify_link("https://github.com/x/y"), "free download")

    def test_caption_choice(self):
        self.assertEqual(caption_choice({"language": "ja", "subtitles": {"en": []}, "automatic_captions": {"en": [], "ja-orig": []}}), ("ja-orig", True))
        self.assertEqual(caption_choice({"language": "en", "subtitles": {"en-GB": []}}), ("en-GB", False))
        self.assertEqual(caption_choice({}), (None, None))


if __name__ == "__main__":
    unittest.main()
