# node2.py - Enhanced for Centered Red Donut Handling
import zmq
import json
import signal
import sys
import time
import threading
from pyfirmata2 import Arduino

# Arduino setup
try:
    board = Arduino('COM5')
    servo_pan = board.get_pin('d:4:s')    # Pan servo (left-right)
    servo_tilt = board.get_pin('d:8:s')   # Tilt servo (up-down)
    servo_arm = board.get_pin('d:10:s')   # Arm servo
    servo_grip = board.get_pin('d:11:s')  # Grip servo (servo 4 on pin 11)
    servo_body = board.get_pin('d:12:s')  # Body rotation
    print("✅ Connected to Arduino on COM5")
except Exception as e:
    print(f"❌ Failed to connect to Arduino: {e}")
    sys.exit(1)

# ZMQ setup
context = zmq.Context()
subscriber = context.socket(zmq.SUB)
subscriber.connect("tcp://localhost:5555")
subscriber.setsockopt_string(zmq.SUBSCRIBE, "donut_target")
subscriber.setsockopt_string(zmq.SUBSCRIBE, "red_search_mode")
subscriber.setsockopt_string(zmq.SUBSCRIBE, "no_target")
subscriber.setsockopt_string(zmq.SUBSCRIBE, "mission_status")

print("🤖 Innovedex 2025 Robot Control System Ready")

# Servo parameters
SERVO_HOME = 90
SERVO_PAN_RANGE = 80
SERVO_TILT_RANGE = 60
ARM_HOME_POS = 40
ARM_EXTEND_POS = 120
GRIP_OPEN = 70
GRIP_CLOSE = 110
BODY_HOME = 90
BODY_RANGE = 30

# Target positions for each color
TARGET_POSITIONS = {
    "donut_red": {"pan": 30, "tilt": 60, "arm": ARM_EXTEND_POS, "body": BODY_HOME-15},
    "donut_blue": {"pan": 90, "tilt": 60, "arm": ARM_EXTEND_POS, "body": BODY_HOME},
    "donut_green": {"pan": 150, "tilt": 60, "arm": ARM_EXTEND_POS, "body": BODY_HOME+15}
}

# System state
current_action = None
placed_colors = set()
is_red_searching = False
last_target_time = 0
mission_complete = False

def calculate_servo_angles(x, y, frame_width, frame_height):
    """Calculate servo angles based on object position"""
    x_norm = (x - frame_width/2) / (frame_width/2)
    y_norm = (y - frame_height/2) / (frame_height/2)
    
    pan_angle = SERVO_HOME - (x_norm * SERVO_PAN_RANGE)
    tilt_angle = SERVO_HOME - (y_norm * SERVO_TILT_RANGE * 0.7)
    body_angle = BODY_HOME + (x_norm * BODY_RANGE)
    
    # Constrain angles
    pan_angle = max(SERVO_HOME - SERVO_PAN_RANGE, min(SERVO_HOME + SERVO_PAN_RANGE, pan_angle))
    tilt_angle = max(SERVO_HOME - SERVO_TILT_RANGE, min(SERVO_HOME + SERVO_TILT_RANGE, tilt_angle))
    body_angle = max(BODY_HOME - BODY_RANGE, min(BODY_HOME + BODY_RANGE, body_angle))
    
    return pan_angle, tilt_angle, body_angle

def move_servos_smoothly(pan_angle, tilt_angle, arm_angle, grip_angle, body_angle, duration=0.5):
    """Move servos smoothly to target positions"""
    steps = int(duration * 10)
    if steps < 1: steps = 1
    
    current_pan = servo_pan.read() or SERVO_HOME
    current_tilt = servo_tilt.read() or SERVO_HOME
    current_arm = servo_arm.read() or ARM_HOME_POS
    current_grip = servo_grip.read() or GRIP_OPEN
    current_body = servo_body.read() or BODY_HOME
    
    pan_step = (pan_angle - current_pan) / steps
    tilt_step = (tilt_angle - current_tilt) / steps
    arm_step = (arm_angle - current_arm) / steps
    grip_step = (grip_angle - current_grip) / steps
    body_step = (body_angle - current_body) / steps
    
    for i in range(steps):
        if servo_pan: servo_pan.write(current_pan + pan_step * (i + 1))
        if servo_tilt: servo_tilt.write(current_tilt + tilt_step * (i + 1))
        if servo_arm: servo_arm.write(current_arm + arm_step * (i + 1))
        if servo_grip: servo_grip.write(current_grip + grip_step * (i + 1))
        if servo_body: servo_body.write(current_body + body_step * (i + 1))
        time.sleep(0.1)

