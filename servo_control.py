# servo_control.py
# ควบคุม Servo Motor ด้วย pyfirmata โดยส่งองศา 0–180 ผ่านขา PWM

from pyfirmata2 import Arduino        
import time                           

# ─────────────────── 1) เชื่อมต่อบอร์ด ───────────────────
board = Arduino('COM5')
print("เริ่มการทำงาน")
# ─────────────────── 2) ตั้งขาเป็นโหมด Servo ─────────────
# get_pin('d:9:s')
#  • 'd'  = digital pin
#  • '9'  = หมายเลขขา D9 (รองรับ PWM / Servo)
#  • 's'  = servo mode  (รับค่ามุม 0–180°)
servo_pin = board.get_pin('d:10:s')

print("📍 เริ่มควบคุมเซอร์โวมอเตอร์ที่ D9 (Ctrl-C เพื่อหยุด)")

try:
    while True:                 
            servo_pin.write(0)    
except KeyboardInterrupt:
    print("\n ผู้ใช้สั่งหยุดการทำงาน")

finally:
    board.exit()  # ปิดพอร์ตอย่างปลอดภัยเมื่อจบโปรแกรม
print("⏳ กำลังเชื่อมต่อกับบอร์ด...")
