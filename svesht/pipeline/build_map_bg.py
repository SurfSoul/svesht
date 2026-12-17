#!/usr/bin/env python3
"""Build Свещ's offline map of Bulgaria from an OpenStreetMap extract.

  python3 svesht/pipeline/build_map_bg.py bulgaria-latest.osm.pbf --data ~/SveshtData --as-of 2026-12-16

Input: the Bulgaria .osm.pbf from Geofabrik (download.geofabrik.de/europe/bulgaria.html), fetched by a person; this
script never touches the network. Output, under <data>/derived/geo/, is what the app already reads for a region
(the same files tools/build_region_es.py makes): national.sqlite (features and help points), places.sqlite (the
place finder), an empty map.sqlite, national-status.json, socal-cells.json, and <data>/map-set.json.

Upstream's builders read Geofabrik's GeoPackage; this one reads the raw extract, so the tags are turned into the
same layer and class names here (tools/build_map.py: ROAD_Z, LANDUSE_KEEP, PLACE_Z, POI_KEEP). Geometry packing,
zoom levels and the schema are upstream's own functions, imported, so the server draws the result unchanged.

Needs pyosmium (a build-time dependency upstream already has, tools/build_coast.py). Nothing else outside the
standard library. Map data © OpenStreetMap contributors, ODbL 1.0; the credit goes into the map's metadata.
"""
import argparse
import json
import os
import shutil
import sqlite3
import sys
import time
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools import build_map as bm  # noqa: E402

BOX = (22.3487, 41.2268, 29.1882, 44.2178)   # Bulgaria in packaging/europe-countries.json: west, south, east, north
CREDIT = "© OpenStreetMap contributors (ODbL 1.0)"
PLACE_SCHEMA = """CREATE TABLE place(id INTEGER PRIMARY KEY, name TEXT, kind TEXT, detail TEXT, lat REAL, lon REAL, rank INTEGER, source TEXT);
  CREATE VIRTUAL TABLE place_fts USING fts5(name, detail, content='place', content_rowid='id', tokenize='unicode61');"""
PLACE_RANK = {"city": 1, "town": 2, "village": 3, "hamlet": 4, "suburb": 5}   # as tools/build_places_region.py sorts

# OpenStreetMap tag -> the class name upstream's map uses (Geofabrik's fclass). Only classes in bm.POI_KEEP are kept.
POI_TAGS = {
    "amenity": {"toilets": "toilet", "townhall": "town_hall"},
    "shop": {"bicycle": "bicycle_shop"},
    "man_made": {}, "tourism": {}, "natural": {}, "leisure": {},
}
# what the place finder shows beside a name
KIND_BG = {"city": "град", "town": "град", "village": "село", "hamlet": "махала", "suburb": "квартал", "locality": "местност",
           "island": "остров", "county": "община", "region": "област", "farm": "стопанство",
           "hospital": "болница", "clinic": "поликлиника", "doctors": "лекар", "pharmacy": "аптека", "chemist": "дрогерия",
           "dentist": "зъболекар", "veterinary": "ветеринар", "fire_station": "пожарна", "police": "полиция",
           "drinking_water": "чешма", "water_tower": "водна кула", "water_works": "водна станция", "fountain": "фонтан",
           "toilet": "тоалетна", "shelter": "заслон", "community_centre": "читалище", "town_hall": "кметство",
           "school": "училище", "library": "библиотека", "supermarket": "супермаркет", "convenience": "магазин",
           "doityourself": "строителен магазин", "hardware": "железария", "garden_centre": "градински център",
           "post_office": "поща", "camp_site": "къмпинг", "wastewater_plant": "пречиствателна станция",
           "comms_tower": "телекомуникационна кула", "spring": "извор", "park": "парк", "courthouse": "съд",
           "embassy": "посолство", "nursing_home": "дом за възрастни", "kindergarten": "детска градина",
           "college": "колеж", "university": "университет", "bicycle_shop": "веломагазин", "car_repair": "автосервиз",
           "fuel": "бензиностанция", "beach": "плаж"}
WATER_LINES = {"river", "stream", "canal", "drain"}
RAIL = {"rail", "light_rail", "subway", "tram", "narrow_gauge", "funicular", "monorail"}
NATURAL_LAND = {"wood": "forest", "scrub": "scrub", "heath": "heath", "grassland": "grass"}
LEISURE_LAND = {"park": "park", "recreation_ground": "recreation_ground", "garden": "park"}


def poi_class(tags):
    """The help-point class of a tagged thing, or None. A bus shelter is not a shelter (tools/build_places_region.py)."""
    for key, rename in POI_TAGS.items():
        v = tags.get(key)
        if not v:
            continue
        cls = rename.get(v, v)
        if key == "man_made" and v == "tower":
            cls = "comms_tower" if tags.get("tower:type") == "communication" else None
        if cls == "shelter":
            kind = tags.get("shelter_type")
            if not (kind in ("weather_shelter", "basic_hut") or (tags.get("name") and not kind)):
                cls = None
        if cls in bm.POI_KEEP:
            return cls
    return None


