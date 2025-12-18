# PRD: Web-Based LEO Satellite Antenna Gain Visualization Tool

**Version:** 1.0
**Date:** December 17, 2024
**Status:** Draft for Prototype Development
**Target Audience:** Claude.ai web interface for prototype implementation
**Reference:** Based on CLI tool specified in [PRD.md](PRD.md)

---

## 1. Executive Summary

This document specifies requirements for an **interactive web-based tool** that visualizes LEO satellite transmit antenna gain patterns projected onto geographic maps with time-based animation. The tool enables satellite operators, RF engineers, researchers, and educators to analyze antenna sidelobe interference at ground observer stations during satellite passes.

###

 Key Capabilities

- **Interactive parameter configuration**: TLE input, satellite selection, time window, antenna parameters, target/observer stations
- **Real-time geographic visualization**: Antenna gain contours overlaid on interactive map with satellite ground track
- **Time-based animation**: Slider control to scrub through simulation time and watch gain patterns evolve
- **Multi-observer analysis**: Synchronized timeseries plots showing gain vs time at multiple ground stations
- **Export & sharing**: Download CSV data, map images, animations, and shareable configuration links

### Relationship to Existing CLI Tool

This web tool reuses the **proven Python backend** from the existing CLI tool (`leo_sidelobe_gain` package) which implements:
- Skyfield-based satellite propagation from TLE data
- Ideal circular-aperture (Airy) antenna pattern with sidelobe modeling
- Two pointing modes: target-track and fixed-offnadir
- Parallel map frame computation
- Observer visibility gating with elevation thresholds

The web interface adds **interactivity** and **visualization** layers while maintaining computational accuracy and performance.

### Primary Use Cases

1. **Satellite operators**: Evaluate potential interference at ground stations during satellite-to-target transmissions
2. **RF engineers**: Analyze sidelobe characteristics for different antenna configurations
3. **Researchers**: Compare gain profiles across satellite passes and configurations
4. **Educators**: Demonstrate antenna theory concepts with live animations

---

## 2. Goals & Non-Goals

### Goals

✅ **Interactive web-based antenna gain visualization**
✅ **Real-time parameter updates** with immediate visual feedback
✅ **Time-based animation** with slider control for exploring satellite passes
✅ **Multiple observer support** with synchronized displays
✅ **Reuse existing Python backend** computation modules (antenna, geometry, pointing, visibility, maps)
✅ **Flexible TLE input** (upload file, paste text, or select from built-in satellite catalog)
✅ **Export capabilities** (CSV, PNG, GIF/MP4, configuration JSON)
✅ **Shareable simulations** via URL parameters

### Non-Goals (Version 1)

❌ **Multi-user collaboration** (annotations, shared workspaces)
❌ **User authentication/accounts** (unless required for job tracking)
❌ **Historical simulation database** (persist user runs)
❌ **Real-time satellite tracking** (live TLE updates, "now" mode)
❌ **Mobile native apps** (web-responsive design only, view-optimized for mobile)
❌ **Link budget calculations** (FSPL, atmospheric loss, receiver antenna - focus on transmit gain only)
❌ **Terrain masking** (use WGS84 ellipsoid only in v1)

---

## 3. User Personas & Use Cases

### Persona 1: Satellite Operator
**Name**: Sarah
**Role**: Ground station network operator
**Goal**: Evaluate if satellite transmission to target ground station will cause interference at nearby observer stations
**Pain Point**: Current tools require manual calculation or batch processing without visual feedback

### Persona 2: RF Engineer
**Name**: Ahmed
**Role**: Antenna design engineer
**Goal**: Compare sidelobe performance of different dish sizes and frequencies
**Pain Point**: Needs quick what-if analysis for design tradeoffs

### Persona 3: Researcher
**Name**: Dr. Chen
**Role**: Satellite communications researcher
**Goal**: Generate publication-quality gain profile data and visualizations
**Pain Point**: Existing tools don't provide both accurate computation AND good visualization

### Persona 4: Educator
**Name**: Prof. Martinez
**Role**: Aerospace engineering instructor
**Goal**: Demonstrate antenna pattern concepts to students with live animations
**Pain Point**: Static textbook diagrams don't convey time-varying behavior

---

## 4. Functional Requirements

### 4.1 Input Configuration Interface

#### 4.1.1 TLE Input Methods
**Requirement**: Support multiple TLE input methods for user convenience

**Options:**
1. **Upload TLE file**:
   - Accept `.txt` files containing 2-line or 3-line TLE format
   - Parse and list available satellites with NORAD IDs
   - Validate format and show errors for malformed TLEs

2. **Built-in satellite catalog**:
   - Provide searchable dropdown with common satellites
   - Include satellite name, NORAD ID, and TLE epoch date
   - Filter by satellite type (communication, Earth observation, etc.)
   - Autocomplete search by name or NORAD ID

3. **Direct TLE text paste**:
   - Text area for pasting TLE lines
   - Auto-detect 2-line vs 3-line format
   - Immediate validation with error highlighting

**Validation**:
- Check TLE line format (69 characters, valid checksums)
- Extract and display NORAD ID and epoch
- Warn if TLE epoch is > 2 weeks old (degraded propagation accuracy)

#### 4.1.2 Satellite Selection
**Requirement**: Identify target satellite for simulation

**Inputs:**
- **NORAD ID**: Integer input field with validation
- **Satellite name**: Text field (auto-populated from TLE if available)
- **TLE epoch**: Display only (extracted from TLE line 1)

**Validation:**
- NORAD ID must match a TLE in the loaded dataset
- Display warning if TLE epoch is significantly before/after simulation start time

#### 4.1.3 Time Window Specification
**Requirement**: Define simulation temporal extent and resolution

**Inputs:**
- **Start time (UTC)**: Datetime picker with format `YYYY-MM-DD HH:MM:SS`
- **Stop time (UTC)**: Datetime picker
- **Time step (seconds)**: Slider or numeric input
  - Range: 0.1s to 60s
  - Default: 10s
  - Display computed number of steps: `N = (stop - start) / time_step`
- **Duration display**: Show computed duration in human-readable format (e.g., "1 hour 30 minutes")

**Validation:**
- Stop time must be after start time
- Warn if duration × time_step yields > 10,000 steps (performance consideration)
- Suggest larger time step if step count is excessive

#### 4.1.4 Antenna Configuration
**Requirement**: Specify transmit antenna physical parameters and pointing mode

**Inputs:**
- **Dish diameter (meters)**: Numeric input
  - Range: 0.01m to 100m
  - Presets: 0.3m, 0.5m, 1.0m, 2.0m
- **Frequency (Hz)**: Numeric input with unit selector (Hz/MHz/GHz)
  - Range: 1 MHz to 100 GHz
  - Presets: 8 GHz (X-band), 12 GHz (Ku-band), 20 GHz (Ka-band)
- **Pointing mode**: Radio button selection
  - **Target-track**: Boresight continuously points at target station
  - **Fixed off-nadir**: Boresight maintains constant off-nadir angle and azimuth (initialized toward target at start time)
- **Off-nadir angle (degrees)**: Numeric input (enabled only when "Fixed off-nadir" selected)
  - Range: 0° (nadir) to 90° (horizon)
  - Default: 30°

**Computed display:**
- **Peak directivity (dBi)**: Calculated from `(π*D/λ)²` and displayed in real-time as user changes diameter/frequency
- **Half-power beamwidth (degrees)**: Approximate formula `70 * λ/D` (degrees)

#### 4.1.5 Target Station
**Requirement**: Specify ground station receiving satellite transmission (defines boresight direction in target-track mode)

**Input methods:**
1. **Map click**: Click on interactive map to set lat/lon
2. **Manual entry**: Numeric inputs for lat/lon/alt
   - Latitude: -90° to 90° (North positive)
   - Longitude: -180° to 180° (East positive)
   - Altitude: 0m to 10,000m (meters above WGS84 ellipsoid)
3. **Saved locations dropdown**: Select from predefined list (e.g., "Moscow", "Tokyo")
4. **Label**: Text field for station name (used in legends and exports)

**Validation:**
- Latitude/longitude must be valid ranges
- Label must be non-empty and filesystem-safe (no special characters)

#### 4.1.6 Observer Stations (Multiple)
**Requirement**: Specify one or more ground stations where sidelobe gain is monitored

**Input methods:**
1. **Map click to add**: Click "Add Observer" button, then click map
2. **Table of observers**: Editable table showing all added observers
   - Columns: Label, Latitude, Longitude, Altitude, Actions (Edit/Delete)
3. **Manual entry**: Same as target station (lat/lon/alt + label)
4. **Saved locations**: Select from predefined list

**Management:**
- **Add**: Button to add new observer
- **Edit**: Click table row to edit parameters
- **Delete**: Remove observer from list
- **Reorder**: Drag-and-drop rows to change display order in plots

**Validation:**
- At least 1 observer required
- Labels must be unique across all observers
- Validate lat/lon/alt ranges

