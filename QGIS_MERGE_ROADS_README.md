# Merge Road Segments in QGIS

Use this when two road segments belong to the same street. It merges their geometry, then recalculates `length_m` from the merged line.

## 1. Select and merge the roads

1. In the **Layers** panel, click `chico_city_limits_roads`.
2. Click the **Toggle Editing** pencil to start editing. The layer row should show a pencil.
3. Choose **Select Features** (yellow cursor icon), then select the road segments to combine. Selected lines turn yellow.
4. Choose **Edit → Edit Geometry → Merge Selected Features**.
5. In the merge dialog, click **OK** to accept the merged feature. QGIS may keep one segment's old `length_m`; we will recalculate it next.

## 2. Recalculate the merged length

1. Close the feature form if it opened. Keep the merged road selected.
2. Right-click the layer → **Open Attribute Table**.
3. Open **Field Calculator** (abacus icon).
4. Check **Only update 1 selected feature(s)** and choose **Update existing field → `length_m`**.
5. Enter this expression in the white expression box:

   ```qgis
   length(transform($geometry, 'EPSG:4326', 'EPSG:26910'))
   ```

6. Check that the preview shows a plausible length in metres, then click **OK**.
7. Click **OK** on the feature form if it appears. Save the layer edits using **Save Layer Edits** (disk icon), or click the pencil and confirm saving.

The expression measures the merged geometry in metres. It updates the selected feature only; for multiple merged roads, repeat these steps for each one. Save edits when finished.
