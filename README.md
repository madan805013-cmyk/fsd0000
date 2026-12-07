# FlavorGenie AI

Flask + SQLite food app: ingredient photo recognition (Gemini), AI recipe generation (Gemini), AI cooking video (Hugging Face), catalogue, saved recipes, favourites, weekly planner, nutrition, shopping list.

## Install
    python -m venv venv && source venv/bin/activate     # Windows: venv\Scripts\activate
    pip install -r requirements.txt
    cp .env.example .env     # then fill in keys
    python app.py            # http://127.0.0.1:5000

## API configuration
- `GEMINI_API_KEY` (from Google AI Studio) powers recipe generation and photo recognition. `GEMINI_MODEL` is configurable.
- `HUGGINGFACE_API_TOKEN` + `HF_VIDEO_MODEL` power video. Not every model is available on the free inference router; if the model is unsupported, loading, or times out, the recipe page shows the failure. It never shows a fake video.
- Keys are read server-side only. Nothing reaches the browser.

## Tests
    python -m unittest tests.test_app
Covers auth, CSRF, user isolation, recipe save/delete, favourites, shopping, planner, nutrition, invalid AI output, API failure, upload validation, video failure handling and DB migration with backup. The Gemini and Hugging Face calls are mocked or exercised as failures. **Live API calls have not been tested**; verify with your own keys.

## Database
SQLite, additive migration in `database.py`. If an existing DB is found, it is copied to `<db>.backup-<timestamp>` before the schema is applied; tables are never dropped. To upgrade an old project, set `DATABASE_PATH` to its `.db` file.

## 3D backgrounds
`static/js/bg.js` picks a theme per page (`home, auth, upload, ai, pasta, pizza, biryani, curry, salad, catalogue, favourites, planner, nutrition, shopping, profile`). Recipe pages map to a recipe theme from the title/ingredients. It loads Three.js and only the GLB files listed for that theme in `static/models/manifest.json`. **No GLB models are bundled** (they need to be licensed and downloaded, e.g. from Sketchfab/Poly Haven, optimised with `gltf-transform`). With an empty manifest, no WebGL, save-data, or reduced motion, the page shows the CSS gradient backdrop. It never draws placeholder spheres.

## Security
Hashed passwords (Werkzeug), CSRF tokens on all POSTs, ownership checks on every user query, upload re-encoding via Pillow, 5 MB limit, security headers. For production run behind gunicorn + HTTPS and set a fixed `SECRET_KEY` and `SESSION_COOKIE_SECURE`.