#### 4.1.7 Map Grid Configuration
**Requirement**: Control resolution and extent of gain contour map

**Inputs:**
- **Grid resolution (degrees)**: Slider
  - Range: 0.05° to 5.0°
  - Default: 0.5°
  - Display computed grid dimensions: `Ny × Nx` based on bounding box
- **Bounding box margin (degrees)**: Slider
  - Range: 0° to 20°
  - Default: 5°
  - Explanation: "Expand map region around target and observers"

**Computed display:**
- **Grid dimensions**: `Ny × Nx` (e.g., "150 × 200 points")
- **Memory estimate**: Approximate memory usage for grid storage
- **Warning**: If grid size > 500×500, suggest coarser resolution for performance

#### 4.1.8 Visualization Settings
**Requirement**: Control contour levels and rendering options

**Inputs:**
- **Contour min (dB)**: Numeric input, default: -40 dB
- **Contour max (dB)**: Numeric input, default: 0 dB
- **Contour step (dB)**: Numeric input, default: 3 dB
  - Display computed levels: e.g., "[-40, -37, -34, ..., 0]"
- **Color scheme**: Dropdown selection
  - Options: "Viridis", "Plasma", "Jet", "Grayscale", "RdYlGn"
  - Preview: Show color bar next to dropdown
- **Minimum elevation threshold (degrees)**: Numeric input, default: 10°
  - Explanation: "Exclude regions below this elevation angle (below horizon)"

**Validation:**
- Contour max ≥ contour min
- Contour step > 0
- Minimum elevation: 0° to 90°

---

### 4.2 Interactive Map Display

#### 4.2.1 Base Map
**Requirement**: Provide geographic context for antenna gain visualization

**Features:**
- **Base layer options**:
  - Satellite imagery (high detail)
  - Terrain (topographic)
  - Political boundaries (countries/states)
  - Street map (for urban areas)
- **Zoom/pan controls**:
  - Mouse wheel zoom
  - Click-drag pan
  - Zoom buttons (+/-)
  - "Fit to bounds" button (zoom to bounding box)
- **Coordinate display**: Show lat/lon on mouse hover (bottom-right corner)
- **Scale bar**: Display map scale (km or miles)

#### 4.2.2 Station Markers
**Requirement**: Visually distinguish target and observer stations

**Markers:**
- **Target station**:
  - Red triangle marker (▲) with label
  - Size: 12px
  - Always on top (z-index priority)
  - Click to show popup with details (lat/lon/alt, label)
- **Observer stations**:
  - Green square markers (■) with labels
  - Size: 10px
  - Click to show popup with details
  - Highlight when hovering over corresponding timeseries plot
- **Labels**:
  - Station label text positioned above marker
  - Font: 12px, bold, with white outline for readability

#### 4.2.3 Satellite Ground Track
**Requirement**: Display satellite subpoint trajectory

**Rendering:**
- **Continuous line**: From simulation start to current time (updated as time slider moves)
- **Color coding** (user selectable):
  - **By time**: Gradient from blue (start) to red (end)
  - **By gain at target**: Gradient showing gain magnitude
- **Line width**: 2px
- **Subpoint marker**:
  - Satellite icon (🛰️) or circle marker at current time position
  - Size: 14px
  - Label: "Current time: HH:MM:SS UTC"
- **Future track** (optional):
  - Dashed line showing future trajectory (if enabled)
  - Lighter color to distinguish from past track

#### 4.2.4 Antenna Gain Contours
**Requirement**: Overlay antenna gain levels on map

**Rendering options:**
1. **Filled contours** (default):
   - Smooth color-filled regions for each gain level
   - Transparency: 60% (adjustable with slider)
   - Interpolation: Bilinear for smooth appearance

2. **Iso-lines**:
   - Line contours only (no fill)
   - Line width: 1.5px
   - Labels on contour lines showing dB level

**Legend:**
- Color bar showing gain levels (dB)
- Position: Top-right corner
- Title: "Gain Relative to Boresight (dB)"
- Tick marks at contour levels

**Transparency control:**
- Slider (0% to 100%)
- Default: 60%
- Allows seeing base map features through contours

**Real-time updates:**
- When user drags time slider, contours update immediately
- Smooth animation if "Play" button is pressed

#### 4.2.5 Elevation Masking
**Requirement**: Indicate regions below minimum elevation threshold

**Rendering:**
- **Gray overlay**: Semi-transparent gray for regions where satellite elevation < min_elev_deg
- **Toggle visibility**: Checkbox to show/hide elevation mask
- **Opacity**: 40% gray
- **Legend indicator**: "Below horizon (< 10°)" in legend

---

### 4.3 Time Control

#### 4.3.1 Time Slider
**Requirement**: Interactive control for temporal navigation through simulation

**Components:**
- **Slider track**:
  - Full-width horizontal bar
  - Position indicator (thumb/handle) showing current time
  - Tick marks at regular intervals (every 10% of duration)
- **Playback controls**:
  - **Step backward** (⏮): Jump to previous time step
  - **Play/Pause** (▶/⏸): Auto-advance through time at specified speed
  - **Step forward** (⏭): Jump to next time step
- **Animation speed control**:
  - Dropdown or slider: 1x, 2x, 5x, 10x real-time
  - FPS display: "10 frames/second"
- **Current time display**:
  - **Absolute**: "2025-01-15 12:05:30 UTC"
  - **Relative**: "(330 seconds from start)"
  - Format: Large, bold text above slider

**Interaction:**
- **Drag slider**: Scrub to any time instantly
- **Click track**: Jump to clicked position
- **Keyboard shortcuts**:
  - Space: Play/pause
  - Left/Right arrows: Step backward/forward
  - Home/End: Jump to start/end

#### 4.3.2 Synchronization
**Requirement**: All visualizations update in sync when time changes

**Synchronized elements:**
1. **Map contours**: Display gain pattern at current time
2. **Satellite subpoint**: Move along ground track
3. **Observer timeseries plots**: Vertical line marker showing current time
4. **Current time display**: Update text labels

**Performance target:**
- Time slider drag should update map within 200ms
- Play animation should maintain >10 fps for smooth viewing

---

### 4.4 Observer Timeseries Display

#### 4.4.1 Plot Layout
**Requirement**: Display gain vs time for each observer

**Layout options:**
1. **Stacked plots**: Vertical arrangement, one plot per observer (default)
2. **Tabbed plots**: Single plot area, tabs to switch between observers
3. **Overlay mode**: Single plot with multiple colored traces (if ≤ 3 observers)

**Each plot shows:**
- **X-axis**: Time (seconds from start) OR absolute UTC time (user toggle)
- **Y-axis left**: Gain (dBi or relative dB, user toggle)
- **Y-axis right** (optional): Elevation angle (degrees)
- **Title**: Observer label (e.g., "Helsinki (60.17°N, 24.94°E)")

#### 4.4.2 Plot Content
**Requirement**: Show gain, elevation, and visibility information

**Primary trace:**
- **Gain vs time**:
  - Line plot, color-coded by observer
  - Line width: 2px
  - Toggle: Absolute gain (dBi) vs Relative gain (dB from peak)

**Optional overlays** (checkboxes to enable):
- **Elevation vs time**: Right Y-axis, dashed line, gray color
- **Azimuth vs time**: Tooltip on hover
- **Range vs time**: Tooltip on hover

**Visibility highlighting:**
- **Background shading**:
  - Light green for visible periods (elevation ≥ min_elev_deg)
  - Light red for below-horizon periods
- **Data points**:
  - Only show gain for visible times (gaps during below-horizon)
  - Option to show below-horizon data as dashed line

#### 4.4.3 Interactivity
**Requirement**: Enable exploration and data export

**Features:**
- **Hover tooltip**:
  - Show exact values: Time, Gain, Elevation, Azimuth, Range
  - Crosshair lines (vertical/horizontal)
- **Click to jump**:
  - Click on plot to move time slider to that time
  - Map updates to show gain contours at clicked time
- **Zoom/pan**:
  - Mouse wheel zoom (both axes)
  - Click-drag pan along time axis
  - Double-click to reset zoom
- **Current time marker**:
  - Vertical red line showing time slider position
  - Synchronized with map display
- **Export data**:
  - Button: "Export CSV" (download observer timeseries)
  - Button: "Export JSON" (structured data for API use)

---

### 4.5 Antenna Pattern Visualization

#### 4.5.1 1D Pattern Plot
**Requirement**: Show theoretical antenna gain pattern

**Plot characteristics:**
- **X-axis**: Off-axis angle (degrees), range 0° to 90°
- **Y-axis**: Relative gain (dB), range -60 dB to 0 dB
- **Curve**: Airy pattern `[2*J1(x)/x]²` converted to dB
- **Annotations**:
  - **Peak**: Mark 0 dB at boresight (0°)
  - **First null**: Mark first zero crossing with vertical line and label (e.g., "First null: 14.2°")
  - **Half-power beamwidth** (HPBW): Mark -3 dB points with horizontal line and label
  - **Sidelobes**: Highlight first few sidelobe peaks

