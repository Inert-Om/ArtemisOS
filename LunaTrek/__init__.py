import spiceypy as spice
import numpy as np
import pandas as pd
import rasterio
from rasterio.windows import Window
import os
import sys


def resource_path(rel_path: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.abspath("."))
    return os.path.join(base, rel_path)
path = resource_path("LunaTrek") + os.sep


# To verify if a geotiff is valid
def is_valid_geotiff(tif_path):
    try:
        with rasterio.Env(GDAL_NUM_THREADS="ALL_CPUS"):
            with rasterio.open(tif_path) as src:
                _ = src.read(1)
        return True
    except Exception:
        return False


# DEMs and PSR dataset in tiff formats, load whichever are available
dems = [['ldem_87s_5mpp.tif', 10000], ['LDEM_83S_10MPP_ADJ.tiff', 20000], ['LDEM_80S_20MPP_ADJ.tiff', 50000], ['LDEM_75S_30MPP_ADJ.tiff', 100000], ['LDEM_60S_60MPP_ADJ.tiff', 200000]]
psrs = ['LPSR_80S_20MPP_ADJ.tiff', 'LPSR_75S_120M_201608.tiff', 'LPSR_65S_240M_201608.tiff']
present_dems = [[pdems,dist] for dem, dist in dems if os.path.isfile(pdems:=os.path.join(path,'DEMs',dem))]
present_psrs = [ppsr for psr in psrs if os.path.isfile(ppsr:=os.path.join(path,'PSRs',psr))]

# SPICE Kernels
valid_exts = (".tls", ".tpc", ".tf", ".bpc", ".bsp", ".bc", ".ti", ".tsc")
for filename in sorted(os.listdir(kerneldir_path:=os.path.join(path, 'SPICE_Kernels'))):
    kernel_path = os.path.join(kerneldir_path, filename)
    if os.path.isfile(kernel_path) and filename.lower().endswith(valid_exts):
        spice.furnsh(kernel_path)


class geoTIFF():
    def __init__(self, lp, tif_path):
        self.lp = lp
        self.obs_xy = self.getxy(self.lp.up) # observer's coordinates in stereographic projection

        with rasterio.open(tif_path) as src:
            self.crs = src.crs
            self.res_mpp = src.res[0]
            self.nodata = src.nodata
            self.transform = src.transform
            self.inv_transform = ~src.transform
            self.A = np.array(self.inv_transform).reshape(3, 3)[:2, :2]
            self.b = np.array(self.inv_transform).reshape(3, 3)[:2, 2]

    # Projection of 3d coordinates to stereographic coordinates
    def getxy(self, vec_3d):
        return (2.0 * self.lp.R_m * vec_3d[..., 1::-1]) / (1.0 - vec_3d[..., 2:3])

    # From Stereographic coordinates to the row and column of dataset array
    def getcolrow(self, xy, b_off=0):
        b = self.b - b_off
        return np.floor(xy @ self.A.T + b).astype(np.int32)


class DEM(geoTIFF):
    def __init__(self, lp ,dem_path, range_end_m, h, d_start=0):
        super().__init__(lp, dem_path)
        self.range_end_m = range_end_m

        with rasterio.open(dem_path) as src:
            # defining the size of window and taking it from the DEM
            self.psi_max = range_end_m/self.lp.R_m
            self.radius_px = int(np.ceil(2*self.lp.R_m*(np.tan(np.pi/4+(self.lp.lat+self.psi_max)/2) - np.tan(np.pi/4 + self.lp.lat/2))/self.res_mpp)) + 2      # max elongation in stereographic projection is along local north of the point
            self.obs_colrow = self.getcolrow(self.obs_xy)
            self.colrow_off = self.obs_colrow.astype(np.int32) - self.radius_px
            self.size = 2 * self.radius_px + 1
            raw_data = src.read(1, window=Window(col_off=self.colrow_off[0], row_off=self.colrow_off[1], width=self.size, height=self.size), boundless=True, fill_value=src.nodata)     # taking a window around the observer according to given radius

            # Convert tiff sentinel nodata values to real np.nan
            self.data = raw_data.astype(np.float32)
            if src.nodata is not None:
                self.data[self.data == src.nodata] = np.nan
        
        self.obs_height = float(self.data[self.radius_px, self.radius_px])      # Observer's height

        r = self.radius_px
        self.local_patch = self.data[r-1: r+2, r-1: r+2].copy()     #take a local 3x3 patch for calculation of slope later

        # Setting up the p(d) vectors and heights of those points for calculation of critical angle later
        self.d = np.arange(d_start+self.res_mpp, range_end_m + 0.5 * self.res_mpp, self.res_mpp)
        self.psi = (self.d/self.lp.R_m)[None, :, None]
        self.p = self.lp.up[None, None, :] * np.cos(self.psi) + h[:, None, :] * np.sin(self.psi)
        self.xy = self.getxy(self.p)
        self.colrow = self.getcolrow(self.xy, b_off=self.colrow_off)
        self.heights = self.data[self.colrow[..., 1], self.colrow[..., 0]]


