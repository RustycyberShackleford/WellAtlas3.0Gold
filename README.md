
# WellAtlas 3.0 — Gold Style (Request Pack)
* Visuals/flow match 2.9 gold; implements:
  - Site dropdown filters map & auto-fit
  - Add Site by clicking map (prefills lat/lon)
  - Job notes sortable by date
  - Wallpaper background
  - Header: WellAtlas 3.0 (no author tag)
  - Stylish buttons
  - Customers → Sites → Jobs navigation
  - Customer/Job share links (view-only portals)
* Start: `gunicorn app:app --bind 0.0.0.0:$PORT --timeout 120`
* Env: `MAPTILER_KEY` (MapTiler API key).
