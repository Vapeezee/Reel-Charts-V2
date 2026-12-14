# Reel Charts NSW — test release 2

## Deploy on GitHub Pages (public test only)
1. Extract ZIP. Create a new **public** GitHub repository with default branch main. GitHub Pages free hosting exposes this app and source code. Do not upload secrets or private fishing points. For private commercial deployment use authenticated hosting instead; not configured here.
2. Upload index.html, style.css, app.js, model.js, sw.js, manifest.json, icon.svg, data/ and scripts/ to repository root. The hidden `.github/workflows/publish.yml` must also be uploaded (create it manually in GitHub if drag/drop omits it). README optional.
3. In Settings → Pages, choose GitHub Actions as source. In Settings → Actions → General, permit workflow execution and read/write permissions if available.
4. Open Actions → Update ocean charts and publish → Run workflow → main. Inspect the logs. Successful run publishes charts and shows Pages URL in deployment output/Settings → Pages. Scheduled runs check four times daily, not a promise of four fresh observations. Public repository scheduled workflows can be disabled after inactivity.
5. Open the HTTPS Pages URL in Chrome on Samsung. Allow location on GPS tap. Use browser menu → Install app/Add to Home screen when offered. Reload once for service worker. Click Save offline charts, then enable airplane mode and reopen to check archive, GPS and waypoint export. Browser storage can be evicted. Online basemap and depth tiles are NOT downloaded; offline temperature grid still renders on a geographic coordinate map.

## Use
Choose any NSW region; pan/zoom. Timeline opens latest analysis; arrows/slider and play show up to 14 days (initial fetch 7) and up to 2 experimental projected days. Projection is relative to newest available analysis, not wall-clock date. If fewer than 3 compatible recent charts, no forecast appears. Tap for nearest-cell SST and gradient; white dots mark strong gradients. GPS gives distance from selected point; waypoints remain local and export GPX. No validated catch predictor or current advection. No chlorine/chlorophyll or current layer yet. Depth is optional online third-party tile service, not verified. No offline coast basemap. Not for navigation.

## Data and forecast
NASA JPL MUR v4.1 daily foundation SST via NOAA CoastWatch ERDDAP; sampled every fourth 0.01-degree point (~4 km). The updater fetches latest then missing past six days, retains up to 14 calendar days. It refuses empty grids and does not create synthetic live data. Data delays are possible. Trend projection uses latest and third-latest pixel temperatures divided by elapsed days, capped at ±0.75°C/day, requiring valid intermediate data. It is a simple extrapolation, not a physical ocean model or verified skill estimate. It may suggest warming/cooling but cannot reliably track translation of fronts. Compare projected maps with later analyses before relying on them.

## Verification
Node syntax checks and synthetic unit tests only; upstream network, GitHub deployment, mobile GPS, offline operation and depth tiles were not end-to-end tested in authoring environment. First workflow must succeed before real data appears. Review provider terms and attribution before selling. No paid service required for personal public testing within quotas. OpenStreetMap tile usage policy prohibits bulk downloading; this app does not download tiles in bulk.
