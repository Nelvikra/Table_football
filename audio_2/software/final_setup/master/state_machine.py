# State machine
from game_state import GameState


state_machine = {
    'x_coordinate':         0,      # uint16_t
    'y_coordinate':         0,      # uint16_t
    'last_x_coordinate':    0,      # uint16_t
    'last_y_coordinate':    0,      # uint16_t
    'width':                0,      # uint16_t
    'height':               0,      # uint16_t
    'ball_speed':           0.0,    # float
    'last_ball_ownership':  0,      # uint8_t
    'score_packed':         0       # 2 x 4 Bit = 1 Byte (Team1 lower 4 Bit, Team2 upper 4 Bit)
}


def set_score(team_1, team_2):
    if not (0 <= team_1 <= 15 and 0 <= team_2 <= 15):
        raise ValueError('Team score must be 0..15')
    state_machine['score_packed'] = (team_1 & 0x0F) | ((team_2 & 0x0F) << 4)


def get_score():
    # returns (team_1, team_2)
    value = state_machine['score_packed']
    return (value & 0x0F, (value >> 4) & 0x0F)


def set_position(x, y):
    if not (0 <= x <= 0xFFFF and 0 <= y <= 0xFFFF):
        raise ValueError('Position values must be 0..65535')
    state_machine['x_coordinate'] = x
    state_machine['y_coordinate'] = y


def get_position():
    # returns (x, y)
    return (state_machine['x_coordinate'], state_machine['y_coordinate'])


def set_last_position(x, y):
    if not (0 <= x <= 0xFFFF and 0 <= y <= 0xFFFF):
        raise ValueError('Last position values must be 0..65535')
    state_machine['last_x_coordinate'] = x
    state_machine['last_y_coordinate'] = y


def get_last_position():
    # returns (last_x, last_y)
    return (state_machine['last_x_coordinate'], state_machine['last_y_coordinate'])


def set_field_size(width, height):
    if not (0 <= width <= 0xFFFF and 0 <= height <= 0xFFFF):
        raise ValueError('Field size values must be 0..65535')
    state_machine['width'] = width
    state_machine['height'] = height


def get_field_size():
    # returns (width, height)
    return (state_machine['width'], state_machine['height'])


def set_ball_speed(speed):
    state_machine['ball_speed'] = float(speed)


def get_ball_speed():
    return float(state_machine['ball_speed'])


def set_last_ball_ownership(owner):
    if not (0 <= owner <= 0xFF):
        raise ValueError('Owner must be 0..255')
    state_machine['last_ball_ownership'] = owner


def get_last_ball_ownership():
    return state_machine['last_ball_ownership']


def to_game_state() -> GameState:
    game_state = GameState()
    game_state.current_x_coordinate, game_state.current_y_coordinate = get_position()
    game_state.previous_x_coordinate, game_state.previous_y_coordinate = get_last_position()
    game_state.playing_field_length, game_state.playing_field_width = get_field_size()
    game_state.ball_speed = get_ball_speed()
    game_state.last_possession = get_last_ball_ownership()
    score = get_score()
    game_state.score_left = ((score & 0xF0) >> 4)
    game_state.score_right = (score & 0x0F)

    return game_state