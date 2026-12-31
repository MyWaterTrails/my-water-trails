# My Water Trails

My Water Trails is a planning and decision-support product for recreational paddlers. It brings environmental conditions, route context, launch and landing information, and trip-planning tools into one clear experience.

My Water Trails interprets the evidence. The paddler makes the decision.

## Current focus

The current product focus is the NYC Harbor MVP, including:

- Dashboard and location-based condition summaries
- Map, launches, landings, and relevant paddling places
- Trip planning and saved trips
- Route library
- Currents, wind, weather, water, and other environmental data
- Planning alerts and pre-departure monitoring

The product does not provide a go/no-go decision, declare a route safe, or replace paddling judgment, training, official forecasts, charts, or local knowledge.

## Project status

Early product definition, research, UX design, and prototype development. The application technology and production architecture have not yet been selected.

## Documentation

- [Product documentation](docs/product/README.md)
- [Research documentation](docs/research/README.md)
- [Design documentation](docs/design/README.md)
- [Contributing](CONTRIBUTING.md)
- [Security](SECURITY.md)

## The app

The NYC Harbor testing build of My Water Trails (Explore). Not for navigation.

- `src/`: source (plain JavaScript modules); `src/data/` data adapters, `src/ui/` interface.
- `index.html`: the built, self-contained page. Rebuild with `node tools/build.mjs`; `node tools/build.mjs --check` confirms it matches the source.
- `tools/notice_review.mjs`: Coast Guard notices whose card leaves something out, for a person to look at each week, and which cards change when the reading rules do.
- `tests/`: browser tests with local fixture data (Playwright, Python), for example `python3 tests/explore_test.py`.

Live sources: NOAA CO-OPS (currents, tides, water temperature), NOAA harbor model NYOFS, NOAA National Blend of Models (hourly rain), NWS api.weather.gov (grid forecast, hourly text, alerts), NDBC buoy 44065 via NERACOOS ERDDAP, OpenFreeMap and OpenStreetMap basemap, MapLibre GL JS. Data prepared by MWT's scheduled jobs is published from the `my-water-trails-data` repository.

## How changes are made

`main` is the app. Each change is made on one short-lived branch, reviewed, merged into `main`, then deleted.

## Private information

Do not commit API keys, credentials, tokens, personal data, or private location data. Keep local secrets in ignored environment files such as `.env.local`. See [SECURITY.md](SECURITY.md) for details.