def pickup_and_place(color, is_centered=False):
    """Pick up and place donut with special handling for centered red donut"""
    global current_action, placed_colors, mission_complete
    
    if current_action or color in placed_colors or mission_complete:
        return
    
    current_action = f"Placing {color}"
    print(f"🔄 Starting placement for {color} (centered: {is_centered})")
    
    try:
        # Special handling for centered red donut
        if color == "donut_red" and is_centered:
            print("🎯 Centered red donut detected - using servo 4 (pin 11) for grip")
            
            # 1. Move to center position
            move_servos_smoothly(
                SERVO_HOME, SERVO_HOME, 
                ARM_HOME_POS, GRIP_OPEN,
                BODY_HOME, 1.0
            )
            time.sleep(0.5)
            
            # 2. Extend arm straight forward
            if servo_arm: servo_arm.write(ARM_EXTEND_POS)
            time.sleep(1.0)
            
            # 3. Close grip using servo 4 (pin 11)
            if servo_grip: servo_grip.write(GRIP_CLOSE)
            time.sleep(1.0)
            
            # 4. Lift arm slightly
            if servo_arm: servo_arm.write(ARM_EXTEND_POS - 20)
            time.sleep(0.8)
            
        else:
            # Standard pickup sequence
            target = TARGET_POSITIONS[color]
            move_servos_smoothly(
                target["pan"], target["tilt"], 
                ARM_HOME_POS, GRIP_OPEN,
                target["body"], 1.0
            )
            time.sleep(0.5)
            
            if servo_grip: servo_grip.write(GRIP_CLOSE)
            time.sleep(1.0)
            
            if servo_arm: servo_arm.write(ARM_EXTEND_POS)
            time.sleep(0.8)
        
        # Common placement sequence
        # 5. Move to placement position
        move_servos_smoothly(
            SERVO_HOME, 60, ARM_EXTEND_POS, 
            GRIP_CLOSE, BODY_HOME, 1.0
        )
        time.sleep(0.8)
        
        # 6. Place the donut
        if servo_arm: servo_arm.write(ARM_HOME_POS)
        time.sleep(0.8)
        if servo_grip: servo_grip.write(GRIP_OPEN)
        time.sleep(0.5)
        
        # 7. Return to home position
        if servo_arm: servo_arm.write(ARM_HOME_POS)
        time.sleep(0.5)
        
        placed_colors.add(color)
        print(f"✅ Successfully placed {color}! ({len(placed_colors)}/3)")
        
        if len(placed_colors) == 3:
            mission_complete = True
            print("🎉 Mission complete! All donuts placed")
            move_servos_smoothly(SERVO_HOME, SERVO_HOME, ARM_HOME_POS, GRIP_OPEN, BODY_HOME, 1.5)
        
    except Exception as e:
        print(f"❌ Error during {color} placement: {e}")
    finally:
        current_action = None

