from CONSTANTS import *
import bots.random_square_bot
import bots.strongest_closest_square_bot
import bots.rec_strongest_clst_sq_bot

class Cube:
    def __init__(self, row, file, col, image = WHITE_CUBE_IMAGE, transparency = 255):
        self.row = row
        self.file = file
        self.col = col
        self.image = image
        self.transparency = transparency # (0 = invisible, 255 = fully opaque)
        self.z = 0

    def screen_position(self):
        x_offset = SCREEN.get_width() / 2
        y_offset = (SCREEN.get_height() - TOTAL_GRID_HEIGHT) / 2
        x_in_pixels = (self.file - self.row - 1) * CUBE_SIZE * 0.5 #(*0.5 : isometric maths)
        y_in_pixels = (self.file + self.row) * CUBE_SIZE * 0.25 #(*0.25 : isometric maths)
        layer_in_pixels = self.col * GAP_SIZE * CUBE_SIZE *0.5 #(*0.5 : isometric maths)

        screen_x = x_in_pixels + x_offset
        screen_y = y_in_pixels + y_offset - layer_in_pixels - self.z
        return screen_x, screen_y

    def draw(self):
        self.image.set_alpha(self.transparency)
        SCREEN.blit(self.image, self.screen_position())


class GridCube(Cube):
    def __init__(self, row, file, col, image = WHITE_CUBE_IMAGE, transparency = 255):
        super().__init__(row, file, col, image, transparency)
        self.z = 0
        self.broken_state_number = 0
        self.frame_timer = 0
        self.broken = False
        self.drop_offset = 0
        self.distance_fallen = 0
        self.velocity = 0
        self.state = "intact"

    def step_on(self):
        """Called once, the moment a player arrives on this cube."""
        if self.broken_state_number == NUMBER_OF_GRID_CUBE_IMAGES-1:
            self.state = "falling"
        else:
            self.broken_state_number += 1
            self.frame_timer = 0
            self.z -= 2
        #if self.frame_timer > 1:
        self.image = GRID_CUBE_IMAGES[self.broken_state_number]

    def update_broken_state(self):
        """Called every frame while the player is on this cube"""
        if self.state != "intact":
            return
        self.frame_timer += 1
        if self.frame_timer == FRAMES_BEFORE_CUBE_BREAKS:
            self.frame_timer = 0
            if self.broken_state_number < NUMBER_OF_GRID_CUBE_IMAGES-1:
                self.broken_state_number += 1
                self.z -= 2
            else:
                self.state = "falling"
                #BREAK_SOUND.play()
        self.image = GRID_CUBE_IMAGES[self.broken_state_number]

    def update_state(self, grid):
        if  self.state != "falling":
            return
        self.image = BLACK_CUBE_IMAGE
        self.velocity += GRAVITY
        self.distance_fallen += self.velocity
        self.z -= self.velocity  # moves by this frame's speed, not the running total

        for layers_down in range(1, NUMBER_OF_LAYERS+1):
            cube_below = grid.cube_dict.get((self.row, self.file, self.col - layers_down))
            if cube_below:
                landing_distance = GAP_SIZE * CUBE_SIZE * 0.5 * layers_down
                break
        else: # if there is no layer to fall to
            landing_distance = SCREEN.get_height()
        if self.distance_fallen >= landing_distance:
            self.state = "broken"
            grid.cube_dict.pop((self.row, self.file, self.col), None)
            POP_SOUND.play()

    def is_broken(self):
        return self.state == "broken"




class Player(Cube):
    def __init__(self, row, file, col, image, player_name):
        super().__init__(row, file, col, image)
        self.z = CUBE_SIZE * 0.5
        self.state = "alive"
        self.current_cube = None
        self.player_name = player_name
        self.distance_fallen = 0
        self.velocity = 0

    def update_falling_state(self, cube_below, number_of_layer_drops):
        if self.state != "falling":
            return
        pixels_between_layers = GAP_SIZE * CUBE_SIZE * 0.5 *  number_of_layer_drops # pixels between layers
        self.velocity += GRAVITY
        self.distance_fallen += self.velocity
        if self.distance_fallen >= pixels_between_layers and cube_below:
            self.distance_fallen = 0
            self.velocity = 0
            self.state = "alive"
            self.z = CUBE_SIZE * 0.5
            self.col -= number_of_layer_drops
        else:
            self.z = CUBE_SIZE * 0.5 - self.distance_fallen

    def update_state(self, grid):
        if  self.state == "eliminated":
            return
        if self.state == "falling":
            for i in range(1, NUMBER_OF_LAYERS+1):
                cube_below = grid.cube_dict.get((self.row, self.file, self.col - i))
                if cube_below:
                    self.update_falling_state(cube_below, i)
                    break
            else: # if there is no layer to fall to
                self.velocity += GRAVITY
                self.distance_fallen += self.velocity
                self.z = CUBE_SIZE * 0.5 - self.distance_fallen
                if self.distance_fallen >= SCREEN.get_height():
                    self.state = "eliminated"
            return
        cube = grid.cube_dict.get((self.row, self.file, self.col))
        if cube is None or cube.state == "falling":  # our cube is falling: let go and fall on our own
            self.distance_fallen = CUBE_SIZE * 0.5 - self.z  # keeps the player's height continuous
            self.velocity = 0
            self.state = "falling"
            return
        self.z = cube.z + CUBE_SIZE * 0.5
        if cube != self.current_cube:  # just arrived on a new cube
            self.current_cube = cube
            cube.step_on()
        else:
            cube.update_broken_state()


    def move(self, d_row, d_file, d_col, grid, list_of_players):
        if self.state != "alive":
            return
        target_position = (self.row + d_row, self.file + d_file, self.col + d_col)
        target_cube = grid.cube_dict.get(target_position)
        for player in list_of_players:
            if target_position == (player.row, player.file, player.col) and player.state != "eliminated": # collision
                return
        if target_cube and target_cube.state == "intact":
            self.row, self.file, self.col = target_position

    def bot_turn(self, grid, list_of_players):
        """
        :param self: type player/cube object
        :param grid: type grid object
        :param list_of_players: list of players
        :return:
        """
        if self.state != "alive":
            return

        dict_of_damage_values = {(coordinates): cube.broken_state_number for coordinates, cube in grid.cube_dict.items()}
        my_position = (self.row, self.file, self.col)
        others_positions = tuple((player.row, player.file, player.col) for player in list_of_players if player is not self and player.state != "eliminated")

        move = (0, 0)  # default: stay put
        try:
            result = bots.rec_strongest_clst_sq_bot.choose_move(my_position, dict_of_damage_values, others_positions)
            if result in VALID_BOT_MOVES:
                move = result
            else:
                print(f"{self.player_name} returned an invalid move: {result!r}")
        except Exception as error:
            print(f"{self.player_name} crashed: {error!r}")

        d_row, d_file = move
        self.move(d_row, d_file, 0, grid, list_of_players)



