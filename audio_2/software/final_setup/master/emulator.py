from access_point import AccessPoint
from machine import Pin
import time
import state_machine
import sound_handler as sh
import event_handler as eh


def parse_query_params(request):
    params = {}
    try:
        first_line = request.split('\r\n')[0].split('\n')[0]
        path_part = first_line.split(' ')[1]
        if '?' not in path_part:
            return params
        query = path_part.split('?', 1)[1]
        for pair in query.split('&'):
            if '=' in pair:
                key, value = pair.split('=', 1)
                params[key] = value
    except Exception:
        pass
    return params

def get_int_param(params, key, default=None):
    try:
        return int(params.get(key, default))
    except (TypeError, ValueError):
        return default

# ---- Statemaschine updaten ----
_goal_active_left = False
_goal_active_right = False

_last_wap_ball_event_ms = time.ticks_ms()                        

def handle_wap_ball_update(x, y):
    # TODO: Do we need to consider race conditions?
    
    # Update the position in the state machine
    old_x, old_y = state_machine.get_position()
    state_machine.set_last_position(old_x, old_y)
    state_machine.set_position(x, y)
    
    # Calculate the speed and update it in the state machine
    _wap_detect_speed(x, y, old_x, old_y)
    
    # Check if the ball is in the goal and update the score in the state machine if necessary
    _wap_detect_goal(x, y)

def _wap_detect_speed(x, y, old_x, old_y):
    global _last_wap_ball_event_ms
    now_ms = time.ticks_ms()
    dt_s = time.ticks_diff(now_ms, _last_wap_ball_event_ms) / 1000.0
    _last_wap_ball_event_ms = now_ms

    if dt_s > 0:
        dx = x - old_x
        dy = y - old_y
        distance = (dx * dx + dy * dy) ** 0.5
        speed = distance / dt_s
        state_machine.set_ball_speed(speed)
        
def _wap_detect_goal(x, y):
    global _goal_active_left, _goal_active_right

    w, h = state_machine.get_field_size()
    if w <= 0 or h <= 0:
        return

    # Torbereiche relativ zur gemeldeten Feldgroesse.
    goal_depth  = w * 0.06
    goal_y_low  = h * 0.375
    goal_y_high = h * 0.625

    in_left_goal  = x <= goal_depth and goal_y_low <= y <= goal_y_high
    in_right_goal = x >= (w - goal_depth) and goal_y_low <= y <= goal_y_high

    if in_left_goal and not _goal_active_left:
        _goal_active_left = True
        team1, team2 = state_machine.get_score()
        state_machine.set_score(team1, min(15, team2 + 1))
    elif not in_left_goal:
        _goal_active_left = False

    if in_right_goal and not _goal_active_right:
        _goal_active_right = True
        team1, team2 = state_machine.get_score()
        state_machine.set_score(min(15, team1 + 1), team2)
    elif not in_right_goal:
        _goal_active_right = False

# -------------------------------

def start(wap: AccessPoint):
    # Build-in LED
    led = Pin("LED", Pin.OUT)
    led.off()
    state_machine.set_field_size(1000, 600)
    
    time.sleep(2) 
    print("System bereit. Warte auf Eingabe...")

    while True:
        conn, request = wap.handle_request()
        if request:
            led.on()
            eh.mark_activity()

            if '/anpfiff' in request: sh.spiele_anpfiff()
            elif '/jubel' in request: sh.spiele_jubel()
            elif '/awww' in request: sh.spiele_awww()
            elif '/goal' in request: sh.spiele_goal()
            elif '/ger' in request: sh.spiele_hymne_ger()
            elif '/fcb' in request: sh.spiele_hymne_fcb()
            elif '/laola' in request: sh.spiele_laola_welle()
            elif '/schiri' in request: sh.spiele_schiri()
            elif '/boo' in request: sh.spiele_boo()
            elif '/grillen' in request: sh.spiele_grillen()
            elif '/volume' in request:
                params = parse_query_params(request)
                v = get_int_param(params, 'v')
                if v is not None:
                    sh.set_volume(v, wap)

            elif '/field' in request:
                params = parse_query_params(request)
                w = get_int_param(params, 'w')
                h = get_int_param(params, 'h')
                if w is not None and h is not None:
                    try:
                        state_machine.set_field_size(w, h)
                        eh.on_new_game_state(state_machine.to_game_state())
                    except ValueError:
                        pass

            elif '/ball' in request:
                params = parse_query_params(request)
                x = get_int_param(params, 'x')
                y = get_int_param(params, 'y')
                if x is not None and y is not None:
                    try:
                        handle_wap_ball_update(x, y)
                        eh.on_new_game_state(state_machine.to_game_state())
                    except ValueError:
                        pass

            wap.send_response(conn)
            led.off()

        eh.check_for_idle()