def search_for_red():
    """Search for red donut by scanning"""
    global is_red_searching
    
    if is_red_searching or mission_complete:
        return
    
    is_red_searching = True
    print("🔴 Starting red donut search")
    
    try:
        # Scan left to right
        for angle in range(SERVO_HOME - SERVO_PAN_RANGE, SERVO_HOME + SERVO_PAN_RANGE, 20):
            if mission_complete: break
            move_servos_smoothly(angle, SERVO_HOME, ARM_HOME_POS, GRIP_OPEN, BODY_HOME + (angle - SERVO_HOME)/3, 0.3)
            time.sleep(0.3)
            
        # Scan right to left
        for angle in range(SERVO_HOME + SERVO_PAN_RANGE, SERVO_HOME - SERVO_PAN_RANGE, -20):
            if mission_complete: break
            move_servos_smoothly(angle, SERVO_HOME, ARM_HOME_POS, GRIP_OPEN, BODY_HOME + (angle - SERVO_HOME)/3, 0.3)
            time.sleep(0.3)
            
    finally:
        is_red_searching = False
        if not mission_complete:
            print("🔴 Red search completed")
            move_servos_smoothly(SERVO_HOME, SERVO_HOME, ARM_HOME_POS, GRIP_OPEN, BODY_HOME, 1.0)

def return_to_home():
    """Return to home position"""
    print("🏠 Returning to home position...")
    move_servos_smoothly(SERVO_HOME, SERVO_HOME, ARM_HOME_POS, GRIP_OPEN, BODY_HOME, 1.5)
    time.sleep(1.0)

def shutdown(sig, frame):
    print("\n🛑 Shutting down system")
    return_to_home()
    
    if board:
        board.exit()
    if subscriber:
        subscriber.close()
    if context:
        context.term()
    
    print("\n" + "="*50)
    print("📊 Mission Summary")
    print(f"🎯 Donuts placed: {len(placed_colors)}/3")
    print(f"📋 Order: {', '.join(placed_colors)}")
    print("="*50)
    print("✅ node2.py shutdown complete")
    sys.exit(0)

signal.signal(signal.SIGINT, shutdown)

# Initialize system
print("🏁 Initializing system...")
return_to_home()
time.sleep(2)
print("🚀 System ready!")

try:
    while not mission_complete:
        message = subscriber.recv_string()
        topic, payload = message.split(' ', 1)
        
        if topic == "donut_target":
            data = json.loads(payload)
            color = data["color"]
            last_target_time = time.time()
            
            pan_angle, tilt_angle, body_angle = calculate_servo_angles(
                data["x"], data["y"], 
                data["frame_width"], data["frame_height"]
            )
            
            move_servos_smoothly(
                pan_angle, tilt_angle, 
                ARM_HOME_POS, GRIP_OPEN,
                body_angle, 0.5
            )
            
            # Check if red donut is centered (within 10% of frame center)
            is_centered = (color == "donut_red" and 
                          abs(data["x"] - data["frame_width"]/2) < data["frame_width"]*0.1 and
                          abs(data["y"] - data["frame_height"]/2) < data["frame_height"]*0.1)
            
            if data.get("size", 0) > 0.08:
                if color == "donut_red":
                    pickup_and_place(color, is_centered)
                elif color == "donut_blue" and "donut_red" in placed_colors:
                    pickup_and_place(color)
                elif color == "donut_green" and "donut_red" in placed_colors and "donut_blue" in placed_colors:
                    pickup_and_place(color)
                
        elif topic == "red_search_mode" and payload == "1":
            if not is_red_searching and "donut_red" not in placed_colors and not mission_complete:
                search_thread = threading.Thread(target=search_for_red)
                search_thread.daemon = True
                search_thread.start()
                
        elif topic == "no_target" and payload == "1":
            if not is_red_searching and not current_action and not mission_complete:
                move_servos_smoothly(SERVO_HOME, SERVO_HOME, ARM_HOME_POS, GRIP_OPEN, BODY_HOME, 0.8)
                
        elif topic == "mission_status":
            if payload == "timeout":
                print("⏰ Mission timeout!")
                mission_complete = True
                return_to_home()
            elif payload.startswith("error"):
                print(f"❌ Error from node1: {payload[6:]}")
            elif payload == "manual_stop":
                print("🛑 Manual stop requested")
                mission_complete = True
                return_to_home()

except Exception as e:
    print(f"❌ System error: {e}")
    shutdown(None, None)