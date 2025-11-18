# node1.py - Enhanced for Competition Rules
import cv2
import zmq
import time
import json
from ultralytics import YOLO

print("📦 กำลังโหลดโมเดล best.pt ...")
model = YOLO("best.pt")
print("✅ โหลดสำเร็จ")

cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

if not cap.isOpened():
    print("❌ ไม่สามารถเปิดกล้องได้")
    exit(1)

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
MISSION_TIMEOUT = 300  # 5 นาที (300 วินาที) ตามกติกา

try:
    while mission_active:
        ret, frame = cap.read()
        if not ret:
            print("❌ ไม่สามารถอ่านภาพได้")
            break

        # ตรวจสอบเวลาทำภารกิจ
        elapsed_time = time.time() - start_time
        remaining_time = MISSION_TIMEOUT - elapsed_time
        
        if remaining_time <= 0:
            print("⏰ หมดเวลาทำภารกิจ!")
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
                
                best_detection = {
                    "label": label,
                    "x": center_x,
                    "y": center_y,
                    "conf": conf,
                    "bbox": (x1, y1, x2, y2)
                }

        # วาดผลการตรวจจับ
        if best_detection:
            label = best_detection["label"]
            x1, y1, x2, y2 = best_detection["bbox"]
            center_x, center_y = best_detection["x"], best_detection["y"]
            conf = best_detection["conf"]
            
            color = CLASS_COLORS.get(label, (128, 128, 128))
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            cv2.circle(frame, (center_x, center_y), 5, color, -1)
            cv2.putText(frame, f"{label} {conf:.2f}", (x1, y1 - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

            # เพิ่มสีที่พบในรายการ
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
                "mission_complete": len(detected_colors) == 3
            })
            
            publisher.send_string(f"donut_target {message}")
            print(f"📤 ส่งข้อมูล: {label} x={center_x}, y={center_y}")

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

        # ตรวจสอบว่าภารกิจเสร็จสิ้นหรือไม่
        if len(detected_colors) == 3:
            cv2.putText(frame, "MISSION COMPLETE!", (10, status_y + 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
            
            # ส่งสัญญาณเสร็จสิ้นภารกิจ
            completion_message = json.dumps({
                "action": "mission_complete",
                "colors_found": list(detected_colors),
                "completion_time": elapsed_time
            })
            publisher.send_string(f"mission_status {completion_message}")
            print("🎉 ภารกิจเสร็จสิ้น! พบโดนัทครบ 3 สีแล้ว")
            
            # รอ 3 วินาทีแล้วหยุด
            time.sleep(3)
            mission_active = False

        cv2.imshow("Competition Detection", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

except KeyboardInterrupt:
    print("🛑 หยุดด้วย Ctrl+C")

finally:
    cap.release()
    cv2.destroyAllWindows()
    publisher.close()
    context.term()
    
    # สรุปผล
    print("\n" + "="*50)
    print("📊 สรุปผลการแข่งขัน")
    print(f"🎯 สีที่พบ: {len(detected_colors)}/3")
    print(f"📋 รายการสี: {', '.join(detected_colors) if detected_colors else 'ไม่พบ'}")
    print(f"⏱️ เวลาที่ใช้: {time.time() - start_time:.1f} วินาที")
    print("✅ ปิด node1.py เรียบร้อย")