**Interactivity:**
- Updates in real-time as user changes dish diameter or frequency
- Hover to show exact gain at any angle
- No server round-trip required (pure math, computed in browser)

#### 4.5.2 Pattern Comparison (Optional)
**Requirement**: Overlay multiple antenna patterns

**Features:**
- **Comparison mode toggle**: Enable to overlay multiple patterns
- **Parameter sets**:
  - Add up to 3 dish diameter / frequency combinations
  - Each shown in different color with legend
- **Use case**: Compare 0.3m vs 0.5m vs 1.0m dishes at same frequency

---

### 4.6 Simulation Execution

#### 4.6.1 Execution Modes

**Mode 1: Immediate Mode** (small simulations)
**Criteria**: N_steps < 1000 AND grid_points < 100,000
**Behavior:**
- **Submit**: User clicks "Run Simulation"
- **Computation**: Runs immediately in foreground
- **Progress**: Indeterminate spinner ("Computing...")
- **Result**: Map + plots appear in < 5 seconds
- **Use case**: Quick what-if analysis, parameter exploration

**Mode 2: Batch Mode** (large simulations)
**Criteria**: N_steps ≥ 1000 OR grid_points ≥ 100,000
**Behavior:**
- **Submit**: User clicks "Run Simulation"
- **Job creation**: Backend returns job_id immediately
- **Progress indicator**:
  - Progress bar showing percentage complete
  - ETA display (e.g., "~2 minutes remaining")
  - Stage indicator: "Computing satellite state..." → "Computing observer timeseries..." → "Rendering map frames..."
- **Notification**: Browser notification when complete (if enabled)
- **Use case**: Long-duration simulations, high-resolution grids, batch exports

#### 4.6.2 Results Caching
**Requirement**: Avoid redundant computation for repeated simulations

**Client-side cache:**
- **Key**: Hash of configuration parameters (TLE, time window, antenna config, stations, grid settings)
- **Storage**: Browser localStorage or IndexedDB
- **TTL**: 24 hours
- **Size limit**: 100 MB total
- **Behavior**:
  - If hash matches previous run, load cached results instantly
  - Show "Loaded from cache" indicator
  - Provide "Clear cache" button

**Server-side cache** (if implemented):
- **Key**: Same parameter hash
- **Storage**: Redis or file system
- **TTL**: 7 days
- **Behavior**: Check cache before starting computation

---

### 4.7 Export & Sharing

#### 4.7.1 Export Capabilities
**Requirement**: Download simulation data and visualizations

**Export options:**

1. **Observer CSV files**:
   - One CSV per observer
   - Columns: t_sec, gain_dbi, gain_rel_db, sat_elev_deg, sat_az_deg, sat_range_m, sat_lat_deg, sat_lon_deg, visible
   - Filename: `{observer_label}_timeseries.csv`
   - Format: Standard CSV with header row

2. **Map frame images**:
   - **Current frame**: Download PNG of current time's map view
   - **All frames**: ZIP archive of all PNG frames (frame_000000.png, frame_000001.png, ...)
   - Resolution: User-specified (default 1600×900px)
   - Format: PNG with transparency

3. **Animation**:
   - **GIF**: Lower quality, smaller file size, universal playback
   - **MP4**: Higher quality, smaller file size, requires codec
   - FPS: 10 fps default (user configurable 1-30 fps)
   - Duration: Full simulation timebase

4. **Configuration JSON**:
   - All simulation parameters
   - Selected TLE (full 3 lines)
   - Timestamp of creation
   - Tool version
   - Purpose: Reproducibility, share exact setup with collaborators

**Download UI:**
- Export menu/dropdown in top-right corner
- Progress indicator for large exports (ZIP, animation)
- Error handling: Show message if export fails (e.g., browser storage full)

#### 4.7.2 Shareable Links
**Requirement**: Generate URLs that recreate simulation

**Implementation:**
- **Encode parameters**: All configuration parameters → base64-encoded JSON → URL query string
- **Short URL** (optional): Generate short hash → store mapping server-side → redirect
- **Example**: `https://tool.example.com/?config=eyJub3JhZCI6NjIxMzgsInN0YXJ0...`

**Behavior:**
- **Generate link**: Button in Share menu
- **Copy to clipboard**: One-click copy
- **Load from URL**: On page load, parse query params → populate form → optionally auto-run simulation
- **Expiration** (if short URLs): 30 days

---

## 5. Non-Functional Requirements

### 5.1 Performance

#### 5.1.1 Interactive Operations (Real-Time, <1s response)
**Target**: Sub-second response for user actions

**Operations:**
- Antenna gain pattern updates (client-side math): <100ms
- Single observer look angle query (API call): <500ms
- TLE validation (API call): <300ms
- Station marker updates on map: Immediate (<50ms)
- Time slider updates (using pre-computed frames): <200ms

**Measurement**: 95th percentile response time under typical load

#### 5.1.2 Batch Operations (Background Jobs)
**Target**: Reasonable completion time for large simulations

**Operations:**
- Satellite propagation (1000 steps): <2s
- Map frame computation (per frame, 500×500 grid): <2s
- Map rendering (per frame, high quality): <3s
- Full 1-hour simulation (360 steps, 0.5° grid, 5 observers): <5 minutes

**Parallelization**: Use all available CPU cores for map frame computation

#### 5.1.3 Responsiveness
**Target**: Smooth user experience

**Metrics:**
- **Time slider drag**: Map updates <200ms (using pre-computed or low-res preview)
- **Observer plot updates**: <100ms (data already in memory)
- **Animation playback**: Maintain ≥10 fps (preferably 30 fps) at 1x speed
- **Page load time**: <3s on 10 Mbps connection

**Progressive loading**:
- Show UI immediately (<1s)
- Load map tiles asynchronously
- Display results incrementally as frames complete

### 5.2 Scalability

#### 5.2.1 Supported Limits
**Maximum values** (with batch mode):
- **Simulation duration**: 1 week (604,800 seconds at 1s step)
- **Number of observers**: 20 simultaneous
- **Grid resolution**: 0.05° (fine detail mode, ~2000×2000 grid for global coverage)
- **Time steps**: 100,000 (batch mode with progress indicator)

#### 5.2.2 Recommended Defaults
**Optimal user experience**:
- **Simulation duration**: 1 hour (3600 seconds)
- **Time step**: 10 seconds (360 steps)
- **Number of observers**: 5
- **Grid resolution**: 0.5° (~300×600 grid for regional coverage)

**Rationale**: These defaults balance detail with computation time (<1 minute total)

### 5.3 Usability

#### 5.3.1 Progressive Disclosure
**Principle**: Show common options first, hide advanced settings

**Implementation:**
- **Basic mode** (default):
  - TLE input, satellite selection, time window
  - Antenna diameter/frequency with presets
  - Map-based station selection
  - Single "Run Simulation" button
- **Advanced mode** (expand panels):
  - Grid resolution, bounding box margin
  - Contour levels, color scheme
  - Pointing mode (fixed off-nadir)
  - Export options

**Onboarding:**
- First-time users see tutorial overlay (dismissible)
- "Example scenarios" button loads pre-configured setups
- Tooltips appear on hover (dismissible after first view)

#### 5.3.2 Sensible Defaults
**Pre-configured values** for immediate use:
- **Frequency**: 8 GHz (X-band, common for satellite comms)
- **Dish diameter**: 0.3m (small ground terminal)
- **Time step**: 10 seconds (smooth animation, moderate computation)
- **Grid resolution**: 0.5° (regional detail, fast rendering)
- **Minimum elevation**: 10° (typical horizon mask)
- **Pointing mode**: Target-track (most common use case)

#### 5.3.3 Error Handling
**Validation strategy**: Client-side + server-side

**Client-side validation:**
- Immediate feedback (red border + message below field)
- Block "Run Simulation" button until all errors resolved
- **Example errors**:
  - "Stop time must be after start time"
  - "Dish diameter must be positive"
  - "At least one observer required"

**Server-side validation:**
- Re-validate all inputs on API request
- Return structured error messages
- **Example errors**:
  - "TLE epoch is 45 days old - propagation accuracy may be degraded"
  - "Grid size (2000×2000) exceeds memory limit - reduce resolution or bounding box"

**Suggested corrections:**
- "Did you mean...?" for typos in satellite names
- Auto-fix common errors (e.g., swap start/stop if reversed)

#### 5.3.4 Help System
**Integrated assistance**:
- **Tooltips**: On hover, show brief explanation (1-2 sentences)
- **Help icons** (ⓘ): Click to open modal with detailed explanation + examples
- **Documentation links**: "Learn more" → external docs site
- **Example scenarios**: Pre-configured setups
  - "Kondor-FKA 2 over Europe (1 hour pass)"
  - "ISS over North America (5 minute pass)"
  - "Compare 3 antenna sizes"

### 5.4 Browser Compatibility

