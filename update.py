import cv2
import zmq
import time
import json
import signal
import sys
import threading
from ultralytics import YOLO
from pyfirmata2 import Arduino

# === Node 1: Detection Node ===
def run_node1():
    print("📦 กำลังโหลดโมเดล best.pt ...")
    model = YOLO("best.pt")
    print("✅ โหลดสำเร็จ")

    # ตั้งค่ากล้อง
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    max_camera_attempts = 3
    for attempt in range(max_camera_attempts):
        if cap.isOpened():
            print("✅ กล้องพร้อมใช้งาน")
            break
        print(f"❌ ไม่สามารถเปิดกล้องได้ (ครั้งที่ {attempt+1}/{max_camera_attempts})")
        time.sleep(2)
        if attempt == max_camera_attempts - 1:
            print("❌ ล้มเหลวในการเปิดกล้อง ตรวจสอบการเชื่อมต่อ")
            exit(1)

    # ตั้งค่า ZMQ
    context = zmq.Context()
    publisher = context.socket(zmq.PUB)
    publisher.bind("tcp://*:5555")
    time.sleep(1)

    CONFIDENCE_THRESHOLD = 0.8
    TARGET_CLASSES = ["donut_red", "donut_blue", "donut_green"]
    CLASS_COLORS = {
        "donut_red": (0, 0, 255),
        "donut_blue": (255, 0, 0),
        "donut_green": (0, 255, 0)
    }

    print("🎯 เริ่มการตรวจจับ (กด 'q' เพื่อหยุด)")
    print("📋 กฎกติกา: ตรวจจับโดนัท 3 สี และใช้ครีบผลักไปยังตำแหน่งที่กำหนด")

    # ตัวแปรสำหรับติดตามภารกิจ
    detected_colors = set()
    mission_active = True
    start_time = time.time()
    MISSION_TIMEOUT = 300  # 5 นาที

    try:
        while mission_active:
            ret, frame = cap.read()
            if not ret:
                print("❌ ไม่สามารถอ่านภาพได้")
                publisher.send_string("mission_status error_camera_read")
                break

            # ตรวจสอบเวลาทำภารกิจ
            elapsed_time = time.time() - start_time
            remaining_time = MISSION_TIMEOUT - elapsed_time
            
            if remaining_time <= 0:
                print("⏰ หมดเวลาทำภารกิจ!")
                publisher.send_string("mission_status timeout")
                mission_active = False
                break

            results = model(frame)[0]
            best_detection = None
            highest_conf = 0

            # หาโดนัทที่มี confidence สูงสุด
            for box in results.boxes:
                conf = float(box.conf)
                cls_id = int(box.cls[0])
                label = model.names[cls_id]

                if label not in TARGET_CLASSES or conf < CONFIDENCE_THRESHOLD:
                    continue

                if conf > highest_conf:
                    highest_conf = conf
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    center_x = (x1 + x2) // 2
                    center_y = (y1 + y2) // 2
                    box_area = ((x2 - x1) * (y2 - y1)) / (640 * 480)  # คำนวณขนาดสัมพัทธ์

                    best_detection = {
                        "label": label,
                        "x": center_x,
                        "y": center_y,
                        "conf": conf,
                        "bbox": (x1, y1, x2, y2),
                        "size": box_area
                    }

            # วาดผลการตรวจจับ
            if best_detection:
                label = best_detection["label"]
                x1, y1, x2, y2 = best_detection["bbox"]
                center_x, center_y = best_detection["x"], best_detection["y"]
                conf = best_detection["conf"]
                box_area = best_detection["size"]

                color = CLASS_COLORS.get(label, (128, 128, 128))
                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                cv2.circle(frame, (center_x, center_y), 5, color, -1)
                cv2.putText(frame, f"{label} {conf:.2f}", (x1, y1 - 10),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

                # ตรวจสอบว่าโดนัทสีแดงอยู่ตรงกลางหรือไม่
                is_centered = (label == "donut_red" and 
                              abs(center_x - 640/2) < 640*0.1 and
                              abs(center_y - 480/2) < 480*0.1)
                if is_centered:
                    cv2.putText(frame, "Centered Red Donut!", (x1, y1 - 30),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
                    print("🎯 พบโดนัทสีแดงตรงกลาง!")

                # เพิ่มสีที่พบ
                if label not in detected_colors:
                    detected_colors.add(label)
                    print(f"🎯 พบสีใหม่: {label} (รวม {len(detected_colors)}/3 สี)")

                # ส่งข้อมูลไป node2
                message = json.dumps({
                    "x": center_x,
                    "y": center_y,
                    "color": label,
                    "confidence": conf,
                    "new_color": label not in detected_colors,
                    "total_colors_found": len(detected_colors),
                    "mission_complete": len(detected_colors) == 3,
                    "size": box_area,
                    "frame_width": 640,
                    "frame_height": 480
                })
                publisher.send_string(f"donut_target {message}")
                print(f"📤 ส่งข้อมูล: {label} x={center_x}, y={center_y}, size={box_area:.3f}")

            else:
                publisher.send_string("no_target 1")

            # แสดงสถานะบนหน้าจอ
            status_y = 30
            cv2.putText(frame, f"Colors: {len(detected_colors)}/3", (10, status_y),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            status_y += 30
            colors_text = ", ".join(detected_colors) if detected_colors else "None"
            cv2.putText(frame, f"Found: {colors_text}", (10, status_y),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
            status_y += 30
            time_text = f"Time: {remaining_time:.0f}s"
            cv2.putText(frame, time_text, (10, status_y),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)

            if len(detected_colors) == 3:
                cv2.putText(frame, "MISSION COMPLETE!", (10, status_y + 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
                completion_message = json.dumps({
                    "action": "mission_complete",
                    "colors_found": list(detected_colors),
                    "completion_time": elapsed_time
                })
                publisher.send_string(f"mission_status {completion_message}")
                print("🎉 ภารกิจเสร็จสิ้น! พบโดนัทครบ 3 สีแล้ว")
                time.sleep(3)
                mission_active = False

            cv2.imshow("Competition Detection", frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                publisher.send_string("mission_status manual_stop")
                break

    except KeyboardInterrupt:
        print("🛑 หยุดด้วย Ctrl+C")
        publisher.send_string("mission_status manual_stop")

    finally:
        cap.release()
        cv2.destroyAllWindows()
        publisher.close()
        context.term()
        print("\n" + "="*50)
        print("📊 สรุปผลการแข่งขัน")
        print(f"🎯 สีที่พบ: {len(detected_colors)}/3")
        print(f"📋 รายการสี: {', '.join(detected_colors) if detected_colors else 'ไม่พบ'}")
        print(f"⏱️ เวลาที่ใช้: {time.time() - start_time:.1f} วินาที")
        print("✅ ปิด node1 เรียบร้อย")

# === Node 2: Robot Control Node ===
def run_node2():
    # Arduino setup
    max_arduino_attempts = 3
    board = None
    for attempt in range(max_arduino_attempts):
        try:
            board = Arduino('COM5')
            servo_pan = board.get_pin('d:4:s')    # Pan servo (left-right)
            servo_keep = board.get_pin('d:6:s') 
            servo_tilt = board.get_pin('d:8:s')   # Tilt servo (up-down)
            servo_arm = board.get_pin('d:10:s')   # Arm servo
            servo_grip = board.get_pin('d:11:s')  # Grip servo (servo 4 on pin 11)
            servo_body = board.get_pin('d:12:s')  # Body rotation
            print("✅ Connected to Arduino on COM5")
            break
        except Exception as e:
            print(f"❌ Failed to connect to Arduino (attempt {attempt+1}/{max_arduino_attempts}): {e}")
            if attempt == max_arduino_attempts - 1:
                print("❌ Could not connect to Arduino. Exiting...")
                sys.exit(1)
            time.sleep(2)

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
            time.sleep(0.05)  # ลดเวลาเพื่อเพิ่มความเร็ว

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
                    BODY_HOME, 0.8
                )
                time.sleep(0.3)
                
                # 2. Extend arm straight forward
                if servo_arm: servo_arm.write(ARM_EXTEND_POS)
                time.sleep(0.8)
                
                # 3. Close grip using servo 4 (pin 11)
                if servo_grip: 
                    servo_grip.write(GRIP_CLOSE)
                    print("🤝 Servo 4 (pin 11) gripping red donut")
                time.sleep(0.8)
                
                # 4. Lift arm slightly
                if servo_arm: servo_arm.write(ARM_EXTEND_POS - 20)
                time.sleep(0.6)
                
            else:
                # Standard pickup sequence
                target = TARGET_POSITIONS[color]
                move_servos_smoothly(
                    target["pan"], target["tilt"], 
                    ARM_HOME_POS, GRIP_OPEN,
                    target["body"], 0.8
                )
                time.sleep(0.3)
                
                if servo_grip: servo_grip.write(GRIP_CLOSE)
                time.sleep(0.8)
                
                if servo_arm: servo_arm.write(ARM_EXTEND_POS)
                time.sleep(0.6)
            
            # Common placement sequence
            move_servos_smoothly(
                SERVO_HOME, 60, ARM_EXTEND_POS, 
                GRIP_CLOSE, BODY_HOME, 0.8
            )
            time.sleep(0.6)
            
            if servo_arm: servo_arm.write(ARM_HOME_POS)
            time.sleep(0.6)
            if servo_grip: servo_grip.write(GRIP_OPEN)
            time.sleep(0.3)
            
            if servo_arm: servo_arm.write(ARM_HOME_POS)
            time.sleep(0.3)
            
            placed_colors.add(color)
            print(f"✅ Successfully placed {color}! ({len(placed_colors)}/3)")
            
            if len(placed_colors) == 3:
                mission_complete = True
                print("🎉 Mission complete! All donuts placed")
                move_servos_smoothly(SERVO_HOME, SERVO_HOME, ARM_HOME_POS, GRIP_OPEN, BODY_HOME, 1.2)
        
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
            for angle in range(SERVO_HOME - SERVO_PAN_RANGE, SERVO_HOME + SERVO_PAN_RANGE, 20):
                if mission_complete: break
                move_servos_smoothly(angle, SERVO_HOME, ARM_HOME_POS, GRIP_OPEN, BODY_HOME + (angle - SERVO_HOME)/3, 0.2)
                time.sleep(0.2)
            
            for angle in range(SERVO_HOME + SERVO_PAN_RANGE, SERVO_HOME - SERVO_PAN_RANGE, -20):
                if mission_complete: break
                move_servos_smoothly(angle, SERVO_HOME, ARM_HOME_POS, GRIP_OPEN, BODY_HOME + (angle - SERVO_HOME)/3, 0.2)
                time.sleep(0.2)
            
        finally:
            is_red_searching = False
            if not mission_complete:
                print("🔴 Red search completed")
                move_servos_smoothly(SERVO_HOME, SERVO_HOME, ARM_HOME_POS, GRIP_OPEN, BODY_HOME, 0.8)

    def return_to_home():
        """Return to home position"""
        print("🏠 Returning to home position...")
        move_servos_smoothly(SERVO_HOME, SERVO_HOME, ARM_HOME_POS, GRIP_OPEN, BODY_HOME, 1.2)
        time.sleep(0.8)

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
        print("✅ node2 shutdown complete")
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)

    # Initialize system
    print("🏁 Initializing system...")
    return_to_home()
    time.sleep(1)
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
                    body_angle, 0.4
                )
                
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
                    move_servos_smoothly(SERVO_HOME, SERVO_HOME, ARM_HOME_POS, GRIP_OPEN, BODY_HOME, 0.6)
                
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

# เรียกใช้งานทั้งสอง node ใน thread แยก
if __name__ == "__main__":
    node1_thread = threading.Thread(target=run_node1)
    node2_thread = threading.Thread(target=run_node2)
    
    node1_thread.daemon = True
    node2_thread.daemon = True
    
    node1_thread.start()
    node2_thread.start()
    
    try:
        node1_thread.join()
        node2_thread.join()
    except KeyboardInterrupt:
        print("🛑 ระบบถูกหยุดโดยผู้ใช้")
        sys.exit(0)