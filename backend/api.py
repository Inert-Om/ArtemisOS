import functools
import pandas as pd
import numpy as np
from flask import (
    Blueprint, flash, redirect, render_template, request, session, url_for, jsonify
)
from LunaTrek import *

bp = Blueprint('api', __name__, url_prefix='/api')


pointdata = {}
def getdata(starttime, endtime, lat, long, freq='2h'):
    df = makeDF(starttime, endtime, freq)
    _, _, elev, slope = getMoonState(lat, long)
    df = calcRVect(lat, long, df)

    Spts = df[['SX', 'SY', 'SZ']].to_numpy()
    Epts = df[['EX', 'EY', 'EZ']].to_numpy()

    df['SCritTheta'], df['SAzimuthal'] = getCritAzimuthalAngle(lat, long, Spts, elevation_grid, dem_transform)
    df['ECritTheta'], df['EAzimuthal'] = getCritAzimuthalAngle(lat, long, Epts, elevation_grid, dem_transform)

    X_east, Y_north, eleveff = get360profile(lat, long)

    windows, shadow = findOptimalDatesNShadowPercent(df)

    dfselectedcols = ['datetime_utc', 'STheta', 'SCritTheta', 'SAzimuthal', 'ETheta', 'ECritTheta', 'EAzimuthal']
    dfdata = df[dfselectedcols].fillna(0).to_dict(orient='list')
    windowsselectedcols = windows.fillna(0).to_dict(orient='list')
    pointdata = jsonify(starttime=starttime, endtime=endtime, lat=lat, long=long, elev=float(elev), slope=float(slope), sunratio = float(shadow), X_east = X_east.tolist(), Y_north = Y_north.tolist(), eleveff = eleveff.tolist(), **dfdata, **windowsselectedcols)
    return pointdata

@bp.route('/data', methods=['POST', 'GET'])
def data():
    global pointdata
    datajson = request.get_json(silent=True)
    if datajson:
        starttime = datajson.get('starttime')
        endtime = datajson.get('endtime')
        lat = float(datajson.get('lat'))
        long = float(datajson.get('long'))
        pointdata = getdata(starttime, endtime, lat, long)

    return pointdata