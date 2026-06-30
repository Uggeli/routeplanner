import os, zipfile

S1 = (60.4500, 22.2600)
S2 = (60.4600, 22.2800)
S3 = (60.4700, 22.3000)
S4 = (60.4650, 22.3300)
DATE = "20260615"

_FILES = {
    "stops.txt": (
        "stop_id,stop_lat,stop_lon,stop_name\r\n"
        f"S1,{S1[0]},{S1[1]},Stop1\r\n"
        f"S2,{S2[0]},{S2[1]},Stop2\r\n"
        f"S3,{S3[0]},{S3[1]},Stop3\r\n"
        f"S4,{S4[0]},{S4[1]},Stop4\r\n"
    ),
    "routes.txt": (
        "route_id,route_short_name,route_type\r\n"
        "R1,1,3\r\n"
        "R2,2,3\r\n"
        "R9,9,3\r\n"
    ),
    "trips.txt": (
        "route_id,service_id,trip_id,direction_id\r\n"
        "R1,S_DAY,T1,0\r\n"
        "R2,S_DAY,T2,0\r\n"
        "R9,S_PREV,T9,0\r\n"
    ),
    "stop_times.txt": (
        "trip_id,stop_id,arrival_time,departure_time,stop_sequence,pickup_type\r\n"
        "T1,S1,08:00:00,08:00:00,1,0\r\n"
        "T1,S2,08:05:00,08:05:00,2,1\r\n"
        "T1,S3,08:12:00,08:12:00,3,0\r\n"
        "T2,S2,08:08:00,08:08:00,1,0\r\n"
        "T2,S4,08:20:00,08:20:00,2,0\r\n"
        "T9,S3,24:30:00,24:30:00,1,0\r\n"
        "T9,S4,25:00:00,25:00:00,2,0\r\n"
    ),
    "calendar.txt": (
        "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\r\n"
        "S_DAY,0,0,0,0,0,0,0,20260101,20261231\r\n"
        "S_PREV,0,0,0,0,0,0,0,20260101,20261231\r\n"
    ),
    "calendar_dates.txt": (
        "service_id,date,exception_type\r\n"
        "S_DAY,20260615,1\r\n"
        "S_PREV,20260614,1\r\n"
    ),
}

def write_tiny_gtfs(tmp_path):
    path = os.path.join(str(tmp_path), "tiny_gtfs.zip")
    with zipfile.ZipFile(path, "w") as zf:
        for name, content in _FILES.items():
            zf.writestr(name, content)
    return path
