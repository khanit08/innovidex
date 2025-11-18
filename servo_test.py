# servo_control_manual.py
# ควบคุมเซอร์โวมอเตอร์สูงสุด 5 ตัวผ่าน PowerShell แบบ Manual Input

from pyfirmata2 import Arduino
import time

# ───────────── 1) ตั้งค่าพอร์ต ─────────────
board = Arduino('COM8')  # เปลี่ยนเป็นพอร์ตของคุณ
print("✅ เชื่อมต่อบอร์ดสำเร็จ")

# ───────────── 2) ตั้งขา Servo ─────────────
# สมมติใช้ D3, D5, D6, D9, D10
servo_pins = {
    1: board.get_pin('d:6:s'),
    2: board.get_pin('d:3:s'),
    3: board.get_pin('d:5:s'),
    4: board.get_pin('d:10:s'),
    5: board.get_pin('d:12:s')
}

print("📍 พร้อมควบคุม Servo 5 ตัว")
print("พิมพ์: <หมายเลขเซอร์โว> <องศา>")
print("ตัวอย่าง: 1 90   → หมุน Servo #1 ไปที่ 90°")
print("พิมพ์ exit เพื่อออกจากโปรแกรม")

try:
    while True:
        cmd = input(">> ").strip()

        # ออกจากโปรแกรม
        if cmd.lower() == "exit":
            break

        try:
            num, angle = cmd.split()
            num = int(num)
            angle = int(angle)

            if num in servo_pins and 0 <= angle <= 180:
                servo_pins[num].write(angle)
                print(f"➡ Servo #{num} → {angle}°")
            else:
                print("⚠ หมายเลขหรือองศาไม่ถูกต้อง (Servo 1-5, องศา 0-180)")

        except ValueError:
            print("⚠ รูปแบบคำสั่งไม่ถูกต้อง (เช่น: 2 135)")

except KeyboardInterrupt:
    print("\n🛑 ผู้ใช้กดหยุดโปรแกรม")

finally:
    board.exit()
    print("🔌 ปิดการเชื่อมต่อแล้ว")
#servo_control_manual.py
