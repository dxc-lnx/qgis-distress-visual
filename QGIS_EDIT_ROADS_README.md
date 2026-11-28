# Divide or Delete Road Sections in QGIS

Use this guide to manually split a road section at a chosen point or remove an unwanted
road feature from the generated `chico_city_limits_roads` layer.

## Divide a road section

1. In the **Layers** panel, select `chico_city_limits_roads`.
2. Click **Toggle Editing** (pencil) to start editing.
3. Choose **Split Features** from the Digitizing toolbar. If the button is not visible,
   enable it with **View → Toolbars → Digitizing Toolbar**.
4. Click on the map to draw a cut line across the road where the new segment should begin.
   The cut must cross the road line completely. Right-click to finish the cut.
5. If QGIS shows an attribute form, accept it. Confirm the original line is now two
   features, then save with **Save Layer Edits** (disk icon) or click the pencil and
   confirm saving.

Splitting preserves the existing attributes on the resulting features. Recalculate
`length_m` for both new features if accurate lengths are needed: open the attribute table,
select a feature, open **Field Calculator**, choose **Update existing field → `length_m`**,
check **Only update selected feature(s)**, and use:

```qgis
length(transform($geometry, 'EPSG:4326', 'EPSG:26910'))
```

Repeat for the other new feature.

## Delete a road section

1. In the **Layers** panel, select `chico_city_limits_roads`.
2. Click **Toggle Editing** (pencil) to start editing.
3. Choose **Select Features** and click the road section to remove. To select several,
   hold **Shift** while clicking, or drag a selection box around them.
4. Press **Delete** (or **Backspace**) and confirm deleting the selected features.
5. Save with **Save Layer Edits** (disk icon) or click the pencil and confirm saving.

If the deletion was accidental and edits have not been saved, use **Undo** or discard the
layer edits when prompted. After saving, the edit is part of the output dataset.

## Which file is being edited?

Add the output GeoPackage at `outputs/road_segments/chico_city_limits_roads.gpkg` and
select its `road_sections` layer for editing. If you are editing the Shapefile instead,
load `outputs/road_segments/chico_city_limits_roads.shp`; keep all matching sidecar files
together. The original boundary and `road_segmentation.py` are not changed by these QGIS
edits. Rerunning the script recreates the generated outputs, so keep a copy of any manual
edits before rerunning it.
