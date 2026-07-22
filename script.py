from datetime import datetime, timezone
import pandas as pd
from skyfield.api import EarthSatellite, Loader, Topos

# 1. Initialize Skyfield loader and timescale
load = Loader('~/skyfield-data')
ts = load.timescale()

# 2. Define Your Ground Station (Example: San Ramon, CA)
gs_lat = 37.7799
gs_lon = -121.9780
gs_elevation_m = 200  # meters above sea level
min_elevation_deg = 10.0  # Horizon clearance mask

ground_station = Topos(
    latitude_degrees=gs_lat,
    longitude_degrees=gs_lon,
    elevation_m=gs_elevation_m
)

# 3. Load Satellite TLEs from CelesTrak (e.g., Weather or Custom Group)
# You can swap out the URL for 'stations.txt', 'weather.txt', 'resource.txt', etc.
url = 'https://celestrak.org/NORAD/elements/gp.php?GROUP=weather&FORMAT=tle'
satellites = load.tle_file(url)
print(f"Loaded {len(satellites)} satellites from CelesTrak.")

# 4. Set Time Window for Scheduling (Next 24 Hours)
t0 = ts.now()

# Option A: Using Skyfield's built-in time addition (recommended)
t1 = ts.tt_jd(t0.tt + 1.0)
pass_records = []

# 5. Compute Passes for Each Satellite
# 5. Compute Passes for Each Satellite
for sat in satellites:
    t_events, events = sat.find_events(
        ground_station, t0, t1, altitude_degrees=min_elevation_deg
    )

    i = 0
    while i < len(events):
        if events[i] == 0:  
            aos_time = t_events[i]
            culminate_time = None
            max_el = 0.0
            los_time = None
            
            j = i + 1
            while j < len(events):
                if events[j] == 1:
                    culminate_time = t_events[j]
                    difference = sat - ground_station
                    topocentric = difference.at(culminate_time)
                    alt, az, _ = topocentric.altaz()
                    max_el = alt.degrees
                elif events[j] == 2:
                    los_time = t_events[j]
                    break
                j += 1
            
            # FIXED: Explicitly check against None instead of direct truth evaluation
            if aos_time is not None and los_time is not None:
                pass_records.append({
                    'Satellite': sat.name,
                    'AOS (UTC)': aos_time.utc_datetime(),
                    'Culmination (UTC)': culminate_time.utc_datetime() if culminate_time is not None else None,
                    'LOS (UTC)': los_time.utc_datetime(),
                    'Max Elevation (deg)': round(max_el, 1),
                    'Duration (s)': (los_time.utc_datetime() - aos_time.utc_datetime()).total_seconds()
                })
            i = j
        i += 1
# 6. Build Schedule DataFrame & Sort Chronologically
schedule_df = pd.DataFrame(pass_records)
if not schedule_df.empty:
    schedule_df = schedule_df.sort_values(by='AOS (UTC)').reset_index(drop=True)

# 7. Simple Conflict Resolution (Single Ground Station constraint)
# A single ground station can only talk to one satellite at a time.
# If AOS[n] < LOS[n-1], we have a conflict.
final_schedule = []
last_los = None

for _, row in schedule_df.iterrows():
    if last_los is None or row['AOS (UTC)'] >= last_los:
        row['Status'] = 'Scheduled'
        last_los = row['LOS (UTC)']
        final_schedule.append(row)
    else:
        # Conflict detected! Drop or flag it.
        row['Status'] = 'Dropped (Conflict)'
        final_schedule.append(row)

final_df = pd.DataFrame(final_schedule)
print("\n--- Ground Station Contact Schedule ---")
print(final_df[['Satellite', 'AOS (UTC)', 'LOS (UTC)', 'Max Elevation (deg)', 'Status']].to_string())