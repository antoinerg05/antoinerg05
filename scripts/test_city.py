"""python3 -m unittest discover -s scripts"""

import datetime
import unittest

import build_city
from voxel import World, outline


def days(*counts):
    start = datetime.date(2026, 1, 4)
    return [(start + datetime.timedelta(i), n) for i, n in enumerate(counts)]


class Stats(unittest.TestCase):
    def test_a_day_off_ends_the_streak(self):
        s = build_city.stats(days(1, 2, 0, 5, 1, 3))
        self.assertEqual((s["active"], s["longest"], s["current"]), (5, 3, 3))

    def test_an_empty_today_does_not_end_the_streak(self):
        self.assertEqual(build_city.stats(days(0, 4, 4, 0))["current"], 2)

    def test_busiest_day(self):
        date, count = build_city.stats(days(1, 9, 3))["best"]
        self.assertEqual((date.isoformat(), count), ("2026-01-05", 9))


class Heights(unittest.TestCase):
    def test_height_grows_with_the_count_and_days_off_stay_flat(self):
        h = [build_city.floors(n) for n in (0, 1, 5, 50, 500, 5000)]
        self.assertEqual(h[0], 0)
        self.assertEqual(h, sorted(set(h)))

    def test_the_peak_gets_the_last_green(self):
        self.assertEqual(build_city.level(816, 816), 3)
        self.assertEqual(build_city.level(1, 1), 3)
        self.assertEqual(build_city.level(0, 816), 0)


class Payload(unittest.TestCase):
    def test_an_api_error_never_draws_an_empty_city(self):
        for bad in ({"errors": [{"message": "no"}]}, {"data": {"user": None}}, {"data": None}):
            with self.assertRaises(ValueError):
                build_city.parse(bad)

    def test_quiet_and_partial_years_still_draw(self):
        for weeks in ([days(*[0] * 7)], [days(*[0] * 7), days(1, 2)]):
            for mobile in (False, True):
                self.assertIn("<svg", build_city.draw("dark", 3, weeks, mobile))


class Renderer(unittest.TestCase):
    def test_one_voxel_is_a_hexagon(self):
        w = World()
        w.put(0, 0, 0, "#ffffff")
        tris = w.visible()
        self.assertEqual(len(tris), 6)
        self.assertEqual(outline(tris).count("m") + outline(tris).count("M"), 1)

    def test_hidden_voxels_are_never_drawn(self):
        w = World()
        w.box(0, 0, 0, 3, 3, 3, "#ffffff")
        self.assertNotIn((1, 1, 1), {p for p, _ in w.visible().values()})


if __name__ == "__main__":
    unittest.main()