class DEMs:
    def __init__(self, lp, present_dems, az_res_deg=0.25):
        self.lp = lp
        self.az_rad = np.deg2rad(np.arange(0, 360, az_res_deg))
        n_rays = len(self.az_rad)

        self.h = np.outer(np.cos(self.az_rad), self.lp.north) + np.outer(np.sin(self.az_rad), self.lp.east)

        self.covered_until = np.zeros(n_rays, dtype=np.float64)
        self.critical_rad = np.full(n_rays, -np.pi/2.0, dtype=np.float64)
        self.obs_height = np.nan
        self.local_patch = None
        self.local_res_mpp = None
        self.dems = []

        for dem_path, range_end_m in present_dems:
            d_start = float(np.min(self.covered_until))
            if d_start >= range_end_m: continue     # skip the DEM if the range is already covered by previous DEM

            # skip the DEM if the window is corrupted
            try:
                dem = DEM(lp, dem_path, range_end_m, self.h, d_start)
                self.dems.append(dem)
            except Exception as e:
                print(f"[Warning] Skipping corrupted/unreadable DEM {dem_path}: {e}")
                continue

            # Lock observer height at finest DEM that covers the observer
            if np.isnan(self.obs_height) and not np.isnan(dem.obs_height):
                self.obs_height = dem.obs_height

            # Lock the local patch and its res_mpp at finest DEM
            if self.local_patch is None and not np.isnan(dem.local_patch).any():
                self.local_patch = dem.local_patch
                self.local_res_mpp = dem.res_mpp

            # Masking those heights of present DEM, which are already calculated in previous DEM to prevent overlapping of coarser DEM results over finer DEM results 
            active_mask = dem.d[None, :] > self.covered_until[:, None]
            valid_heights = np.where(active_mask, dem.heights, np.nan)

            has_valid = ~np.isnan(valid_heights)
            max_valid_d = np.max(np.where(has_valid, dem.d[None, :], 0.0), axis=1)
            self.covered_until = np.maximum(self.covered_until, max_valid_d)

            # Local Calculation of Critical Elevation Angles for each Azimuth Angle at step value az_res_deg
            R_heights = self.lp.R_m + valid_heights
            psi_2d = dem.psi[:, :, 0]
            vh_x = R_heights * np.sin(psi_2d)
            vh_y = R_heights * np.cos(psi_2d) - (self.lp.R_m + self.obs_height)

            theta_rad = np.arctan2(vh_y, vh_x)
            tier_crit = np.nanmax(theta_rad, axis=1)
            self.critical_rad = np.fmax(self.critical_rad, tier_crit)

        self.slope_deg, self.aspect_deg, self.roughness_m = self._terrain_metrics()

    def _terrain_metrics(self):
        patch = self.local_patch
        res = self.local_res_mpp
        if patch is None or np.isnan(patch).any():
            return np.nan, np.nan, np.nan

        # Horn's weighted 3x3 method to calculate slope angle
        dz_dx = ((patch[0,2]+2*patch[1,2]+patch[2,2]) - (patch[0,0]+2*patch[1,0]+patch[2,0])) / (8.0 * res)
        dz_dy = ((patch[0,0]+2*patch[0,1]+patch[0,2]) - (patch[2,0]+2*patch[2,1]+patch[2,2])) / (8.0 * res)

        slope_deg = float(np.rad2deg(np.arctan(np.hypot(dz_dx, dz_dy))))
        aspect_deg = float(np.rad2deg(np.arctan2(-dz_dx, -dz_dy)) % 360)    # face of slope faces which angle, aka downward azimuth direction

        roughness_m = float(np.std(patch))      # std deviation of the local window is roughness
        return slope_deg, aspect_deg, roughness_m


class PSR(geoTIFF):
    def __init__(self, lp, psr_path):
        super().__init__(lp, psr_path)
        self.obs_colrow = self.getcolrow(self.obs_xy)

        # Read if the location is a PSR or not and store it
        with rasterio.open(psr_path) as src:
            val = src.read(1, window=Window(col_off = self.obs_colrow[0], row_off = self.obs_colrow[1], width=1, height=1), boundless=True, fill_value=src.nodata)[0, 0]
            if src.nodata is not None and val == src.nodata:
                self.is_psr = np.nan
            else:
                self.is_psr = float(val) * src.scales[0] + src.offsets[0]


