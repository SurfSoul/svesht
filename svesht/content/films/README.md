# Свещ's own short films

One film per guide that has step-by-step drawings (D36): the drawings of `../pictures/pictures.json` one after another, each with the guide's own sentence, then 112. Licensed CC BY 4.0, like the texts and the drawings.

- `make_films.py --out <folder>` makes `svesht-film-<guide>.mp4`, `.jpg` and `.vtt`. It needs Node with Playwright and ffmpeg on the computer that makes the films; the app needs neither.
- `make_films.py --register` prints the films' entries for `../videos/videos.json`. Run it and replace them there after a guide's title, drawings or lines change, then make the films again.
- `built/` holds the silent films as made, so the next steps need neither Node nor Playwright. Make them again into it after a change.
- `voice_films.py` gives them a Bulgarian voice on the owner's computer (D38): `.venv/bin/python svesht/content/films/voice_films.py own-earthquake` for one, no name for all. The spoken films go to `~/Desktop/svesht-films`.
- `frames.js` draws the frames in a browser from local files.

Rules: a film says only what its guide says, in the guide's words. No number, step or advice is added. The last frame shows 112. A voice, when there is one, is listened to in full before the film ships.
