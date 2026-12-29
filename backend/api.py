import functools
import pandas as pd
import numpy as np
from flask import (
    Blueprint, request, Response
)
import json
from LunaTrek import *

bp = Blueprint('api', __name__, url_prefix='/api')


points = dict()


@bp.route('/<int:i>/setpoint', methods=('POST', 'GET'))
def setpoint(i):
    global points
    if request.method == "POST":
        datajson = request.get_json(silent=True)
        starttime = datajson.get('starttime')
        endtime = datajson.get('endtime')
        lat = float(datajson.get('lat'))
        long = float(datajson.get('long'))
        freq_h = str(datajson.get('freq_h')) if datajson.get('freq_h') is not None else None
        period = int(datajson.get('period')) if datajson.get('period') is not None else None

        # if the latitude and longitude are same, no need to reload dems again
        if i in points and points[i].lat_deg==lat and points[i].long_deg==long:
            points[i].update_time(starttime, endtime, freq_h, period)
        else:
            points[i] = LunaTrek(lat, long, starttime, endtime, freq_h, period)
        
    return points[i].site_summary


@bp.route('/<int:i>/deletepoint')
def deletepoint(i):
    if i in points:
        del points[i]
        return {'status':'Success'}
    return {'status': 'Point does not exist'}


@bp.route('/<int:i>/landingwindows')
def landingwindows(i):
    return points[i].optimal_windows


@bp.route('/<int:i>/plotdata')
def plotdata(i):
    df = points[i].df
    n_angles = len(df)

    time_ms = (df['datetime_utc'].astype("int64") // 10**3).to_numpy(dtype=np.float64)
    angle_cols = ["SUN_Az", "SUN_Elev", "SUN_Crit", "EARTH_Az", "EARTH_Elev", "EARTH_Crit"]
    angles = np.asfortranarray(df[angle_cols].to_numpy(dtype=np.float32))

    az_deg = np.rad2deg(points[i].dems.az_rad).astype(np.float32)
    critical_deg = np.rad2deg(points[i].dems.critical_rad).astype(np.float32)
    n_horizon = len(az_deg)

    payload = time_ms.tobytes() + angles.tobytes(order="F") + az_deg.tobytes() + critical_deg.tobytes()
    response = Response(payload, mimetype="application/octet-stream")
    response.headers["X-Row-Count"] = f"{n_angles},{n_horizon}"
    return response


@bp.route('/<int:i>/terrain')
def terrain(i):
    dem_meta = []
    chunks = []

    for dem in points[i].dems.dems:
        arr = np.asarray(dem.data, dtype=np.float32)

        dem_meta.append({'res_mpp':float(dem.res_mpp), 'size':int(dem.size), 'radius_px':int(dem.radius_px), 'range_m':int(dem.range_end_m)})
        chunks.append(arr.tobytes())

    response = Response(b"".join(chunks), mimetype="application/octet-stream")
    response.headers["X-Meta"] = json.dumps(dem_meta)

    return response