class GameState:
    # Layout (x=length, y=width):
    # (0,y) -- (x,y)
    #   |        |
    # (0,0) -- (x,0)

    # current x coordinate (in mm)
    current_x_coordinate: int = 0;
    # current y coordinate (in mm)
    current_y_coordinate: int = 0;
    # previous x coordinate (mm)
    previous_x_coordinate: int = 0;
    # previous y coordinate (mm)
    previous_y_coordinate: int = 0;
    # length of playing field (mm)
    playing_field_length: int = None;
    # width of playing field (mm)
    playing_field_width: int = None;
    # ball speed (mm/s)
    ball_speed: float = 0.0;
    # last ball possesion (0 = black/left, 1 = white/right)
    last_possession: int = None;
    # current score of left team
    score_left: int = 0;
    # current score right team
    score_right: int = 0;