#### 5.4.1 Supported Browsers
**Tier 1 (full support):**
- Chrome/Chromium 100+
- Firefox 100+
- Safari 15+ (macOS/iOS)
- Edge 100+

**Tier 2 (degraded experience, core functionality works):**
- Chrome/Chromium 90-99
- Firefox 90-99
- Safari 14

**Not supported:**
- Internet Explorer (any version)
- Opera Mini

#### 5.4.2 Responsive Design
**Desktop** (primary focus):
- Viewport ≥ 1280px wide
- Layout: Sidebar + map + timeseries panels
- All features fully accessible

**Tablet** (secondary):
- Viewport 768px - 1279px
- Layout: Collapsible sidebar, stacked panels
- Map and plots take full width
- Touch-optimized controls (larger buttons, sliders)

**Mobile** (view-only):
- Viewport < 768px
- Layout: Single column, scrollable
- Map as primary view
- Simplified controls (fewer options visible)
- Read-only mode (can view shared simulations, limited editing)

---

## 6. Data Flow Architecture

### 6.1 User Input → Computation Pipeline

```
┌─────────────────────────────────────┐
│ User configures parameters in UI    │
│ (TLE, satellite, time, antenna,     │
│  target, observers, grid)            │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│ Frontend validates inputs           │
│ (format, ranges, logic checks)      │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│ API request with Config JSON        │
│ POST /api/simulate                  │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│ Backend validates & parses TLE      │
│ Select TLE by epoch                 │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│ Compute satellite state             │
│ (EXPENSIVE - Skyfield propagation)  │
│ → SatelliteState (positions, sub-   │
│    points) for all time steps       │
│ CACHEABLE by TLE + time window      │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│ Compute observer timeseries         │
│ (PARALLEL - one process per observer)│
│ → DataFrames (gain, elev, az, etc.) │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│ Compute map frames                  │
│ (PARALLEL - one process per time step)│
│ → 2D arrays (gain, elevation)       │
│ CACHEABLE by grid + antenna config  │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│ Return results to frontend (JSON)  │
│ - Observer timeseries               │
│ - Map frame data                    │
│ - Metadata (TLE epoch, grid shape)  │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│ Frontend renders visualizations     │
│ - Observer timeseries plots         │
│ - Map contours (initial time t=0)   │
│ - Time slider (enabled)              │
└─────────────────────────────────────┘
```

**Key points:**
- **Satellite state computation** is most expensive (~1-2s per 1000 steps)
- **Caching** by parameter hash avoids redundant computation
- **Parallelization** across observers and map frames speeds up processing
- **JSON serialization** of numpy arrays (convert to nested lists)

### 6.2 Time Slider Interaction

```
┌─────────────────────────────────────┐
│ User drags time slider              │
│ (or clicks Play button)              │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│ Frontend determines target time     │
│ index (t_idx) from slider position  │
└──────────────┬──────────────────────┘
               │
               ▼
       ┌───────┴────────┐
       │                │
       ▼                ▼
┌────────────┐   ┌────────────────────┐
│ Map frames │   │ Map frames NOT     │
│ PRE-       │   │ pre-computed       │
│ COMPUTED?  │   │                    │
└─────┬──────┘   └──────┬─────────────┘
      │ YES              │ NO
      │                  │
      ▼                  ▼
┌─────────────┐   ┌─────────────────────┐
│ Fetch frame │   │ Display low-res     │
│ data from   │   │ preview (optional)  │
│ cache/memory│   │                      │
└─────┬───────┘   └──────┬──────────────┘
      │                  │
      │                  ▼
      │           ┌─────────────────────┐
      │           │ Request frame       │
      │           │ computation (API)   │
      │           │ GET /api/map-frame/ │
      │           │ {job_id}/{t_idx}    │
      │           └──────┬──────────────┘
      │                  │
      │                  ▼
      │           ┌─────────────────────┐
      │           │ Backend computes    │
      │           │ frame on-demand     │
      │           └──────┬──────────────┘
      │                  │
      └──────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│ Update map contours immediately     │
│ (render gain_rel_db 2D array as     │
│  filled contours or iso-lines)       │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│ Update current time marker on       │
│ observer timeseries plots           │
│ (vertical red line)                  │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│ Update satellite subpoint on map    │
│ (move marker along ground track)    │
└─────────────────────────────────────┘
```

**Performance optimizations:**
- **Pre-compute all frames** during initial simulation (if N_frames < 1000)
- **Store in browser memory** (JavaScript arrays) for instant access
- **Low-res preview** for very large grids (compute 100×100 grid on-demand while loading full-res)
- **Debouncing** on slider drag (update every 100ms, not every pixel)

### 6.3 Real-Time vs Batch Execution

**Real-Time Path** (client-side computation):
```
User changes antenna diameter
       ↓
Frontend recomputes antenna pattern (Airy formula in JS)
       ↓
Update 1D pattern plot immediately (<100ms)
       ↓
No server round-trip required
```

**Batch Path** (server-side computation):
```
User submits 1-week simulation
       ↓
Frontend sends API request → returns job_id immediately
       ↓
Backend queues job (Celery/RQ/etc.)
       ↓
Worker picks up job → starts computation
       ↓
Progress updates via polling (GET /api/jobs/{job_id}) or WebSocket
       ↓
Frontend shows progress bar (every 2 seconds)
       ↓
Job completes → results stored (file system or database)
       ↓
Frontend receives "complete" status → fetches results
       ↓
Display notification ("Your simulation is ready!")
```

---

## 7. Backend API Requirements (Technology-Agnostic)

### 7.1 RESTful Endpoints (Suggested)

#### 7.1.1 TLE Validation
**Endpoint**: `POST /api/validate-tle`

**Request body:**
```json
{
  "tle_lines": "ISS (ZARYA)\n1 25544U 98067A  ...\n2 25544 ..."
}
```

**Response (success):**
```json
{
  "valid": true,
  "norad": 25544,
  "name": "ISS (ZARYA)",
  "epoch_utc": "2025-01-15T12:30:45Z",
  "epoch_age_days": 2.5
}
```

**Response (error):**
```json
{
  "valid": false,
  "error": "Invalid TLE checksum on line 1"
}
```

#### 7.1.2 Satellite Catalog
**Endpoint**: `GET /api/satellite-catalog`

**Query parameters:**
- `search` (optional): Filter by name/NORAD
- `limit` (optional): Max results (default 100)

**Response:**
```json
{
  "satellites": [
    {
      "norad": 62138,
      "name": "KONDOR-FKA 2",
      "type": "Earth Observation",
      "tle_epoch": "2025-12-14T16:26:30Z",
      "tle_lines": "..."
    },
    ...
  ]
}
```

#### 7.1.3 Simulate
**Endpoint**: `POST /api/simulate`

**Request body** (Config JSON):
```json
{
  "tle_lines": "...",
  "norad": 62138,
  "start_dt_utc": "2025-01-15T12:00:00Z",
  "stop_dt_utc": "2025-01-15T13:00:00Z",
  "time_step_sec": 10.0,
  "pointing_mode": "target-track",
  "dish_diameter_m": 0.3,
  "freq_hz": 8000000000,
  "off_nadir_deg": null,
  "target": {
    "label": "Moscow",
    "lat_deg": 55.75,
    "lon_deg": 37.62,
    "alt_m": 0
  },
  "observers": [
    {
      "label": "Helsinki",
      "lat_deg": 60.17,
      "lon_deg": 24.94,
      "alt_m": 0
    }
  ],
  "grid_res_deg": 0.5,
  "bbox_margin_deg": 5.0,
  "contour_max_db": 0.0,
  "contour_min_db": -40.0,
  "contour_step_db": 3.0,
  "min_elev_deg": 10.0
}
```

**Response (immediate mode, N < 1000):**
```json
{
  "mode": "immediate",
  "results": {
    "satellite_state": { ... },
    "observer_timeseries": { ... },
    "map_frames": [ ... ],
    "metadata": { ... }
  }
}
```

**Response (batch mode, N ≥ 1000):**
```json
{
  "mode": "batch",
  "job_id": "abc123-def456-789",
  "status": "queued",
  "estimated_duration_sec": 180
}
```

#### 7.1.4 Job Status
**Endpoint**: `GET /api/jobs/{job_id}`

**Response (in progress):**
```json
{
  "job_id": "abc123-def456-789",
  "status": "running",
  "progress_pct": 45,
  "current_stage": "Computing map frames",
  "eta_sec": 90
}
```

**Response (complete):**
```json
{
  "job_id": "abc123-def456-789",
  "status": "complete",
  "progress_pct": 100,
  "results_url": "/api/jobs/abc123-def456-789/results"
}
```

#### 7.1.5 Observer Timeseries
**Endpoint**: `GET /api/observer-timeseries/{job_id}/{observer_label}`

