# Chico City Limits Boundary

`chico_city_limits.geojson` contains the single `LABEL = Chico` polygon feature
from Butte County/LAFCO's public **City Limits** GIS layer (layer 0).

- Source service: <https://gisportal.buttecounty.net/arcgis/rest/services/lafco/lafco/FeatureServer/0>
- Feature query: `LABEL = 'Chico'`
- Retrieved: 2026-11-24
- Geometry: MultiPolygon
- CRS: WGS 84 (EPSG:4326)
- Feature ID in source: 814

The previous `pilot_boundary` in `chico_downtown_pilot.gpkg` is a rectangular
downtown test extent. Use this city-limits file when segmenting the incorporated
jurisdiction.
