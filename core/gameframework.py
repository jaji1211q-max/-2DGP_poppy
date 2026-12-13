from pico2d import (
    SDL_QUIT,
    clear_canvas,
    close_canvas,
    delay,
    get_events,
    get_time,
    open_canvas,
    update_canvas,
)


# Vsync paces frames to the monitor; this cap only matters when the driver
# ignores vsync, so the loop never spins faster than this.
MAX_FRAMES_PER_SECOND = 240
FRAME_DURATION = 1.0 / MAX_FRAMES_PER_SECOND
# A long stall (window drag, loading) is simulated as one short step so the
# world never jumps or tunnels through platforms afterwards.
MAX_DELTA_TIME = 1.0 / 30


def _quit_requested(game_world):
    # ``is True`` so plain worlds (or mocks) without the flag keep running.
    return getattr(game_world, "quit_requested", False) is True


def run(game_world):
    open_canvas(*game_world.canvas_size, sync=True)
    try:
        game_world.initialize()
        running = True
        previous_frame_time = get_time()

        while running:
            frame_start_time = get_time()

            for event in get_events():
                if event.type == SDL_QUIT:
                    running = False
                    break
                game_world.handle_event(event)
                if _quit_requested(game_world):
                    running = False
                    break

            if not running:
                break

            current_time = get_time()
            game_world.update(
                min(current_time - previous_frame_time, MAX_DELTA_TIME)
            )
            previous_frame_time = current_time

            clear_canvas()
            game_world.draw()
            update_canvas()

            frame_time = get_time() - frame_start_time
            delay(max(0.0, FRAME_DURATION - frame_time))
    finally:
        try:
            game_world.finalize()
        finally:
            close_canvas()