**Response:**
```json
{
  "observer_label": "Helsinki",
  "t_sec": [0, 10, 20, ...],
  "gain_dbi": [35.2, 34.1, ...],
  "gain_rel_db": [0.0, -1.1, ...],
  "sat_elev_deg": [45.2, 46.1, ...],
  "sat_az_deg": [90.0, 91.2, ...],
  "sat_range_m": [1200000, 1210000, ...],
  "visible": [true, true, false, ...]
}
```

#### 7.1.6 Map Frame
**Endpoint**: `GET /api/map-frame/{job_id}/{time_index}`

**Response:**
```json
{
  "t_idx": 5,
  "t_sec": 50.0,
  "grid_shape": [150, 200],
  "lats_deg": [50.0, 50.5, 51.0, ...],
  "lons_deg": [20.0, 20.5, 21.0, ...],
  "gain_rel_db": [
    [-35.2, -34.1, ...],  // Row 0
    [-33.5, -32.8, ...],  // Row 1
    ...
  ],
  "elevation_deg": [
    [5.2, 6.1, ...],
    [7.5, 8.3, ...],
    ...
  ],
  "subpoint_lat": 55.2,
  "subpoint_lon": 38.5
}
```

#### 7.1.7 Real-Time Antenna Gain
**Endpoint**: `POST /api/antenna-gain`

**Request:**
```json
{
  "off_axis_deg": [0, 5, 10, 15, ..., 90],
  "dish_diameter_m": 0.3,
  "freq_hz": 8000000000
}
```

**Response:**
```json
{
  "off_axis_deg": [0, 5, 10, ...],
  "gain_dbi": [35.2, 30.1, 25.3, ...],
  "gain_rel_db": [0.0, -5.1, -9.9, ...]
}
```

### 7.2 WebSocket Support (Optional)

**Use case**: Real-time progress updates without polling

**Endpoint**: `WS /api/jobs/{job_id}/progress`

**Messages (server → client):**
```json
{
  "type": "progress",
  "progress_pct": 45,
  "stage": "Computing map frames",
  "eta_sec": 90
}
```

```json
{
  "type": "complete",
  "results_url": "/api/jobs/abc123/results"
}
```

### 7.3 Caching Strategy

**Client-side (Browser):**
- **Storage**: IndexedDB (for large datasets) or localStorage (for configs)
- **Key**: MD5 hash of Config JSON
- **Value**: Full simulation results (timeseries + map frames)
- **TTL**: 24 hours (auto-expire old entries)
- **Size limit**: 100 MB total per origin

**Server-side:**
- **Storage**: Redis (fast), file system (persistent), or S3 (cloud)
- **Key**: SHA-256 hash of Config JSON
- **Cached objects**:
  - **Satellite state**: `(TLE hash, time window) → SatelliteState`
  - **Grid coordinates**: `(bbox, resolution) → Grid ECEF arrays`
  - **Map frames**: `(grid hash, antenna config, t_idx) → gain_rel_db array`
  - **Observer timeseries**: `(observer hash, satellite state hash) → DataFrame`
- **TTL**:
  - Satellite state: 7 days
  - Map frames: 30 days (long-lived, static for given params)
  - Observer timeseries: 7 days
- **Eviction**: LRU (Least Recently Used) when storage limit reached

---

## 8. Technology Recommendations (Implementation Phase)

**IMPORTANT**: These are **suggestions for prototype development**, NOT strict requirements. Claude.ai web interface should choose technologies that enable fastest prototype iteration.

### 8.1 Backend Framework
**Options:**
- **FastAPI** (recommended): Async, auto-generated API docs (Swagger), modern Python
- **Flask**: Lightweight, simpler, good for rapid prototyping
- **Django**: Full-featured, includes ORM and admin panel (overkill for v1)

### 8.2 Frontend Framework
**Options:**
- **React**: Component-based, large ecosystem, good for complex UIs
- **Vue.js**: Progressive framework, easier learning curve, excellent docs
- **Vanilla JS + libraries**: Simpler deployment, no build step (use Leaflet + Plotly.js directly)

### 8.3 Mapping Library
**Options:**
- **Leaflet**: Lightweight (~40 KB), fast, open-source, large plugin ecosystem
- **Mapbox GL JS**: Modern WebGL rendering, smooth animations, requires API key
- **Plotly Dash** (Python-based): Integrated plotting + mapping, less frontend JS needed

### 8.4 Plotting Library
**Options:**
- **Plotly.js**: Interactive, responsive, works well with time series
- **Chart.js**: Simple, fast, smaller bundle size
- **D3.js**: Full control, steeper learning curve, best for custom visualizations

### 8.5 Job Queue (Batch Mode)
**Options:**
- **Celery**: Mature, Python-native, Redis/RabbitMQ backend
- **RQ** (Redis Queue): Simpler than Celery, good for small-scale
- **Cloud functions**: AWS Lambda, Google Cloud Functions (serverless, auto-scaling)

---

## 9. UI Mockup Descriptions

### 9.1 Desktop Layout (≥1280px width)

```
+-------------------------------------------------------------------------+
|  LEO Antenna Gain Analyzer                    [Help] [Export] [Share] |
+-------------------------------------------------------------------------+
|                                                                         |
| ┌─────────────────────┐  ┌──────────────────────────────────────────┐ |
| │ Configuration Panel │  │                                          │ |
| │ (Left Sidebar 25%)  │  │          Interactive Map Display        │ |
| │                     │  │              (Center 50%)                │ |
| │ ┌─────────────────┐ │  │                                          │ |
| │ │ TLE Input       │ │  │   [Antenna gain contours overlaid on    │ |
| │ │ • Upload file   │ │  │    geographic map with satellite ground  │ |
| │ │ • Catalog       │ │  │    track, target/observer markers, and   │ |
| │ │ • Paste text    │ │  │    legend]                               │ |
| │ └─────────────────┘ │  │                                          │ |
| │                     │  │   Zoom: [+] [-] [Fit]                    │ |
| │ Satellite: Kondor-  │  │   Base: [Satellite ▼] [Terrain] [Map]   │ |
| │   FKA 2 (62138)     │  │                                          │ |
| │                     │  │   Legend:                                │ |
| │ Time Window:        │  │   ┌──────────────┐                       │ |
| │ Start: [2025-01-15] │  │   │ Gain (dB)    │                       │ |
| │        [12:00:00]   │  │   │  0 ▓▓▓▓▓▓▓   │                       │ |
| │ Stop:  [2025-01-15] │  │   │ -10 ▒▒▒▒▒▒  │                       │ |
| │        [13:00:00]   │  │   │ -20 ░░░░░░  │                       │ |
| │ Step:  [10s] ▁▁▁▁▁  │  │   │ -30         │                       │ |
| │                     │  │   │ -40         │                       │ |
| │ Antenna:            │  │   └──────────────┘                       │ |
| │ Diameter: [0.3] m   │  │                                          │ |
| │ Freq:     [8] GHz   │  │                                          │ |
| │ Mode: ⦿ Target-track│  │                                          │ |
| │       ◯ Fixed off-  │  │                                          │ |
| │         nadir       │  │                                          │ |
| │                     │  │                                          │ |
| │ Target:             │  │                                          │ |
| │ • Moscow (55.75°N)  │  │                                          │ |
| │                     │  │                                          │ |
| │ Observers:          │  │                                          │ |
| │ • Helsinki (60.17°N)│  │                                          │ |
| │ • Stockholm (59.33°N│  │                                          │ |
| │   [+Add] [Edit]     │  │                                          │ |
| │                     │  │                                          │ |
| │ [▸ Advanced]        │  │                                          │ |
| │                     │  │                                          │ |
| │  [Run Simulation]   │  │                                          │ |
| └─────────────────────┘  └──────────────────────────────────────────┘ |
|                                                                         |
+-------------------------------------------------------------------------+
|                         Time Control                                    |
| ┌─────────────────────────────────────────────────────────────────────┐ |
| │ Current Time: 2025-01-15 12:05:30 UTC  (330 seconds from start)     │ |
| │                                                                       │ |
| │  [⏮ Step Back]  [▶ Play]  [⏭ Step Fwd]    Speed: [1x ▼] [2x] [5x]│ |
| │                                                                       │ |
| │  Start                                                         Stop  │ |
| │  |════════════════════o═══════════════════════════════════════|      │ |
| │  12:00                12:05:30                               13:00   │ |
| └─────────────────────────────────────────────────────────────────────┘ |
+-------------------------------------------------------------------------+
|                    Observer Timeseries Plots (Right 25%)                |
| ┌─────────────────────────────────────────────────────────────────────┐ |
| │ Helsinki (60.17°N, 24.94°E)              [Export CSV ▼]             │ |
| │ ┌───────────────────────────────────────────────────────────────┐   │ |
| │ │ Gain (dBi)                                                     │   │ |
| │ │  40 ┤                                                          │   │ |
| │ │  35 ┤    ╭─────╮                                              │   │ |
| │ │  30 ┤   ╱       ╲                                             │   │ |
| │ │  25 ┤  ╱         ╲                                            │   │ |
| │ │  20 ┤─╯           ╰────────────────────────────────────────   │   │ |
| │ │     └───────┬───────┬───────┬───────┬───────┬─────── Time    │   │ |
| │ │          12:00   12:15   12:30   12:45   13:00              │   │ |
| │ │            [Vertical red line at current time: 12:05:30]     │   │ |
| │ │   [Green shading for visible periods (elev ≥ 10°)]          │   │ |
| │ └───────────────────────────────────────────────────────────────┘   │ |
| ├─────────────────────────────────────────────────────────────────────┤ |
| │ Stockholm (59.33°N, 18.07°E)             [Export CSV ▼]             │ |
| │ ┌───────────────────────────────────────────────────────────────┐   │ |
| │ │ Gain (dBi)                                                     │   │ |
| │ │  40 ┤                                                          │   │ |
| │ │  35 ┤       ╭───╮                                             │   │ |
| │ │  30 ┤      ╱     ╲                                            │   │ |
| │ │  25 ┤    ╱         ╲                                          │   │ |
| │ │  20 ┤───╯           ╰──────────────────────────────────────   │   │ |
| │ │     └───────┬───────┬───────┬───────┬───────┬─────── Time    │   │ |
| │ │          12:00   12:15   12:30   12:45   13:00              │   │ |
| │ └───────────────────────────────────────────────────────────────┘   │ |
| └─────────────────────────────────────────────────────────────────────┘ |
+-------------------------------------------------------------------------+
|  Footer: About | Documentation | GitHub | Report Issue                 |
+-------------------------------------------------------------------------+
```