def road_class(tags):
    cls = tags.get("highway")
    if cls == "track":
        grade = tags.get("tracktype", "")
        return "track_" + grade if grade in ("grade1", "grade2", "grade3", "grade4", "grade5") else "track"
    return cls if cls in bm.ROAD_Z else None


def land_class(tags):
    """(layer, class, lowest zoom) of an area, or None."""
    nat, use, leisure = tags.get("natural"), tags.get("landuse"), tags.get("leisure")
    if nat == "water" or use in ("reservoir", "basin") or tags.get("waterway") == "riverbank":
        return "water", tags.get("water") or "water", 7
    if nat == "wetland":
        return "wet", "wetland", 7
    if nat == "beach":
        return "beach", "beach", 10
    if leisure == "nature_reserve" or tags.get("boundary") in ("protected_area", "national_park"):
        return "land", "park", 8
    key = use if use in bm.LANDUSE_KEEP else NATURAL_LAND.get(nat) or LEISURE_LAND.get(leisure)
    if key in bm.LANDUSE_KEEP:
        return "land", bm.LANDUSE_KEEP[key], 9
    return None


def line(way):
    out = []
    for n in way.nodes:
        if n.location.valid():
            out += [n.lon, n.lat]
    return out if len(out) >= 4 else None


def rings(area):
    out = []
    for outer in area.outer_rings():
        for ring in (outer, *area.inner_rings(outer)):
            flat = []
            for n in ring:
                flat += [n.lon, n.lat]
            if len(flat) >= 8:
                out.append(flat)
    return out


def build(pbf, national, as_of, source):
    import osmium   # here, so --help and the tests of the tag tables need no pyosmium
    t0 = time.time()
    national.executescript("PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;" + bm.MAP_SCHEMA)
    count = {"feat": 0, "poi": 0}
    places = []

    def add(layer, cls, name, minz, parts):
        parts = [p for p in parts if p]
        if not parts:
            return
        count["feat"] += 1
        national.execute("INSERT INTO feat VALUES (?,?,?,?,?,?)", (count["feat"], layer, cls, name, minz, bm.pack(parts)))
        national.execute("INSERT INTO feat_idx VALUES (?,?,?,?,?,?,?)", (count["feat"], *bm.bbox(parts), minz, 30))

    def poi(cls, name, lon, lat):
        count["poi"] += 1
        national.execute("INSERT INTO poi VALUES (?,?,?,?,?)", (count["poi"], cls, name, lon, lat))

    for o in osmium.FileProcessor(str(pbf)).with_locations().with_areas():
        tags = o.tags
        if not len(tags):
            continue
        if o.is_node():
            name, kind = tags.get("name"), tags.get("place")
            if name and kind in bm.PLACE_Z:
                z = bm.PLACE_Z[kind]
                pop = (tags.get("population") or "").replace(" ", "")
                if kind in ("city", "town") and pop.isdigit() and int(pop) > 300000:
                    z = 5
                add("place", kind, name, z, [[o.lon, o.lat]])
                places.append((name, kind, " ".join(dict.fromkeys(v for v in (tags.get("name:en"), tags.get("int_name")) if v)), o.lat, o.lon))   # the Latin spelling, so „Plovdiv“ finds Пловдив
            cls = poi_class(tags)
            if cls and cls not in ("park", "beach"):   # those two are areas; a lone node of one is a label, not a place to go
                poi(cls, name, o.lon, o.lat)
        elif o.is_way():
            if tags.get("area") == "yes":
                continue
            cls = road_class(tags)
            if cls:
                add("road", cls, tags.get("name") or tags.get("ref"), bm.ROAD_Z.get(cls, 15), [line(o)])
            elif tags.get("waterway") in WATER_LINES:
                add("waterway", tags["waterway"], tags.get("name"), 10 if tags["waterway"] == "river" else 13, [line(o)])
            elif tags.get("railway") in RAIL and tags.get("service") is None:
                add("rail", tags["railway"], tags.get("name"), 10 if tags["railway"] == "rail" else 13, [line(o)])
        elif o.is_area():
            try:
                parts = rings(o)
            except Exception:   # a broken multipolygon in the extract: skip it, as upstream's reader does
                continue
            if not parts:
                continue
            box = bm.bbox(parts)
            if tags.get("building") and tags["building"] != "no":
                add("bldg", "building", None, 15, [bm.simplify(parts[0], 0.000002)])
            else:
                land = land_class(tags)
                if land:
                    layer, cls, base = land
                    add(layer, cls, tags.get("name"), bm.area_z(*box, base), [bm.simplify(p, 0.00001) for p in parts])
            cls = poi_class(tags)
            if cls:
                poi(cls, tags.get("name"), (box[0] + box[1]) / 2, (box[2] + box[3]) / 2)
            if count["feat"] % 200000 == 0:
                national.commit()
    national.execute("CREATE INDEX poi_cls ON poi(cls, lon, lat)")
    meta = {"source": source, "data_as_of": as_of, "credit": CREDIT, "bounds": ",".join(str(v) for v in BOX),
            "built": time.strftime("%Y-%m-%dT%H:%M:%S"),
            # what the map's side panel lists (server.py map_info reads it): Bulgarian, and only what is really here
            "datasets": json.dumps([
                {"label": "Улици, сгради, реки, язовири и населени места в България (OpenStreetMap)", "status": f"Данни към {as_of}"},
                {"label": "Болници, аптеки, полиция, пожарни, чешми и заслони (OpenStreetMap)", "status": "Показват се при приближаване"},
                {"label": "Имена на населени места", "status": "За търсенето на място"}], ensure_ascii=False)}
    national.executemany("INSERT INTO meta VALUES (?,?)", meta.items())
    national.commit()
    print(f"{count['feat']} features, {count['poi']} help points, {len(places)} places, {round(time.time() - t0)} s", flush=True)
    return count["feat"], places, meta


