"""The tag tables of build_map_bg.py: what becomes a help point, a road, a piece of land. No pyosmium, no data."""
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_map_bg as b


class Tags(unittest.TestCase):
    def test_help_points_take_upstreams_class_names(self):
        self.assertEqual(b.poi_class({"amenity": "hospital"}), "hospital")
        self.assertEqual(b.poi_class({"amenity": "toilets"}), "toilet")
        self.assertEqual(b.poi_class({"amenity": "townhall"}), "town_hall")
        self.assertEqual(b.poi_class({"shop": "bicycle"}), "bicycle_shop")
        self.assertEqual(b.poi_class({"natural": "spring"}), "spring")
        self.assertIsNone(b.poi_class({"amenity": "restaurant"}))

    def test_a_bus_shelter_is_not_a_shelter(self):
        self.assertIsNone(b.poi_class({"amenity": "shelter"}))
        self.assertIsNone(b.poi_class({"amenity": "shelter", "shelter_type": "public_transport", "name": "Спирка"}))
        self.assertEqual(b.poi_class({"amenity": "shelter", "shelter_type": "basic_hut"}), "shelter")
        self.assertEqual(b.poi_class({"amenity": "shelter", "name": "Заслон Орлово гнездо"}), "shelter")

    def test_only_a_communication_tower_is_kept(self):
        self.assertEqual(b.poi_class({"man_made": "tower", "tower:type": "communication"}), "comms_tower")
        self.assertIsNone(b.poi_class({"man_made": "tower", "tower:type": "observation"}))

    def test_roads(self):
        self.assertEqual(b.road_class({"highway": "motorway"}), "motorway")
        self.assertEqual(b.road_class({"highway": "track", "tracktype": "grade3"}), "track_grade3")
        self.assertEqual(b.road_class({"highway": "track"}), "track")
        self.assertIsNone(b.road_class({"highway": "bus_stop"}))

    def test_land_and_water(self):
        self.assertEqual(b.land_class({"natural": "water", "water": "reservoir"}), ("water", "reservoir", 7))
        self.assertEqual(b.land_class({"natural": "wood"})[:2], ("land", "green"))
        self.assertEqual(b.land_class({"boundary": "national_park"}), ("land", "park", 8))
        self.assertIsNone(b.land_class({"landuse": "construction"}))

    def test_every_kept_class_has_a_bulgarian_name(self):
        self.assertFalse(b.bm.POI_KEEP - set(b.KIND_BG))
        self.assertFalse(set(b.PLACE_RANK) - set(b.KIND_BG))


if __name__ == "__main__":
    unittest.main()