### 9.2 Tablet Layout (768px - 1279px)

- **Collapsible left sidebar**: Tap "≡ Menu" to show/hide configuration
- **Map takes full width** when sidebar collapsed
- **Time slider**: Always visible at bottom
- **Observer plots**: Stack below map (scrollable)
- **Touch-optimized controls**: Larger buttons, sliders

### 9.3 Mobile Layout (<768px)

- **Single-column layout**: Scroll vertically
- **Map first**: Primary view (60% of screen height)
- **Configuration**: Collapsible accordion panels
- **Time slider**: Sticky at bottom (always visible)
- **Observer plots**: Tabbed (one visible at a time)
- **Simplified controls**: Fewer options, larger tap targets

---

## 10. Detailed Use Cases (User Stories)

### Use Case 1: Evaluate Ground Station Interference

**Actor**: Sarah (Satellite Operator)

**Preconditions**:
- Sarah has TLE data for Kondor-FKA 2 satellite
- She knows target station (Moscow) and observer station (Helsinki) coordinates

**Main Flow**:
1. Sarah opens web tool in browser
2. Clicks "Upload TLE File" → selects `kondor-fka-2.txt`
3. Tool parses TLE and displays "KONDOR-FKA 2 (NORAD 62138)" in satellite dropdown
4. Sets time window:
   - Start: 2025-01-15 12:00:00 UTC
   - Stop: 2025-01-15 13:00:00 UTC
   - Time step: 10 seconds (default)
5. On interactive map, clicks Moscow location → tool sets as Target (red triangle marker)
6. Clicks "Add Observer" button → clicks Helsinki on map → tool adds as Observer (green square marker)
7. Configures antenna:
   - Dish diameter: 0.3m (default)
   - Frequency: 8 GHz (default)
   - Pointing mode: Target-track (default)
8. Leaves grid/contour settings at defaults (Advanced panel collapsed)
9. Clicks "Run Simulation" button
10. Tool computes for ~3 seconds, then displays:
    - Map with antenna gain contours overlaid
    - Satellite ground track (blue to red gradient)
    - Helsinki timeseries plot showing gain vs time
11. Sarah drags time slider to explore:
    - At t=300s (12:05:00), map shows strong sidelobe pointing toward Helsinki
    - Helsinki plot shows peak gain of -15 dBi at that moment
12. Sarah clicks time slider Play button → watches animated gain pattern over full hour
13. Identifies peak interference at 12:05:30 UTC
14. Clicks "Export" menu → "Download Helsinki CSV"
15. Opens CSV in Excel for further analysis

**Postconditions**:
- Sarah has quantitative data on interference levels
- She can report to management: "Peak sidelobe gain at Helsinki is -15 dBi at 12:05:30 UTC"

**Alternative Flows**:
- **A1**: If TLE epoch is old (>30 days), tool shows warning: "TLE is 45 days old - propagation may be inaccurate. Consider obtaining updated TLE."
- **A2**: If Helsinki is below horizon for entire pass, timeseries plot shows "No visible data (elevation < 10° for entire simulation)"

---

### Use Case 2: Compare Antenna Sizes

**Actor**: Ahmed (RF Engineer)

**Goal**: Evaluate how dish size affects sidelobe levels at observer station

**Main Flow**:
1. Ahmed runs first simulation with 0.3m dish (as in Use Case 1)
2. Notes Helsinki peak sidelobe gain: -15 dBi
3. Changes dish diameter to 0.5m (other parameters unchanged)
4. Clicks "Run Simulation" again
5. Tool recomputes (may load from cache if satellite state already computed)
6. New timeseries plot shows Helsinki peak gain: -22 dBi (7 dB improvement)
7. Ahmed clicks "Export" → "Export Configuration JSON" for both runs
8. Creates spreadsheet comparing results:
   - 0.3m dish: -15 dBi peak sidelobe
   - 0.5m dish: -22 dBi peak sidelobe
   - **Conclusion**: Larger dish reduces sidelobes by ~7 dB

**Enhancement (Future)**:
- Overlay mode: Show both 0.3m and 0.5m traces on same plot for direct comparison
- Batch mode: Submit multiple antenna sizes at once, generate comparison table automatically

---

### Use Case 3: Educational Demonstration

**Actor**: Prof. Martinez (Educator)

**Goal**: Show students how antenna patterns project onto geography and evolve over time

**Main Flow**:
1. Prof. Martinez sets up simple scenario in class:
   - ISS satellite (low orbit, easy to visualize)
   - Single ground station (university campus)
   - Fixed off-nadir pointing (30°) to demonstrate nadir-referenced beam
2. Connects laptop to projector, opens web tool
3. Selects ISS from satellite catalog
4. Sets 5-minute pass over North America (start/stop times)
5. Clicks campus location on map as Target
6. Adds 2 observers (nearby cities)
7. Configures antenna: 0.5m dish, 12 GHz, fixed off-nadir 30°
8. Runs simulation
9. Projects map on screen:
   - Students see antenna gain contours forming ellipse (not circle) due to off-nadir
   - Main lobe points 30° from nadir, not at target
10. Prof. Martinez clicks Play button:
    - Gain pattern moves across North America as ISS passes
    - Students observe sidelobes sweeping over observer cities
11. Pauses at key moment when sidelobe peak crosses observer
12. Shows 1D antenna pattern plot (static) alongside map:
    - "This is the theoretical pattern we derived in class"
    - "Now you see how it projects onto curved Earth surface"
13. Students ask questions, Prof. Martinez adjusts parameters live (dish size, frequency) to demonstrate effects

**Learning Outcomes**:
- Students understand difference between target-track and fixed off-nadir
- Visualize sidelobe structure (not just theory)
- See time-varying behavior of satellite antenna patterns

---

## 11. Validation & Success Metrics

### 11.1 Functional Validation Checklist

#### Core Features
- [ ] **All input parameters** configurable through UI (TLE, satellite, time, antenna, stations, grid)
- [ ] **Map displays correct gain contours** (verified against CLI tool output for identical inputs)
- [ ] **Time slider updates map smoothly** (no lag >200ms, contours animate correctly)
- [ ] **Observer timeseries plots** show gain vs time accurately
- [ ] **Timeseries match CLI tool** (same gain values ±0.1 dB for validation test case)
- [ ] **Visibility gating works** (below-horizon periods excluded or shown as gaps)
- [ ] **Satellite ground track** displayed correctly (subpoint follows expected path)
- [ ] **Station markers** positioned accurately (lat/lon match input)

#### Synchronization
- [ ] **Time slider ↔ map**: Dragging slider updates map contours immediately
- [ ] **Time slider ↔ plots**: Current time marker (vertical line) moves on timeseries plots
- [ ] **Plot click ↔ slider**: Clicking plot jumps time slider to that time
- [ ] **Play button**: Animation advances smoothly at specified speed

#### Export & Sharing
- [ ] **CSV export**: Download produces valid CSV with correct columns and data
- [ ] **PNG export**: Current frame downloads as image (1600×900px default)
- [ ] **Animation export**: GIF/MP4 generated with all frames at specified FPS
- [ ] **Configuration JSON export**: JSON contains all parameters, can be re-loaded
- [ ] **Shareable links**: URL with encoded parameters loads simulation correctly

### 11.2 Performance Validation

