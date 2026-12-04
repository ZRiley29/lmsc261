import multiprocessing
import json
from datetime import datetime

import numpy as np
import requests
from scipy.interpolate import make_interp_spline


def run_py5(travel_time_seconds):
    import py5

    path = []
    travel = 0.0
    speed = 0.0
    last_update_ms = 0
    total_length = 0.0
    position_on_path = None
    img = None

    def add_line(end, steps=20):
        start = np.asarray(path[-1], dtype=float)
        end = np.asarray(end, dtype=float)
        for t in np.linspace(0, 1, steps + 1)[1:]:
            path.append((1 - t) * start + t * end)

    def add_bezier(control1, control2, end, steps=80):
        p0 = np.asarray(path[-1], dtype=float)
        p1 = np.asarray(control1, dtype=float)
        p2 = np.asarray(control2, dtype=float)
        p3 = np.asarray(end, dtype=float)
        for t in np.linspace(0, 1, steps + 1)[1:]:
            point = (
                (1 - t)**3 * p0 + 3 * (1 - t)**2 * t * p1 + 3 * (1 - t) * t**2 * p2 + t**3 * p3
            )
            path.append(point)

    def settings():
        py5.size(1000, 1000)

    def setup():
        nonlocal path, total_length, position_on_path, last_update_ms, speed, img
    
        py5.window_resizable(True)
        img = py5.load_image("map.png")

        path = [(182 , 609)] #x, y path coordinates. NEED TO SCALE WITH WINDOW
        add_line((370, 421))
        add_bezier((380, 409), (380, 409), (395, 409))
        add_line((545, 409))
        add_bezier((555, 409), (550, 415), (568, 397))
        add_line((648, 317))

        points = np.asarray(path) #create an array of points along the path
        distances = np.r_[
            0,
            np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))
        ]
        total_length = distances[-1]
        speed = total_length / max(travel_time_seconds, 1)
        position_on_path = make_interp_spline(distances, points, k=1)
        last_update_ms = py5.millis()

    def draw():
        nonlocal travel, last_update_ms
        

        py5.background(0)

        global scale, w, h, sc_hm, sc_wm
        
        scale = min(py5.width / img.width, py5.height / img.height)
        w = img.width * scale
        h = img.height * scale
        sc_wm = (py5.width - w) / 2 #Scale to center of Width
        sc_hm = (py5.height - h) / 2 #Scale to center of Height
        
        py5.image(img, sc_wm, sc_hm, w, h)

        py5.no_fill()
        py5.stroke(20)
        py5.stroke_weight(3)
        py5.begin_shape()
        for x, y in path:
            py5.vertex(float(x), float(y))
        py5.end_shape()

        current_time_ms = py5.millis()
        delta_seconds = (current_time_ms - last_update_ms) / 1000
        last_update_ms = current_time_ms
        travel = min(travel + speed * delta_seconds, total_length)

        x, y = position_on_path(travel)
        py5.no_stroke()
        py5.fill(220, 60, 60)
        py5.ellipse(float(x), float(y), 18, 18)

    py5.run_sketch(
        block=True,
        sketch_functions={
            "settings": settings,
            "setup": setup,
            "draw": draw,
        },
    )

def main():
    global arrival_time, current_time, station_key

    station_codes = {
    'Hynes' : 'place-hymnl',
    'Washington Street' : 'place-wascm',
    'Packards Corner' : 'place-brico',
    'Kenmore' : 'place-kencl',
    'Harvard Avenue' : 'place-harvd',
    'Reservoir' : 'place-rsmnl'
    }

    station_key = 'Reservoir'
    station_value = station_codes.get(station_key, 'place-hymnl')

    prediction_queries = {
    'filter[stop]' : station_value,
    'filter[route]' : 'Green-D',
    'filter[direction_id]' : '1', #implement tkinter parameter to change inbound or outbound direction
    'page[limit]' : 2
    } #filter search api results

    prediction_response = requests.get('https://api-v3.mbta.com/predictions?', params = prediction_queries)
    data = prediction_response.json()
    print(data)

    #
    #DIRECTION QUERY
    #if MID_TRIP, predicti current location by comparing arrival time in seconds to average trip time.
    #based on percent completion, start object from same percent along path.
    #

    arrival_time = data['data'][0]['attributes']['arrival_time'] #retrieve vehicle arrival time
    vehicle = data['data'][0]['relationships']['vehicle']['data']['id'] #retrieve vehicle id
    direction = data['data'][0]['attributes']['direction_id'] #retrieve direction binary

    dt = datetime.fromisoformat(arrival_time)
    travel_time_seconds = (dt - datetime.now(dt.tzinfo)).total_seconds()
    travel_time_seconds = max(travel_time_seconds, 1)

    arrival_seconds = dt.hour * 3600 + dt.minute * 60 + dt.second
    now = datetime.now()
    current_time = now.hour * 3600 + now.minute * 60 + now.second

    print(f'Current time is {current_time} seconds from midnight.')
    print(f'Train {vehicle} will arrive at {station_key} at {arrival_seconds} seconds from midnight.')
    print(f'Train {vehicle} will arrive at {station_key} in {arrival_seconds - current_time} seconds.') #calculate arrival time in seconds

    

    py5_process = multiprocessing.Process(
        target = run_py5,
        args = (travel_time_seconds,),
    )
    py5_process.start()

    import customtkinter as tk

    root = tk.CTk()
    root.title('Parameters')

    def button_clicked():
        nonlocal py5_process
        
        print('Click')
        sel_station = station_sel.get()
        sel_direction = direction_sel.get()
        #label.configure(text = 'Loading...')
        py5_process.terminate()
        station_key = sel_station
        py5_process = multiprocessing.Process(
            target = run_py5,
            args = (travel_time_seconds,)
        )
        py5_process.start()
        label.configure(text = f'Showing {sel_direction} train to {sel_station}.')


    station_sel = tk.CTkComboBox(root, values = ['Hynes', 'Washington Street', 'Packards Corner', 'Kenmore', 'Harvard Avenue', 'Reservoir'])
    station_sel.grid(row = 1, column = 0, pady = 5)

    direction_sel = tk.CTkComboBox(root, values = ['Inbound', 'Outbound'])
    direction_sel.grid(row = 2, column = 0, pady = 5)

    button = tk.CTkButton(root, text = 'Enter', command = button_clicked)
    button.grid(row = 3, column = 0, pady = 5 )

    label = tk.CTkLabel(root, text = 'Please choose a direction and destionation.')
    label.grid(row = 4, column = 0, pady = 5)


    try:
        root.mainloop()
    finally:
        py5_process.terminate()
        py5_process.join()

if __name__ == '__main__':
    main()