class PSRs:
    def __init__(self, lp, present_psrs):
        self.lp = lp
        self.is_psr = np.nan

        for psr_path in present_psrs:
            # Skip corrupted PSR
            try:
                psr = PSR(self.lp, psr_path)
            except Exception as e:
                print(f"[Warning] Skipping corrupted/unreadable PSR {psr_path}: {e}")
                continue    
            if np.isnan(self.is_psr) and not np.isnan(psr.is_psr):
                self.is_psr = psr.is_psr 
                break # stop at finer PSR dataset


class CelestialBody():
    def __init__(self, lp, targetbody, observer):
        self.lp = lp

        # Calculate Vectors between centres of observer planet and target body and also the vector from observer to centre of target body
        self.vec, _= spice.spkpos(targetbody, self.lp.df['et'], "MOON_ME", "LT+S", observer)
        self.relvec = self.vec - self.lp.obsvec

        # Elevation Angle
        self.elev_rad = np.arcsin(np.clip((self.relvec @ self.lp.up)/ np.linalg.norm(self.relvec, axis=-1), -1.0, 1.0))
        self.lp.df['{}_Elev'.format(targetbody)] = np.rad2deg(self.elev_rad)

        # Azimuthal Angle
        self.e_comp = self.relvec @ self.lp.east
        self.n_comp = self.relvec @ self.lp.north
        self.az_rad = np.arctan2(self.e_comp, self.n_comp)
        self.lp.df['{}_Az'.format(targetbody)] = np.rad2deg(self.az_rad)

        # Critical Elevation Angle by interpolating precomputed azimuth angles to celestial body's azimuthal angle
        self.crit_rad = np.interp(self.az_rad, self.lp.dems.az_rad, self.lp.dems.critical_rad, period=2*np.pi)
        self.lp.df['{}_Crit'.format(targetbody)] = np.rad2deg(self.crit_rad)


class LunaPosition():
    R_km = 1737.4
    R_m = R_km * 1000
    def __init__(self, lat, long, starttime, endtime, freq=None, period=None):
        # store latitude and longitude in radians and degrees
        self.lat_deg = lat
        self.long_deg = long
        self.lat, self.long = np.deg2rad([lat, long])

        # define local up, east and north unit vectors and that point's vector
        self.east = np.array([-np.sin(self.long), np.cos(self.long), 0.0])
        self.north = np.array([-np.sin(self.lat) * np.cos(self.long), -np.sin(self.lat) * np.sin(self.long), np.cos(self.lat)])
        self.up = np.array([np.cos(self.lat) * np.cos(self.long), np.cos(self.lat) * np.sin(self.long), np.sin(self.lat)])

        # DEMs
        self.dems = DEMs(self, present_dems)
        # PSRs
        self.psrs = PSRs(self, present_psrs)

        # Update observer's height according to readings in DEM
        obs_r_km = self.R_km + (self.dems.obs_height / 1000.0 if not np.isnan(self.dems.obs_height) else 0.0)
        self.obsvec = obs_r_km * self.up

        self.update_time(starttime, endtime, freq, period)

    # Function to reduce compute time, when only time duration is changed with no change in location i.e., latitude and longitude
    def update_time(self, starttime, endtime, freq=None, period=None):
        # define the timestamps in utc and et
        self.starttime = pd.Timestamp(starttime)
        self.endtime = pd.Timestamp(endtime)

        # if both period and freq aren't passed or are none then it takes it at 2hr frequency
        self.period = period
        self.freq="2h" if freq is None and period is None else freq
        dates = pd.date_range(start=self.starttime, end=self.endtime, freq=self.freq, periods=self.period)
        self.df = pd.DataFrame({
            "datetime_utc": dates,
            "iso_utc_str": dates.strftime("%Y-%m-%dT%H:%M:%SZ")
        })
        self.df['et'] = spice.str2et(self.df['iso_utc_str'])

        # Celestial Bodies: Sun and Earth
        self.sun = CelestialBody(self, "SUN", "MOON")
        self.earth = CelestialBody(self, "EARTH", "MOON")


