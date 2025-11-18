import cv2
import numpy as np
import serial
import time

# Serial ไปยัง Arduino
arduino = serial.Serial('COM5', 9600)
time.sleep(2)

cap = cv2.VideoCapture(0)

# HSV ของแต่ละสี
color_ranges = {
    "red": [(0, 120, 70), (10, 255, 255)],
    "blue": [(94, 80, 2), (126, 255, 255)],
    "green": [(36, 50, 70), (89, 255, 255)],
    "gray": [(0, 0, 40), (180, 20, 220)]
}

def detect_color(hsv, color):
    lower, upper = color_ranges[color]
    mask = cv2.inRange(hsv, np.array(lower), np.array(upper))
    contours, _ = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    return contours

def send_cmd(cmd):
    print("Send:", cmd)
    arduino.write((cmd + '\n').encode())
    time.sleep(1.5)

# ลำดับงาน
steps = [
    ("red", "pick_red"),
    ("blue", "pick_blue"),
    ("green", "pick_green")
]

detected = []

while True:
    ret, frame = cap.read()
    if not ret:
        break

    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

    if len(detected) < len(steps):
        color_name, cmd_pick = steps[len(detected)]
        contours = detect_color(hsv, color_name)

        if contours:
            area = cv2.contourArea(max(contours, key=cv2.contourArea))
            if area > 500:
                send_cmd(cmd_pick)
                send_cmd("place_on_pole")
                detected.append(color_name)
                time.sleep(1)
    elif len(detected) == 3:
        send_cmd("move_pole_to_center")
        break

    cv2.imshow("Tracking", frame)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()