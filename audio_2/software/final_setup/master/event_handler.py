from game_state import GameState
import sound_handler as sh
import urandom
import time

TEAM_LEFT: int = 0      # Left = Black = Team 2
TEAM_RIGHT: int = 1     # Right = White = Team 1

IDLE_TIMEOUT_MS = 25_000                                   
IDLE_SOUNDS = [sh.spiele_grillen, sh.spiele_awww, sh.spiele_laola_welle]
_last_activity_ms: int = time.ticks_ms()

FAST_SHOT_SPEED_THRESHOLD = 2200.0         
JUBEL_COOLDOWN_MS = 3000                  
_last_jubel_ms = 0

_failed_goal_active_left = False
_failed_goal_active_right = False

previous_game_state: GameState = None

# --------------------------------------------------------------------------------
# Detect events

def on_new_game_state(new_game_state: GameState):
    global previous_game_state
    if previous_game_state  == None:
        previous_game_state = new_game_state
        return
    else:
        check_for_events(previous_game_state, new_game_state)
        previous_game_state = new_game_state

def check_for_events(previous_game_state: GameState, current_game_state: GameState):
    # Check events sequentially and stop as soon as one happened so sounds don't overlap
    if check_for_field_size_update(previous_game_state, current_game_state):
        return
    if check_for_successful_goal(previous_game_state, current_game_state):
        return
    if check_for_fast_shot(previous_game_state, current_game_state):
        return
    if check_for_failed_goal(previous_game_state, current_game_state):
        return
    check_for_idle()
   
def check_for_field_size_update(previous: GameState, current: GameState) -> bool:
    if (current.playing_field_length != previous.playing_field_length) or (current.playing_field_width != previous.playing_field_width):
        on_field_size_update(current.playing_field_length, current.playing_field_width)
        return True
    else:
        return False
    
def check_for_successful_goal(previous_game_state: GameState, current_game_state: GameState) -> bool:
    if previous_game_state.score_left < current_game_state.score_left:
        on_successful_goal(team=TEAM_LEFT, score_left=current_game_state.score_left, score_right=current_game_state.score_right)
        return True
    if previous_game_state.score_right < current_game_state.score_right:
        on_successful_goal(team=TEAM_RIGHT, score_left=current_game_state.score_left, score_right=current_game_state.score_right)
        return True
    return False
        
def check_for_failed_goal(previous_game_state: GameState, current_game_state: GameState) -> bool:
    # We assume a failed goal when getting close to the wall near the goal post
    length, width = current_game_state.playing_field_length, current_game_state.playing_field_width
    x, y = current_game_state.current_x_coordinate, current_game_state.current_y_coordinate
    
    goal_depth  = length * 0.03
    close_y_high = width * 0.7
    goal_y_high  = width * 0.625
    goal_y_low   = width * 0.375
    close_y_low  = width * 0.3
    
    y_in_range = (close_y_high > y > goal_y_high) or (goal_y_low > y > close_y_low)
    close_to_left_goal = x <= goal_depth and y_in_range
    close_to_right_goal = x <= (length - goal_depth) and y_in_range
    
    global _failed_goal_active_left, _failed_goal_active_right
    
    if close_to_left_goal and not _failed_goal_active_left:
        _failed_goal_active_left = True
        on_failed_goal(TEAM_LEFT)
        return True
    elif not close_to_left_goal:
        _failed_goal_active_left = False

    if close_to_right_goal and not _failed_goal_active_right:
        _failed_goal_active_right = True
        on_failed_goal(TEAM_RIGHT)
        return True
    elif not close_to_right_goal:
        _failed_goal_active_right = False
    
    return False

def check_for_fast_shot(previous_game_state: GameState, current_game_state: GameState) -> bool:
    global _last_jubel_ms
    now_ms = time.ticks_ms()
    
    threshold_met: bool = current_game_state.ball_speed >= FAST_SHOT_SPEED_THRESHOLD
    slowed_down: bool = current_game_state.ball_speed < previous_game_state.ball_speed
    cooldown_over: bool = time.ticks_diff(now_ms, _last_jubel_ms) >= JUBEL_COOLDOWN_MS
    
    if threshold_met and not slowed_down and cooldown_over:
        _last_jubel_ms = now_ms
        on_fast_shot(team=current_game_state.last_possession, speed=current_game_state.ball_speed)
        return True
    
    return False
            
def check_for_idle():
    now_ms = time.ticks_ms()
    time_diff_ms = time.ticks_diff(now_ms, _last_activity_ms)
    if time_diff_ms >= IDLE_TIMEOUT_MS:
        on_idle(time_diff_ms)
        
# --------------------------------------------------------------------------------
# React to events

def on_field_size_update(length: int, width: int):
    mark_activity()
    # If the size of the field changes, reset the game
    previous_game_state = GameState()
    previous_game_state.playing_field_length  = length
    previous_game_state.playing_field_width = width
    global _last_jubel_ms
    _last_jubel_ms = 0

def on_successful_goal(team: int, score_left: int, score_right: int):
    mark_activity()
    # Wenn ein Team sein zweites Tor erzielt, spiele die entsprechende Hymne ab. Ansonsten spiele den Torjubel.
    if team == TEAM_LEFT:
        print("Tor links! Spielstand: ", score_left, "-", score_right)
        if score_left == 2:
            sh.spiele_hymne_fcb()
        else:
            sh.spiele_goal()
    if team == TEAM_RIGHT:
        print("Tor rechts! Spielstand: ", score_left, "-", score_right)
        if score_left == 2:
            sh.spiele_hymne_ger()
        else:
            sh.spiele_goal()
        
def on_failed_goal(team: int):
    mark_activity()
    print("Team ", team, " hat das Tor verfehlt")
    sh.spiele_awww()

def on_fast_shot(speed: float):
    mark_activity()
    print("Schneller Schuss erkannt! Geschwindigkeit: ", speed)
    sh.spiele_jubel()

def on_idle(idle_time_ms: int):
    mark_activity()
    print("Nothing exciting has happened for ", idle_time_ms, "ms")
    # Zufaelligen Idle-Sound abspielen
    sound_func = _random_choice(IDLE_SOUNDS)
    sound_func()
    
def mark_activity():
    global _last_activity_ms
    _last_activity_ms = time.ticks_ms()

def _random_choice(seq):
    idx = urandom.getrandbits(8) % len(seq)
    return seq[idx]