class LunaTrek(LunaPosition):
    def __init__(self, lat, long, starttime, endtime, freq=None, period=None):
        super().__init__(lat, long, starttime, endtime, freq, period)

        self.optimal_windows, self.site_summary = self._analyze_visibility()

    # Function to reduce compute time, when only time duration is changed with no change in location i.e., latitude and longitude
    def update_time(self, starttime, endtime, freq=None, period=None):
        super().update_time(starttime, endtime, freq, period)
        self.optimal_windows, self.site_summary = self._analyze_visibility()

    # Calculate max hours of a celestial object not being in observer's POV
    def _max_outage_hours(self, vis_series, step_hours):
        outage = ~vis_series
        if not outage.any():
            return 0.0
        block_id = (outage != outage.shift()).cumsum()
        max_steps = outage.groupby(block_id).sum().max()
        return float(max_steps * step_hours)

    # Compute useful information from raw data
    def _analyze_visibility(self, sun_margin_deg=0.0):      # sun's aperture is 0.53 degree wide, set it aperture/2 if u want to see only full sun and -aperture/2 if u consider even a slighest edge to be visible
        sun_vis = self.df["SUN_Elev"] > (self.df["SUN_Crit"] + sun_margin_deg)
        earth_vis = self.df["EARTH_Elev"] > self.df["EARTH_Crit"]

        self.df["SUN_Visible"] = sun_vis
        self.df["EARTH_Visible"] = earth_vis

        # Grp all continuous visible blocks
        block_id = (sun_vis != sun_vis.shift()).cumsum()
        step_hours = (self.df['datetime_utc'].iloc[1] - self.df['datetime_utc'].iloc[0]).total_seconds() / 3600 if len(self.df) > 1 else 0.0

        windows = []
        for _, grp in self.df[sun_vis].groupby(block_id):
            sun_hours = len(grp) * step_hours
            earth_hours = float(grp['EARTH_Visible'].sum() * step_hours)

            sun_az_rad = np.deg2rad(grp['SUN_Az'].to_numpy())
            avg_sun_az = float(np.rad2deg(np.arctan2(np.mean(np.sin(sun_az_rad)), np.mean(np.cos(sun_az_rad)))) % 360)

            earth_grp = grp[grp['EARTH_Visible']]
            if not earth_grp.empty:
                avg_earth_el = round(float(earth_grp['EARTH_Elev'].mean()), 3)
                e_az_rad = np.deg2rad(earth_grp['EARTH_Az'].to_numpy())
                avg_earth_az = float(np.rad2deg(np.arctan2(np.mean(np.sin(e_az_rad)), np.mean(np.cos(e_az_rad)))) % 360)
            else:
                avg_earth_el = np.nan
                avg_earth_az = np.nan

            sun_clearance = grp["SUN_Elev"] - grp['SUN_Crit']   # difference of angle between elevation angle and critical angle

            windows.append({
                "start_utc": grp["datetime_utc"].iloc[0],
                "end_utc": grp["datetime_utc"].iloc[-1],
                "sun_duration_h": round(sun_hours, 2),
                "earth_overlap_h": round(earth_hours, 2),
                "earth_coverage_pct": round((earth_hours / sun_hours) * 100.0, 1) if sun_hours>0 else 0.0,
                "avg_sun_elev_deg": round(float(grp["SUN_Elev"].mean()), 3),
                "max_sun_elev_deg": round(float(grp["SUN_Elev"].max()), 3),
                "mean_sun_clearance_deg": round(float(sun_clearance.mean()), 3),
                "avg_sun_az_deg": round(avg_sun_az, 2),
                "avg_earth_elev_deg": avg_earth_el,
                "avg_earth_az_deg": avg_earth_az,
            })

        # sort the windows by sun duration first and earth duration second
        ranked_windows = sorted(windows, key=lambda w: (round(w['sun_duration_h'] / 4.0), w['earth_overlap_h']), reverse=True)

        lit_df = self.df[sun_vis]
        if not lit_df.empty:
            all_clearance = lit_df["SUN_Elev"] - lit_df["SUN_Crit"]
            mean_clearance = round(float(all_clearance.mean()), 3)
            max_clearance = round(float(all_clearance.max()), 3)
        else:
            mean_clearance = 0.0
            max_clearance = 0.0

        summary = {
            "lat_deg": self.lat_deg,
            "long_deg": self.long_deg,
            "total_sun_pct": round(float(sun_vis.mean() * 100.0), 2),
            "max_eclipse_hours": self._max_outage_hours(sun_vis, step_hours),
            "total_earth_pct": round(float(earth_vis.mean() * 100.0), 2),
            "max_earth_blackout_hours": self._max_outage_hours(
                earth_vis, step_hours
            ),
            "mean_sun_clearance_deg": mean_clearance,
            "max_sun_clearance_deg": max_clearance,
            "slope_deg": round(self.dems.slope_deg, 2),
            "aspect_deg": round(self.dems.aspect_deg, 2),
            "roughness_m": self.dems.roughness_m,
            "elevation_m": round(float(self.dems.obs_height), 2),
            "is_psr": self.psrs.is_psr,
        }

        return ranked_windows, summary