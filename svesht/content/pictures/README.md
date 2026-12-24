# Step-by-step drawings

Свещ's own pictures for the guides (D33). Each one stands under the line of the guide it shows. They are licensed CC BY 4.0, like the guide texts (owner, 2026-12-24).

- `draw.py` draws every picture from plain shapes and writes `<name>.svg`. Change a drawing there, then run it.
- `pictures.json` pairs a picture with one line of a guide, word for word. One picture may serve lines in several guides.
- `../../pipeline/pictures.py` puts the pictures into the pages (`make_library.py` for the app, `build_site.py` for the site) and holds their colours, for the screen and for a black-and-white printout.

```bash
python3 svesht/content/pictures/draw.py --sheet /tmp/pictures.html   # rewrite the .svg files and make one page to look at
python3 -m unittest svesht/pipeline/test_pictures.py
```

## Rules

- A picture shows only what its line says. It adds no advice, no number and no step. Where the sources disagree and the guide is silent (the doorway in an earthquake), draw nothing.
- Original work only: nothing traced or copied from an institution's leaflet, video or pictogram set.
- No text in a picture and no colour of its own. The only number ever drawn is 112, as strokes.
- Where the guide names no direction (which way a valve turns), draw none: show the result instead.
- Meaning must survive without colour: "do not" is a cross in a circle, "keep away" or "go this way" an arrow. Look at the sheet in print preview before committing.
- No protected emblems (the red cross): the first-aid kit is a white cross on green.
- When a guide's line changes, the build stops until `pictures.json` has the new wording, so look at the picture again: does it still show what the line says?
- Health guides (first aid, injuries) get drawings only after someone with medical training has checked them.