def build_places(national, dest, places):
    with closing(sqlite3.connect(dest)) as db, db:
        db.executescript(PLACE_SCHEMA)
        add = "INSERT INTO place(name,kind,detail,lat,lon,rank,source) VALUES (?,?,?,?,?,?,?)"
        for name, kind, other, lat, lon in places:
            db.execute(add, (name, KIND_BG.get(kind, kind), other or "България", lat, lon, PLACE_RANK.get(kind, 6), "OpenStreetMap"))
        for cls, name, lon, lat in national.execute("SELECT cls,name,lon,lat FROM poi WHERE name<>''"):
            db.execute(add, (name, KIND_BG.get(cls, cls.replace("_", " ")), "България", lat, lon, 7, "OpenStreetMap"))
        db.execute("INSERT INTO place_fts(place_fts) VALUES ('rebuild')")


def install_member(name):
    """The files this script owns in derived/geo; SQLite side files and anything else there are not the map set's."""
    return name in ("national.sqlite", "places.sqlite", "map.sqlite", "national-status.json", "socal-cells.json")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pbf", type=Path, help="the Bulgaria .osm.pbf extract")
    ap.add_argument("--data", type=Path, required=True, help="the data folder the app opens (holds library-data/ and derived/)")
    ap.add_argument("--as-of", required=True, help="date of the extract, YYYY-MM-DD")
    args = ap.parse_args()
    if not args.pbf.is_file():
        sys.exit(f"{args.pbf}: no such file")
    geo = args.data / "derived" / "geo"
    geo.mkdir(parents=True, exist_ok=True)
    # Build beside the live files and swap in only a finished map: a run that is stopped or fails (no pyosmium, a bad
    # extract, Ctrl-C) must leave the map the app already shows as it was. The first version deleted it up front.
    work = geo / ".building"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir()
    source = f"OpenStreetMap via Geofabrik, {args.pbf.name}"
    try:
        with closing(sqlite3.connect(work / "national.sqlite")) as national:
            features, places, meta = build(args.pbf, national, args.as_of, source)
            layers = {r[0] for r in national.execute("SELECT DISTINCT layer FROM feat")}
            if not {"road", "bldg", "place"} <= layers or not national.execute("SELECT 1 FROM poi LIMIT 1").fetchone():
                sys.exit("the extract lacks roads, buildings, places or help points; the map already in the folder is untouched")
            build_places(national, work / "places.sqlite", places)
        with closing(sqlite3.connect(work / "map.sqlite")) as empty, empty:   # tiles need the base schema beside the national layer
            empty.executescript(bm.MAP_SCHEMA)
            empty.executemany("INSERT INTO meta VALUES (?,?)", meta.items())
        (work / "national-status.json").write_text(json.dumps({"state": "complete", "stage": "ready", "features": features}))
        (work / "socal-cells.json").write_text("[]")
        for f in sorted(work.iterdir()):   # national.sqlite, the big one the app reads most, goes in the middle of a quick run of renames
            os.replace(f, geo / f.name)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    shutil.rmtree(geo / "tilecache", ignore_errors=True)   # tiles the app drew from the map before this one
    files = {p.relative_to(args.data).as_posix(): p.stat().st_size for p in sorted(geo.iterdir()) if p.is_file() and install_member(p.name)}
    info = {"name": "eu-bg", "title": "България", "country": "BG", "bounds": BOX, "credit": CREDIT, "data_as_of": args.as_of,
            "files": files, "bytes": sum(files.values())}
    (args.data / "map-set.json").write_text(json.dumps(info, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"files": files, "bytes": info["bytes"]}, indent=1))


if __name__ == "__main__":
    main()
