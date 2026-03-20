import time
import math
import board
import busio
import digitalio
import usb_hid
from adafruit_mpu6050 import MPU6050
from adafruit_hid.mouse import Mouse
from adafruit_hid.keyboard import Keyboard
from adafruit_hid.keycode import Keycode


# --- I2C + sensor ---
i2c = busio.I2C(board.GP1, board.GP0)
mpu = MPU6050(i2c)
mouse = Mouse(usb_hid.devices)
keyboard = Keyboard(usb_hid.devices)

# --- Buttons ---
btn_left = digitalio.DigitalInOut(board.GP14)
btn_left.switch_to_input(pull=digitalio.Pull.UP)

btn_right = digitalio.DigitalInOut(board.GP15)
btn_right.switch_to_input(pull=digitalio.Pull.UP)

btn_scroll_up = digitalio.DigitalInOut(board.GP17)
btn_scroll_up.switch_to_input(pull=digitalio.Pull.UP)

btn_scroll_down = digitalio.DigitalInOut(board.GP16)
btn_scroll_down.switch_to_input(pull=digitalio.Pull.UP)

# --- Mode Button ---
mode_btn = digitalio.DigitalInOut(board.GP13)
mode_btn.switch_to_input(pull=digitalio.Pull.UP)

# --- Motion tuning ---
SCALE_X = 1.5
SCALE_Y = 1.5
DEADZONE = 5          # Gyro Mouse deadzone
GAME_DEADZONE = 15    # Game Mode deadzone
GAME_DEADZONE_UPDOWN = 18  # Slightly higher for UP/DOWN
SCROLL_INTERVAL = 0.1
SCROLL_SPEED = 1
SMOOTHING = 0.4
DOWN_MULTIPLIER = 1.5

print("Loaded: Gyro Mouse + Game Mode (Hold Keys)")

# --- State ---
filtered_pitch = 0
filtered_roll = 0
left_pressed = False
right_pressed = False
last_scroll_up = 0
last_scroll_down = 0
mode_index = 0  # 0 = Gyro Mouse, 1 = Game Mode
last_mode_press = 0

# Track held keys in Game Mode
pressed_state = {
    Keycode.UP_ARROW: False,
    Keycode.DOWN_ARROW: False,
    Keycode.LEFT_ARROW: False,
    Keycode.RIGHT_ARROW: False
}

# --- Helper: tilt to pitch/roll ---
def get_tilt_angles(ax, ay, az):
    roll = math.degrees(math.atan2(ay, az))
    pitch = math.degrees(math.atan2(-ax, math.sqrt(ay * ay + az * az)))
    return pitch, roll

def print_mode():
    if mode_index == 0:
        print("Mode: 🌀 Gyro Tilt Mouse")
    elif mode_index == 1:
        print("Mode: 🎮 Game Arrow Mode (Hold Keys)")

print_mode()

# --- Main Loop ---
while True:
    now = time.monotonic()
    ax, ay, az = mpu.acceleration
    pitch, roll = get_tilt_angles(ax, ay, az)
    roll, pitch = pitch, -roll

    # Filter noise
    filtered_pitch = filtered_pitch * (1 - SMOOTHING) + pitch * SMOOTHING
    filtered_roll = filtered_roll * (1 - SMOOTHING) + roll * SMOOTHING

    dx = dy = 0

    # --- Mode switch ---
    if not mode_btn.value and (now - last_mode_press > 0.5):
        mode_index = (mode_index + 1) % 2
        print_mode()
        last_mode_press = now
        time.sleep(0.2)

    # ===================================================
    # 🌀 GYRO MOUSE MODE
    # ===================================================
    if mode_index == 0:
        if abs(filtered_roll) > DEADZONE:
            dx = int((-filtered_roll / 45) * SCALE_X * 10)
        if abs(filtered_pitch) > DEADZONE:
            dy_value = (-filtered_pitch / 45) * SCALE_Y * 10
            if dy_value > 0:
                dy = int(dy_value * DOWN_MULTIPLIER)
            else:
                dy = int(dy_value)
        if dx or dy:
            mouse.move(x=dx, y=dy)
        # release all arrow keys if switching back
        for k in pressed_state:
            if pressed_state[k]:
                keyboard.release(k)
                pressed_state[k] = False

    # ===================================================
    # 🎮 GAME MODE — tilt sends arrow keys (Hold Keys + Deadzone)
    # ===================================================
    elif mode_index == 1:
        # UP/DOWN
        if filtered_pitch > GAME_DEADZONE_UPDOWN:
            if not pressed_state[Keycode.UP_ARROW]:
                keyboard.press(Keycode.UP_ARROW)
                pressed_state[Keycode.UP_ARROW] = True
        else:
            if pressed_state[Keycode.UP_ARROW]:
                keyboard.release(Keycode.UP_ARROW)
                pressed_state[Keycode.UP_ARROW] = False

        if filtered_pitch < -GAME_DEADZONE_UPDOWN:
            if not pressed_state[Keycode.DOWN_ARROW]:
                keyboard.press(Keycode.DOWN_ARROW)
                pressed_state[Keycode.DOWN_ARROW] = True
        else:
            if pressed_state[Keycode.DOWN_ARROW]:
                keyboard.release(Keycode.DOWN_ARROW)
                pressed_state[Keycode.DOWN_ARROW] = False

        # LEFT/RIGHT (inverted)
        if filtered_roll > GAME_DEADZONE:
            if not pressed_state[Keycode.LEFT_ARROW]:
                keyboard.press(Keycode.LEFT_ARROW)
                pressed_state[Keycode.LEFT_ARROW] = True
        else:
            if pressed_state[Keycode.LEFT_ARROW]:
                keyboard.release(Keycode.LEFT_ARROW)
                pressed_state[Keycode.LEFT_ARROW] = False

        if filtered_roll < -GAME_DEADZONE:
            if not pressed_state[Keycode.RIGHT_ARROW]:
                keyboard.press(Keycode.RIGHT_ARROW)
                pressed_state[Keycode.RIGHT_ARROW] = True
        else:
            if pressed_state[Keycode.RIGHT_ARROW]:
                keyboard.release(Keycode.RIGHT_ARROW)
                pressed_state[Keycode.RIGHT_ARROW] = False

    # --- Scroll Buttons ---
    if not btn_scroll_up.value and (now - last_scroll_up > SCROLL_INTERVAL):
        mouse.move(wheel=SCROLL_SPEED)
        last_scroll_up = now
    if not btn_scroll_down.value and (now - last_scroll_down > SCROLL_INTERVAL):
        mouse.move(wheel=-SCROLL_SPEED)
        last_scroll_down = now

    # --- Click Buttons ---
    if not btn_left.value and not left_pressed:
        mouse.press(Mouse.LEFT_BUTTON)
        left_pressed = True
    elif btn_left.value and left_pressed:
        mouse.release(Mouse.LEFT_BUTTON)
        left_pressed = False

    if not btn_right.value and not right_pressed:
        mouse.press(Mouse.RIGHT_BUTTON)
        right_pressed = True
    elif btn_right.value and right_pressed:
        mouse.release(Mouse.RIGHT_BUTTON)
        right_pressed = False

    time.sleep(0.02)

