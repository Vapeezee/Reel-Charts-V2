# Reel Charts NSW — V8 chartplotter-style depth bands and rolling composites
Extract ZIP and upload contents to existing main branch. Keep all existing data/ files. Replace .github/workflows/publish.yml (hidden folder) manually if needed. Run Update ocean charts and publish in Actions. Refresh site; if old UI remains close installed app and reload in Chrome. 

Independent SST colors, 0.5°C temperature lines, stale-data hatching, depth contours and depth color shading; zoom-adaptive vector depth contours with labels at zoom 9+. Map zoom to 17, but ETOPO grid remains ~400–460m; interpolation is not a new survey. Structure relief and slope layers retained. Native source and live server not changed. Basemap tiles are online only. NOAA ETOPO not for navigation. 

Rolling latest valid pixel observations persist in data/rolling.json with per-cell timestamps. Noon composites carry earlier known readings; unknown water remains blank. Forecast matching excludes observations older than 24h and remains an experimental regional translation; it can be unavailable if coverage or matching is poor. Existing historical raw archive is limited to 48 hours; new persistent rolling chart carries older values. Hatching starts at 24h relative to frame timestamp. 

Tests: JS syntax, Python compile, synthetic rolling carry/age, contour interpolation. Live satellite feed, browser rendering, mobile performance and GitHub deployment not tested here. Existing data must be kept. No guarantee of fine surveyed detail or commercial basemap rights.

V8: depth bands from cream shallow water to dark blue offshore, with a separate depth legend. SST automatically disables depth colors without losing the user preference; switch SST off to restore depth colors. Depth contours remain independent. The seabed data resolution is unchanged. No proprietary Simrad imagery or code used.
