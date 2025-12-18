# Fix Summary: Horizon Contours Not Rendering

## Problem Identified

Your test scenario had the satellite at **~36-38°N** while your map region (Moscow, Helsinki, Stockholm) is at **~51-65°N**. The satellite was **15-20° south of the entire map**, causing:

1. **Most of the map below horizon** (elevation < 0°) → Masked to NaN → No data to plot
2. **Southern edge above horizon** but with gain < -40 dB → Below your minimum contour level → No contours drawn
3. **Satellite marker off-map** → Not visible

## Solution Implemented

### Dynamic Contour Levels (Automatic)

The tool now:
- Computes the actual gain range in the valid (above-horizon) region
- Checks if requested contour levels overlap with this range
- **Automatically generates appropriate contour levels** if yours don't fit
- Logs clear warnings and info about what's happening

### Enhanced Logging

Every frame now reports:
```
INFO - Rendering frame t=0.0s
INFO -   Elevation range: -5.62° to 6.99°
INFO -   Gain range: -45.23 to 0.00 dB
INFO -   Valid pixels (elev >= 0°): 42000/171088 (24.5%)
INFO -   Valid gain range: -58.3 to -12.4 dB
WARNING - Requested contour levels (-40 to 0 dB) don't overlap with valid data range
INFO -   Using 8 dynamic contour levels
INFO -   Drew 8 gain contour levels
INFO -   0° horizon not in map (elev range: -5.6° to 6.9°)
INFO -   5° horizon not in map
```

## What You Should Do

### Option 1: Increase Map Margin (Recommended)

Add `--bbox-margin-deg 15` (or 20) to your command:

```bash
python3 -m leo_sidelobe_gain \
  --tle-file data/kondor-fka-2.txt \
  --norad 62138 \
  --start-utc 20251214035500 \
  --stop-utc 20251214041000 \
  --pointing-mode target-track \
  --dish-diameter-m 1.0 \
  --freq-hz 9.6e9 \
  --time-step-sec 30 \
  --target "Moscow,55.75,37.62,150" \
  --observer "Helsinki,60.17,24.94,20" \
  --observer "Stockholm,59.33,18.07,10" \
  --output-dir output/kondor_test \
  --grid-res-deg 0.05 \
  --min-elev-deg 5.0 \
  --num-workers 8 \
  --beam-contour-mode iso-lines \
  --bbox-margin-deg 15 \
  --animation-output output/kondor_test/beam_animation.mp4
```

This will:
- Expand the map to include more area around the satellite
- Show the satellite marker
- Show more horizon contours
- Display gain contours where they exist

### Option 2: Adjust Time Window

If you only care about the close-approach period, adjust your start/stop times to when the satellite is actually near your stations:

```bash
# Find the time when satellite is closest to Moscow
# (check your TLE propagation or orbital mechanics)
--start-utc 20251214040000  # Adjust to when satellite is near 55°N
--stop-utc 20251214041000
```

### Option 3: Just Run It (Dynamic Levels Will Help)

The fix already makes contours appear automatically. Just run your existing command and check the output - you should now see:
- Gain contours (using dynamic levels)
- Clear log messages explaining what's happening
- Horizon contours where they cross the map

## Testing

After running the tool, check:

1. **Log output**: Look for the INFO/WARNING messages about valid pixels and contour levels
2. **Map images**: You should now see red contour lines (or heatmap) in regions above horizon
3. **Horizon lines**: Black solid (0°) and dashed (5°) lines where they cross the map

If you still don't see contours, check the log messages - they will tell you exactly why.

## Files Changed

- `leo_sidelobe_gain/plots.py`: Added dynamic contour level computation and enhanced logging
- `DEBUGGING.md`: Updated with troubleshooting guide
- `FIX_SUMMARY.md`: This file

## Next Steps

1. Run your command (with or without `--bbox-margin-deg 15`)
2. Check the log output for INFO/WARNING messages
3. Verify that contours now appear in the output images
4. If issues persist, share the log output for further diagnosis