#### Response Times (95th percentile)
- [ ] **Time slider drag**: Map update <200ms
- [ ] **Observer plot update**: <100ms (when time changes)
- [ ] **Interactive operations** (TLE validation, antenna pattern): <1s
- [ ] **Batch job** (1 hour, 360 steps, 5 observers, 0.5° grid): Completes in <5 minutes

#### Scalability
- [ ] **10 observers**: No performance degradation (plots still update <100ms)
- [ ] **1000 time steps**: Handled in batch mode with progress indicator
- [ ] **Fine grid (0.1° resolution)**: Computes successfully (may take >5 min)

### 11.3 Usability Validation

#### Onboarding
- [ ] **New user can run first simulation** in <5 minutes (timed user study)
- [ ] **Example scenarios** work (pre-configured setups load and run successfully)
- [ ] **Tooltips appear** on hover for key UI elements
- [ ] **Error messages** are clear and actionable (tested with intentionally bad inputs)

#### Visual Quality
- [ ] **Results are visually intuitive** (non-expert can understand gain patterns from map)
- [ ] **Legend is readable** (font size, colors distinguishable)
- [ ] **Plots are publication-quality** (axis labels, grid lines, no artifacts)

#### Cross-Browser
- [ ] **Chrome 100+**: All features work, no console errors
- [ ] **Firefox 100+**: All features work
- [ ] **Safari 15+**: All features work
- [ ] **Mobile (view-only)**: Map and plots visible, basic navigation works

### 11.4 Success Metrics (Post-Launch)

**Engagement**:
- 80% of users complete at least one simulation within first session
- 50% of users export data (CSV or PNG) at least once
- 30% of users return within 7 days (repeat usage)

**Performance**:
- 95th percentile response time <200ms for interactive operations
- <5% of batch jobs fail or timeout
- Average simulation completion time <3 minutes (for typical 1-hour scenario)

**User Satisfaction** (survey):
- 80% rate tool as "easy to use" or "very easy to use"
- 90% say visualizations are "helpful" or "very helpful"
- 70% would recommend to colleague

---

## 12. Implementation Phases (Suggested Roadmap)

### Phase 1: Core Backend API (Week 1-2)
**Goal**: Wrap existing Python modules in REST API

**Tasks**:
1. Create FastAPI/Flask project structure
2. Implement `/api/validate-tle` endpoint
3. Implement `/api/simulate` endpoint (immediate mode only, no batch)
4. JSON serialization for `Config`, `SatelliteState`, `Grid` dataclasses
5. Test API with curl/Postman (observer timeseries, map frame data)

**Deliverable**: Working API that accepts Config JSON and returns simulation results

---

### Phase 2: Minimal Web UI (Week 3)
**Goal**: Basic frontend that can submit simulations and display static results

**Tasks**:
1. Create HTML/CSS/JS structure (or React/Vue app)
2. Configuration form with all input fields
3. "Run Simulation" button → POST to `/api/simulate`
4. Display observer timeseries as static plots (Plotly.js/Chart.js)
5. Display single map frame (t=0) with Leaflet/Mapbox

**Deliverable**: Users can configure and run simulations, see results (no time slider yet)

---

### Phase 3: Interactive Map (Week 4)
**Goal**: Full-featured map with contours, markers, ground track

**Tasks**:
1. Integrate mapping library (Leaflet recommended)
2. Add base layer selection (satellite/terrain/map)
3. Render gain contours from 2D array (use Leaflet.heat or custom GeoJSON)
4. Add target/observer markers (click to show popup)
5. Render satellite ground track (line from start to current time)
6. Add legend (color bar for gain levels)
7. Implement zoom/pan controls

**Deliverable**: Interactive map with all visual elements

---

### Phase 4: Time Slider & Animation (Week 5-6)
**Goal**: Enable temporal navigation and animation

**Tasks**:
1. Build time slider component (HTML5 range input or custom)
2. Pre-load all map frames into browser memory (if N < 1000)
3. Slider drag → update map contours immediately (fetch frame data from array)
4. Add Play/Pause/Step buttons
5. Animation loop (auto-advance time slider at specified FPS)
6. Synchronize current time marker on observer plots
7. Synchronize satellite subpoint on map (move along ground track)

**Deliverable**: Fully interactive time-based visualization

---

### Phase 5: Batch Mode & Caching (Week 7)
**Goal**: Support large simulations with background jobs

**Tasks**:
1. Implement job queue (Celery/RQ)
2. Modify `/api/simulate` to detect batch mode (N ≥ 1000) → return job_id
3. Implement `/api/jobs/{job_id}` status endpoint
4. Frontend: Poll for job status, show progress bar
5. Implement server-side caching (Redis for satellite state, map frames)
6. Implement client-side caching (IndexedDB for full results)

**Deliverable**: Users can submit long-duration simulations and get notified when complete

---

### Phase 6: Export & Sharing (Week 8)
**Goal**: Enable data export and shareable links

**Tasks**:
1. Implement CSV export (download observer timeseries as file)
2. Implement PNG export (current map frame as image)
3. Implement animation export (GIF/MP4 from all frames using imageio)
4. Implement configuration JSON export
5. Implement shareable links (encode Config → URL params)
6. Add "Copy Link" button, test URL loading

**Deliverable**: Users can export data and share simulations via URL

---

### Phase 7: Polish & Documentation (Week 9-10)
**Goal**: Finalize UI/UX and create documentation

**Tasks**:
1. Add tooltips to all input fields
2. Implement help modals ("What is off-nadir angle?")
3. Create example scenarios (pre-configured setups)
4. Responsive design testing (tablet/mobile)
5. Cross-browser testing (Chrome, Firefox, Safari, Edge)
6. Performance profiling and optimization
7. Write user documentation (README, tutorial, FAQ)
8. Deploy to staging environment for user acceptance testing

**Deliverable**: Production-ready web tool

---

## 13. Backend Modules to Reuse

The following Python modules from the existing CLI tool are production-ready and can be reused with minimal changes:

### 13.1 Core Computation Modules
| Module | Lines | Description | API Integration Effort |
|--------|-------|-------------|----------------------|
| `antenna.py` | 94 | Airy pattern gain calculations | **None** - Pure math, no changes needed |
| `geometry.py` | 219 | WGS84 transformations, ECEF conversions | **None** - Pure math |
| `pointing.py` | 103 | Boresight computation (both modes) | **None** - Pure math |
| `visibility.py` | 144 | Observer timeseries with elevation gating | **Minor** - Return dict instead of DataFrame for JSON |
| `maps.py` | 172 | Grid generation, parallel map frame computation | **Minor** - Return arrays instead of writing PNGs |
| `tle.py` | 265 | TLE parsing, epoch selection | **None** - Already string-based |
| `timebase.py` | 55 | Skyfield time array generation | **None** - Pure computation |
| `stations.py` | 92 | Station dataclass and utilities | **None** - Already a dataclass |
| `config.py` | 305 | Config dataclass with validation | **Minor** - Add JSON serialization methods |

### 13.2 Orchestration Modules (Need Refactoring)
| Module | Lines | Description | API Integration Effort |
|--------|-------|-------------|----------------------|
| `pipeline.py` | 262 | Main CLI orchestration | **Moderate** - Extract computation functions, remove file I/O |
| `batch_pipeline.py` | 423 | Batch mode orchestration | **Moderate** - Adapt for job queue instead of sequential loop |

### 13.3 Output Modules (Replace with API Responses)
| Module | Lines | Description | API Integration Effort |
|--------|-------|-------------|----------------------|
| `plots.py` | 400+ | Matplotlib/Cartopy rendering | **Major** - Keep for server-side PNG generation, but frontend does most rendering |
| `outputs.py` | 120+ | CSV/metadata writing | **Replace** - API returns JSON, frontend handles CSV export |

### 13.4 Integration Strategy

**Step 1**: Create API wrapper module (`api/computation.py`)
```python
from leo_sidelobe_gain import (
    antenna, geometry, pointing, visibility, maps, tle, timebase, pipeline
)

def run_simulation_api(config_dict: dict) -> dict:
    """
    Run full simulation pipeline and return results as JSON-serializable dict.

    Args:
        config_dict: Configuration parameters (parsed from API request)

    Returns:
        {
            "satellite_state": {...},
            "observer_timeseries": [{...}, {...}],
            "map_frames": [{...}, {...}, ...],
            "metadata": {...}
        }
    """
    # 1. Validate and parse config
    # 2. Select TLE
    # 3. Build timebase
    # 4. Compute satellite state (CACHE THIS)
    # 5. Compute boresight
    # 6. Compute observer timeseries (parallel)
    # 7. Compute map frames (parallel, CACHE THIS)
    # 8. Return all as JSON
```

**Step 2**: Add JSON serialization helpers
```python
def serialize_satellite_state(state: SatelliteState) -> dict:
    return {
        "r_ecef_m": state.r_ecef_m.tolist(),  # numpy → list
        "subpoint_lat_deg": state.subpoint_lat_deg.tolist(),
        "subpoint_lon_deg": state.subpoint_lon_deg.tolist()
    }
```

