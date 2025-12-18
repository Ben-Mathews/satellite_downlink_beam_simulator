# Debugging Horizon Contours and Gain Rendering

## What to Look For in Logs

When you run the tool, you should see INFO-level log messages for each frame rendered:

```
Rendering frame t=0.0s
  Elevation range: -5.62° to 6.99°
  Gain range: -45.23 to 0.00 dB
  Valid pixels (elev >= 0°): 85432/171088 (49.9%)
  Valid gain range: -42.15 to -0.05 dB
  Using 14/14 requested contour levels
  Drew 14 gain contour levels
  Drew 0° horizon contour
  Drew 5° elevation mask horizon
```

### Dynamic Contour Levels

If the valid gain range doesn't overlap with your requested contour levels, you'll see:

```
WARNING - Requested contour levels (-40 to 0 dB) don't overlap with valid data range (-65.3 to -43.2 dB)
INFO - Using 8 dynamic contour levels
```

The tool will automatically generate contour levels that span the actual data range.

## Common Issues

### Issue: Satellite Outside Map Bounds

**Symptoms:**
- Satellite marker not visible on map
- Very low percentage of valid pixels (< 10%)
- Warning about contour levels not overlapping with data range
- Horizon contours not visible

**Cause:** The map bounding box is computed from Target + Observers with a default 5° margin. If the satellite is far from these locations (e.g., during pass approach or departure), it may be outside the map region entirely.

**Solution:** Increase the bbox margin:
```bash
--bbox-margin-deg 15  # or 20 for very distant satellites
```

This will expand the map to show more area around your stations, increasing the chance of capturing the satellite and its beam footprint.

### Issue: "No gain contours drawn"
- **Means:** Valid data exists but doesn't cross any contour levels
- **Fixed:** Tool now generates dynamic contour levels automatically

### Issue: "Skipping gain contours: no valid data above horizon"
- **Means:** ALL pixels have elevation < 0 (satellite entirely below horizon)
- **Check:** Is satellite position correct? Is it too far from the map region?

### Issue: "0° horizon not in map"
- **Means:** The 0° elevation contour doesn't cross the map region
- **OK if:** Satellite is very close (all elevations positive) or very far (all negative)

### Issue: "Failed to draw ... contour: [error]"
- **Means:** matplotlib/cartopy raised an exception
- **Check:** The error message for details

## Quick Verification

Run this to check elevation computation for your scenario:

```bash
python3 debug_check.py
```

This will show elevation angles for key points in your map region.