**Step 3**: Implement caching layer
```python
import hashlib
import json

def compute_or_fetch_satellite_state(tle, time_window, cache) -> SatelliteState:
    key = hashlib.sha256(json.dumps({
        "tle": tle.line1 + tle.line2,
        "start": time_window.start_dt_utc.isoformat(),
        "stop": time_window.stop_dt_utc.isoformat(),
        "step": time_window.time_step_sec
    }).encode()).hexdigest()

    if key in cache:
        return cache[key]

    # Compute fresh
    state = compute_satellite_state(...)
    cache[key] = state
    return state
```

---

## 14. Reference Documentation

### 14.1 Existing Documentation (CLI Tool)
- **PRD.md**: Original product requirements for CLI tool
  - Antenna model (Airy pattern, Bessel J1 formula)
  - Pointing modes (target-track, fixed-offnadir semantics)
  - TLE selection logic
  - Output specifications (CSV columns, metadata.json format)

- **README.md**: Usage examples, installation instructions
  - Example CLI commands
  - Sample TLE data (Kondor-FKA 2)
  - Output directory structure

- **CLAUDE.md**: Implementation notes, architecture decisions
  - Critical coordinate system fix (GCRS vs ECEF/ITRF)
  - Performance characteristics (satellite propagation ~1-2s per 1000 steps)
  - Parallelization strategy (multiprocessing.Pool for map frames)
  - Known limitations (no terrain masking in v1)

### 14.2 External References
- **Skyfield documentation**: https://rhodesmill.org/skyfield/
  - TLE propagation with SGP4
  - Topocentric coordinates (elevation, azimuth, range)
  - ITRF frame for Earth-fixed coordinates

- **Antenna pattern theory**:
  - Airy pattern (circular aperture): Balanis, "Antenna Theory" Chapter 2
  - Bessel J1 function: scipy.special.j1

- **Cartopy documentation**: https://scitools.org.uk/cartopy/
  - Geographic projections
  - Contouring on maps

---

## 15. Future Enhancements (Out of Scope for Version 1)

### 15.1 User Accounts & Persistence
- **User registration/login**: Save configurations, simulation history
- **Simulation library**: Browse past runs, re-run with modified parameters
- **Saved locations**: Store favorite target/observer stations
- **Collaboration**: Share simulations with team members, add annotations

### 15.2 Advanced Visualizations
- **3D antenna pattern**: Interactive 3D plot (Three.js, WebGL)
- **Polarization**: Linear/circular polarization options
- **Multi-frequency comparison**: Overlay patterns at different frequencies
- **Animation timeline**: Show satellite altitude, velocity, pointing angle vs time

### 15.3 Real-Time Mode
- **Live satellite tracking**: Fetch current TLEs from Celestrak/Space-Track
- **"Now" mode**: Show current antenna pattern in real-time
- **Prediction**: Forecast next pass with interference analysis
- **Alerts**: Email/SMS notification when sidelobe points at observer

### 15.4 Multi-Satellite Scenarios
- **Interference from multiple satellites**: Aggregate gain from N satellites at observer
- **Constellation analysis**: Starlink, OneWeb, Kuiper interference
- **Frequency coordination**: Check if multiple satellites interfere simultaneously

### 15.5 Physical Realism
- **Terrain masking**: Use SRTM elevation data for true horizon profiles
- **Atmospheric attenuation**: Frequency-dependent loss (rain fade, oxygen, water vapor)
- **Antenna aperture efficiency**: User-specified efficiency <1.0 (e.g., 0.6 typical)
- **Antenna blockage**: Central obstruction (feed/subreflector) effects
- **Polarization mismatch**: Cross-pol discrimination

### 15.6 Performance & Scalability
- **WebAssembly backend**: Compile Python modules to WASM for in-browser computation
- **Cloud deployment**: Auto-scaling workers (AWS Lambda, Google Cloud Functions)
- **API rate limiting**: Prevent abuse, implement quotas for public access
- **Pre-computed scenarios**: Database of common satellites/passes (instant load)

### 15.7 Batch Comparison
- **Side-by-side**: Compare two simulations in split-screen
- **Parameter sweep**: Automatically vary antenna size/frequency, generate comparison table
- **Optimization**: Find antenna parameters that minimize interference at observers

---

## 16. Appendix: Technical Specifications

### 16.1 Coordinate Systems

**WGS84 Geodetic**:
- Used for user input (lat/lon/alt)
- Latitude: -90° to 90° (North positive)
- Longitude: -180° to 180° (East positive)
- Altitude: Meters above WGS84 ellipsoid (not mean sea level)

**ECEF (Earth-Centered Earth-Fixed) / ITRF**:
- Used for internal computations
- Origin at Earth's center of mass
- Z-axis through North Pole
- X-axis through (0°N, 0°E) intersection of equator and prime meridian
- Rotating with Earth (fixed to Earth's surface)

**GCRS (Geocentric Celestial Reference System)**:
- Inertial frame (non-rotating)
- Used by Skyfield `.position.m` (DO NOT USE for ECEF - causes 8000+ km errors)
- **CRITICAL**: Always use `.frame_xyz(itrs).m` for ECEF coordinates

### 16.2 Antenna Gain Formula

**Circular Aperture (Airy Pattern)**:
```
P(θ) = [2*J1(x) / x]^2
x = (π*D/λ) * sin(θ)

where:
  J1 = Bessel function of the first kind, order 1
  D = dish diameter (meters)
  λ = wavelength = c / f (meters)
  θ = off-axis angle (radians)
  c = 3e8 m/s (speed of light)
```

**Peak Directivity** (aperture efficiency η = 1.0):
```
D0 = η * (π*D/λ)^2
```

**Gain in dBi**:
```
G_dBi(θ) = 10*log10(D0 * P(θ))
```

**Relative Gain in dB** (normalized to peak):
```
G_rel_dB(θ) = 10*log10(P(θ))
            = G_dBi(θ) - 10*log10(D0)
```

**Handle singularity at θ=0**:
```
lim (x→0) [2*J1(x)/x]^2 = 1  (by L'Hôpital's rule)
```

### 16.3 Elevation Angle Computation

**Topocentric coordinates** (observer-centered):
- Skyfield provides `.altaz()` method
- Altitude (elevation): Angle above horizon (0° = horizon, 90° = zenith)
- Azimuth: Angle from North (0° = N, 90° = E, 180° = S, 270° = W)
- Range: Slant distance from observer to satellite (meters)

**Visibility threshold**:
- Default: 10° minimum elevation
- Excludes times when satellite is below horizon or obstructed by terrain

### 16.4 Data Sizes & Performance

**Satellite state** (N time steps):
- r_ecef_m: N × 3 × 8 bytes = 24N bytes
- subpoint_lat_deg: N × 8 bytes
- subpoint_lon_deg: N × 8 bytes
- **Total**: ~40N bytes (~4 KB per 100 steps)

**Grid** (Ny × Nx resolution):
- lats_deg: Ny × 8 bytes
- lons_deg: Nx × 8 bytes
- ecef_m: Ny × Nx × 3 × 8 bytes = 24*Ny*Nx bytes
- **Example**: 500×500 grid = 24 * 250,000 = 6 MB

**Map frame** (single time step, Ny × Nx):
- gain_rel_db: Ny × Nx × 8 bytes
- elevation_deg: Ny × Nx × 8 bytes
- **Example**: 500×500 = 4 MB per frame
- **1000 frames**: 4 GB total (needs server-side storage, not client)

---

## 17. Glossary

- **ECEF**: Earth-Centered Earth-Fixed (coordinate system rotating with Earth)
- **GCRS**: Geocentric Celestial Reference System (inertial coordinate system)
- **ITRF**: International Terrestrial Reference Frame (realization of ECEF)
- **TLE**: Two-Line Element Set (orbital parameters for satellite)
- **NORAD**: North American Aerospace Defense Command (assigns satellite IDs)
- **SGP4**: Simplified General Perturbations 4 (orbital propagation model used by Skyfield)
- **WGS84**: World Geodetic System 1984 (Earth ellipsoid model)
- **Airy pattern**: Diffraction pattern of circular aperture (parabolic dish antenna)
- **Bessel function J1**: Special function used in Airy pattern formula
- **Off-axis angle**: Angle between antenna boresight and line-of-sight to observer
- **Boresight**: Main beam direction of antenna
- **Sidelobe**: Secondary radiation lobe (weaker than main lobe)
- **Nadir**: Direction straight down from satellite toward Earth center
- **Subpoint**: Ground point directly below satellite (latitude/longitude on Earth surface)
- **Elevation angle**: Angle above horizon from observer to satellite (0° = horizon, 90° = zenith)
- **Azimuth**: Compass direction from observer to satellite (0° = North, 90° = East)
- **Gain (dBi)**: Antenna gain in decibels relative to isotropic radiator
- **Relative gain (dB)**: Gain in decibels relative to boresight peak (0 dB at peak)

---

**End of PRD_WEB.md**
