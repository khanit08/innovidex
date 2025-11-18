# virtual_arm_controller.py
# GUI ปุ่ม Virtual 6 ปุ่ม + กล้อง (OpenCV) ควบคุมแขนกลผ่าน pyfirmata2 + tkinter

import tkinter as tk
from tkinter import ttk
import threading
import time
import cv2
from PIL import Image, ImageTk
from pyfirmata2 import Arduino

# ===================== CONFIG =====================
PORT = "COM8"  # แก้เป็นพอร์ตของคุณ เช่น "COM3", "COM8", "/dev/ttyACM0"

# Mapping ขาเซอร์โว
PIN_GRIP = 5    # เซอร์โวคีบ (จับ/ปล่อย)
PIN_BASE = 12   # เซอร์โวฐาน (หมุนซ้าย/ขวา)
PIN_TILT = 6    # เซอร์โวก้ม/เงย ปลายแขน
PIN_ARM  = 10   # เซอร์โว "ยกฐานคีบ" หรือข้อถัดจากฐาน
PIN_PAN  = 3    # ยืดแขนเข้า/ออก (pan/extend)

# มุมเริ่มต้น (Home) — ปรับให้เหมาะกับแขนจริงของคุณ
HOME_ANGLES = {
    PIN_GRIP: 40,    # เปิดคีบ
    PIN_BASE: 0,     # ฐานหัน 0°
    PIN_TILT: 0,     # ปลายแขนเงยขึ้น
    PIN_ARM:  40,    # ต้นแขนยกเล็กน้อย
    PIN_PAN:  180    # ยืดแขนเข้า
}

# ความนุ่มนวลเวลาหมุน (องศาต่อสเต็ป และหน่วงเวลา)
STEP_DEG = 2
STEP_DELAY = 0.01
# ==================================================

# ---------- เชื่อมต่อ Arduino ----------
board = Arduino(PORT)

# เตรียมขา Servo
servo_grip = board.get_pin(f'd:{PIN_GRIP}:s')
servo_base = board.get_pin(f'd:{PIN_BASE}:s')
servo_tilt = board.get_pin(f'd:{PIN_TILT}:s')
servo_arm  = board.get_pin(f'd:{PIN_ARM}:s')
servo_pan  = board.get_pin(f'd:{PIN_PAN}:s')

# เก็บมุมปัจจุบัน (pyfirmata2 อ่านกลับไม่ได้ เราจึง track เอง)
current_angles = {p: None for p in [PIN_GRIP, PIN_BASE, PIN_TILT, PIN_ARM, PIN_PAN]}

# ======== กล้อง / วิดีโอ ========
cap = None           # cv2.VideoCapture object
camera_running = False
camera_lock = threading.Lock()

def clamp(v, lo=0, hi=180):
    return max(lo, min(hi, int(round(v))))

def write_servo(pin, angle):
    """สั่งเซอร์โวตามพินที่กำหนด พร้อมอัปเดต current_angles"""
    angle = clamp(angle)
    if pin == PIN_GRIP:   servo_grip.write(angle)
    elif pin == PIN_BASE: servo_base.write(angle)
    elif pin == PIN_TILT: servo_tilt.write(angle)
    elif pin == PIN_ARM:  servo_arm.write(angle)
    elif pin == PIN_PAN:  servo_pan.write(angle)
    current_angles[pin] = angle

def move_servo_smooth(pin, target, step=STEP_DEG, dt=STEP_DELAY):
    """หมุนแบบนุ่มนวล จากมุมปัจจุบัน → target"""
    tgt = clamp(target)
    cur = current_angles.get(pin)
    if cur is None:
        # ถ้ายังไม่เคยเซ็ต ให้กระโดดไปก่อนครั้งแรก (กันสะบัด)
        write_servo(pin, tgt)
        time.sleep(dt)
        return
    if cur == tgt:
        return
    sgn = 1 if tgt > cur else -1
    a = cur
    while (a - tgt) * sgn < 0:  # เดินเข้าเป้าทีละ step
        a += sgn * step
        if (a - tgt) * sgn > 0:  # เกินเป้าให้เท่ากับเป๊ะ
            a = tgt
        write_servo(pin, a)
        time.sleep(dt)

def log(msg):
    ts = time.strftime("%H:%M:%S")
    text_log.configure(state="normal")
    text_log.insert("end", f"[{ts}] {msg}\n")
    text_log.see("end")
    text_log.configure(state="disabled")

def set_buttons_state(state: str):
    for b in buttons:
        b.configure(state=state)

def init_home():
    log("ตั้งมุม Home ...")
    # ตั้งค่า Home ทีละตัว (กระโดดครั้งแรกเพื่อลดการสะบัด)
    for p in [PIN_GRIP, PIN_BASE, PIN_TILT, PIN_ARM, PIN_PAN]:
        write_servo(p, HOME_ANGLES[p])
        time.sleep(0.05)
    log("พร้อมใช้งานแล้ว ✅")

# ===================== ลำดับการทำงาน (Sequences) =====================
def seq_pick_to_90_release():
    """(ปุ่ม 1) หยิบ → หมุน 90° → วาง/ปล่อย"""
    log("เริ่ม: หยิบ→90°→ปล่อย")
    # ลงปลายแขนเล็กน้อยเพื่อหยิบ
    move_servo_smooth(PIN_TILT, 40)
    time.sleep(1)
    # จัดต้นแขน
    move_servo_smooth(PIN_ARM, 40)
    time.sleep(1)
    # คีบ
    move_servo_smooth(PIN_GRIP, 180)
    log("คีบแล้ว 🤏")
    time.sleep(1)
    # ยกปลายแขนขึ้น
    move_servo_smooth(PIN_TILT, 0)
    # หมุนฐานไป 90°
    move_servo_smooth(PIN_BASE, 90)
    log("หมุนฐานไป 90° 🔄")
    time.sleep(1)
    # ปล่อย
    move_servo_smooth(PIN_GRIP, 40)
    log("ปล่อยแล้ว 👐")
    # ยกขึ้น
    move_servo_smooth(PIN_TILT, 0)
    log("เสร็จ (ปุ่ม 1) ✅")

def seq_pick_to_180_release():
    """(ปุ่ม 2) หยิบ → หมุน 180° → วาง/ปล่อย"""
    log("เริ่ม: หยิบ→180°→ปล่อย")
    move_servo_smooth(PIN_TILT, 40)
    move_servo_smooth(PIN_ARM, 40)
    move_servo_smooth(PIN_GRIP, 180); log("คีบแล้ว 🤏")
    move_servo_smooth(PIN_TILT, 0)
    move_servo_smooth(PIN_BASE, 180); log("หมุนฐานไป 180° 🔄")
    move_servo_smooth(PIN_TILT, 40)
    move_servo_smooth(PIN_GRIP, 40);  log("ปล่อยแล้ว 👐")
    move_servo_smooth(PIN_TILT, 0)
    log("เสร็จ (ปุ่ม 2) ✅")

def seq_base_to_0():
    """(ปุ่ม 3) หมุนฐานกลับ 0° (อย่างเดียว)"""
    log("เริ่ม: หมุนฐานไป 0°")
    move_servo_smooth(PIN_BASE, 0)
    log("ฐานอยู่ที่ 0° ✅")

def seq_go_home():
    """(ปุ่ม 4) กลับ Home"""
    log("กลับ Home ...")
    # เพื่อความปลอดภัย: ยกปลายแขนขึ้นก่อนค่อยหมุนฐาน
    move_servo_smooth(PIN_TILT, 0)
    move_servo_smooth(PIN_ARM, HOME_ANGLES[PIN_ARM])
    move_servo_smooth(PIN_BASE, HOME_ANGLES[PIN_BASE])
    move_servo_smooth(PIN_PAN, HOME_ANGLES[PIN_PAN])
    move_servo_smooth(PIN_GRIP, HOME_ANGLES[PIN_GRIP])
    log("กลับ Home แล้ว ✅")

def seq_grip_test():
    """(ปุ่ม 5) ทดสอบคีบ/ปล่อย"""
    log("เริ่ม: ทดสอบคีบ/ปล่อย")
    move_servo_smooth(PIN_GRIP, 180); log("คีบ 🤏")
    time.sleep(0.4)
    move_servo_smooth(PIN_GRIP, 40);  log("ปล่อย 👐")
    time.sleep(0.2)
    move_servo_smooth(PIN_GRIP, 120); log("คีบกลาง 🤏")
    time.sleep(0.3)
    move_servo_smooth(PIN_GRIP, 40);  log("ปล่อย 👐")
    log("เสร็จ (ปุ่ม 5) ✅")

def seq_full_cycle():
    """
    (ปุ่ม 6) รอบเต็มตามที่คุณเคยทำ:
    หยิบ→90°→ปล่อย→ยก→180°→หยิบ→ยก→90°→ปล่อย (ตัวอย่างเดิม ปรับให้ครบ PIN_PAN)
    """
    log("เริ่ม: รอบเต็ม")
    # ชุดที่ 1: หยิบ -> 90 -> ปล่อย
    move_servo_smooth(PIN_TILT, 0)
    move_servo_smooth(PIN_PAN, 0)
    move_servo_smooth(PIN_BASE, 170);  log("ไป 170° 🔄")
    move_servo_smooth(PIN_TILT, 60)
    move_servo_smooth(PIN_ARM, 40)
    move_servo_smooth(PIN_GRIP, 180); log("คีบ 🤏")
    move_servo_smooth(PIN_ARM, 0)
    move_servo_smooth(PIN_TILT, 0)
    move_servo_smooth(PIN_BASE, 0);  log("ไป 0° 🔄")
    move_servo_smooth(PIN_ARM, 40)
    move_servo_smooth(PIN_GRIP, 40);  log("ปล่อย 👐")
    move_servo_smooth(PIN_TILT, 0)

    # ชุดที่ 2: ไป 135° -> คีบ -> กลับ 0 -> ปล่อย
    move_servo_smooth(PIN_ARM, 0)
    move_servo_smooth(PIN_BASE, 135);  log("ไป 135° 🔄")
    move_servo_smooth(PIN_ARM, 40)
    move_servo_smooth(PIN_TILT, 60)
    move_servo_smooth(PIN_GRIP, 180); log("คีบ 🤏")
    move_servo_smooth(PIN_ARM, 0)
    move_servo_smooth(PIN_TILT, 0)
    move_servo_smooth(PIN_BASE, 0);  log("ไป 0° 🔄")
    move_servo_smooth(PIN_ARM, 40)
    move_servo_smooth(PIN_GRIP, 40);  log("ปล่อย 👐")

    # ชุดที่ 3: ไป 60° -> คีบ -> กลับ 0 -> ปล่อย
    move_servo_smooth(PIN_ARM, 0)
    move_servo_smooth(PIN_TILT, 0)
    move_servo_smooth(PIN_BASE, 60);  log("ไป 60° 🔄")
    move_servo_smooth(PIN_ARM, 40)
    move_servo_smooth(PIN_TILT, 60)
    move_servo_smooth(PIN_GRIP, 180); log("คีบ 🤏")
    move_servo_smooth(PIN_ARM, 0)
    move_servo_smooth(PIN_TILT, 0)
    move_servo_smooth(PIN_BASE, 0);  log("ไป 0° 🔄")
    move_servo_smooth(PIN_ARM, 40)
    move_servo_smooth(PIN_GRIP, 40);  log("ปล่อย 👐")

    # ตัวอย่าง: ยืดแขนออก + วาง
    move_servo_smooth(PIN_TILT, 60)
    move_servo_smooth(PIN_GRIP, 180); log("คีบ 🤏")
    move_servo_smooth(PIN_BASE, 95);  log("ไป 95° 🔄")
    move_servo_smooth(PIN_PAN, 180)   # ยืดเข้า/ออก
    move_servo_smooth(PIN_GRIP, 40);  log("ปล่อย 👐")
    log("เสร็จ (ปุ่ม 6) ✅")

# ===================== GUI =====================
root = tk.Tk()
root.title("Virtual Start Buttons - Robotic Arm + Camera")
root.geometry("840x720")

# ===== Header =====
title_lbl = ttk.Label(root, text="Virtual Start Buttons + Camera", font=("Segoe UI", 16))
title_lbl.pack(pady=8)

status_var = tk.StringVar(value="กำลังตั้งค่า Home ...")
status_lbl = ttk.Label(root, textvariable=status_var, font=("Segoe UI", 11))
status_lbl.pack(pady=4)

# ===== กลุ่มปุ่มควบคุมแขน =====
frm = ttk.Frame(root)
frm.pack(pady=8)

ACTIONS = {
    "ปุ่ม 1: หยิบ→90°→ปล่อย":  seq_pick_to_90_release,
    "ปุ่ม 2: หยิบ→180°→ปล่อย": seq_pick_to_180_release,
    "ปุ่ม 3: ฐานไป 0°":        seq_base_to_0,
    "ปุ่ม 4: กลับ Home":        seq_go_home,
    "ปุ่ม 5: ทดสอบคีบ/ปล่อย":   seq_grip_test,
    "ปุ่ม 6: รอบเต็ม":          seq_full_cycle,
}

buttons = []
def on_click(action_name, func):
    def runner():
        set_buttons_state("disabled")
        status_var.set(f"กำลังทำงาน: {action_name}")
        try:
            func()
        except Exception as e:
            log(f"❌ Error: {e}")
        finally:
            status_var.set("พร้อม")
            set_buttons_state("normal")
    threading.Thread(target=runner, daemon=True).start()

# วางปุ่ม 6 ปุ่ม แถวละ 3 ปุ่ม
names = list(ACTIONS.keys())
for i, name in enumerate(names):
    btn = ttk.Button(frm, text=name, width=28,
                     command=lambda n=name: on_click(n, ACTIONS[n]))
    btn.grid(row=i//3, column=i%3, padx=6, pady=6, sticky="ew")
    buttons.append(btn)

# ===== กล้อง / วิดีโอ Section =====
cam_frame = ttk.LabelFrame(root, text="Camera")
cam_frame.pack(fill="x", padx=10, pady=6)

cam_controls = ttk.Frame(cam_frame)
cam_controls.pack(fill="x", padx=8, pady=6)

ttk.Label(cam_controls, text="Camera Index:").pack(side="left", padx=(0,6))
camera_index_var = tk.StringVar(value="0")
camera_index_entry = ttk.Entry(cam_controls, width=5, textvariable=camera_index_var)
camera_index_entry.pack(side="left")

fps_var = tk.StringVar(value="FPS: -")
size_var = tk.StringVar(value="Size: -")
ttk.Label(cam_controls, textvariable=fps_var).pack(side="left", padx=12)
ttk.Label(cam_controls, textvariable=size_var).pack(side="left", padx=6)

def start_camera():
    global cap, camera_running
    with camera_lock:
        if camera_running:
            log("กล้องกำลังทำงานอยู่แล้ว")
            return
        idx_text = camera_index_var.get().strip()
        try:
            idx = int(idx_text)
        except ValueError:
            log(f"❌ Camera index ไม่ใช่ตัวเลข: {idx_text}")
            return
        cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW)  # บน Windows ใช้ CAP_DSHOW ลดดีเลย์
        if not cap or not cap.isOpened():
            log(f"❌ เปิดกล้องไม่สำเร็จ (index={idx})")
            cap = None
            return
        # ตั้งขนาด (ถ้าต้องการ): cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640); cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        camera_running = True
        log(f"✅ เริ่มกล้อง index={idx}")
    threading.Thread(target=camera_loop, daemon=True).start()

def stop_camera():
    global cap, camera_running
    with camera_lock:
        camera_running = False
        if cap is not None:
            try:
                cap.release()
            except Exception:
                pass
            cap = None
        fps_var.set("FPS: -")
        size_var.set("Size: -")
        video_label.configure(image="")
        video_label.image = None
        log("🛑 หยุดกล้องแล้ว")

start_btn = ttk.Button(cam_controls, text="Start Camera", command=start_camera)
start_btn.pack(side="left", padx=6)
stop_btn = ttk.Button(cam_controls, text="Stop Camera", command=stop_camera)
stop_btn.pack(side="left", padx=6)

# พื้นที่แสดงภาพจากกล้อง
video_label = ttk.Label(cam_frame)
video_label.pack(padx=8, pady=(0,8))

def camera_loop():
    """อ่านเฟรมจากกล้อง และอัปเดตภาพใน Tkinter"""
    global cap, camera_running
    prev_time = time.time()
    frame_counter = 0
    fps_calc_interval = 0.5  # คำนวณ FPS ทุกๆ 0.5 วินาที
    last_fps_update = time.time()
    display_width = 640  # ปรับขนาดแสดงผล (กว้าง)

    while True:
        with camera_lock:
            running = camera_running
            local_cap = cap
        if not running or local_cap is None:
            break

        ret, frame = local_cap.read()
        if not ret:
            log("⚠️ อ่านเฟรมไม่สำเร็จ")
            time.sleep(0.02)
            continue

        # ข้อมูลขนาด
        h, w = frame.shape[:2]
        size_var.set(f"Size: {w}x{h}")

        # (ถ้าต้องการ Overlay เส้นกลางภาพ)
        # วาด crosshair แบบเบาๆ
        cx, cy = w // 2, h // 2
        cv2.line(frame, (cx-20, cy), (cx+20, cy), (0,255,0), 1)
        cv2.line(frame, (cx, cy-20), (cx, cy+20), (0,255,0), 1)

        # Resize เพื่อแสดงผลให้สวยใน Tk
        scale = display_width / float(w)
        disp_h = int(h * scale)
        frame_disp = cv2.resize(frame, (display_width, disp_h))

        # BGR -> RGB แล้วส่งเข้า ImageTk
        frame_rgb = cv2.cvtColor(frame_disp, cv2.COLOR_BGR2RGB)
        im = Image.fromarray(frame_rgb)
        imgtk = ImageTk.PhotoImage(image=im)

        # อัปเดตภาพใน main thread ผ่าน .after เพื่อความปลอดภัย
        def update_image(imgtk_ref):
            video_label.configure(image=imgtk_ref)
            video_label.image = imgtk_ref  # กัน GC

        video_label.after(0, update_image, imgtk)

        # คำนวณ FPS คร่าวๆ
        frame_counter += 1
        now = time.time()
        if now - last_fps_update >= fps_calc_interval:
            fps = frame_counter / (now - last_fps_update)
            fps_var.set(f"FPS: {fps:.1f}")
            frame_counter = 0
            last_fps_update = now

        # หน่วงเล็กน้อยเพื่อไม่ให้กิน CPU มากเกิน
        time.sleep(0.001)

# ===== ปุ่มหยุดฉุกเฉิน (Emergency) =====
def release_board():
    try:
        board.exit()
    except Exception:
        pass

def release_camera():
    global cap, camera_running
    with camera_lock:
        camera_running = False
        if cap is not None:
            try:
                cap.release()
            except Exception:
                pass
            cap = None

def emergency_exit():
    try:
        release_camera()
        release_board()
    finally:
        root.destroy()

em_btn = ttk.Button(root, text="🛑 ปิดโปรแกรม (Emergency)", command=emergency_exit)
em_btn.pack(pady=6)

# ===== Log ช่องล่าง =====
text_log = tk.Text(root, height=10, state="disabled")
text_log.pack(fill="both", expand=True, padx=10, pady=6)

# เริ่มด้วยตั้ง Home ใน thread
def boot_init():
    try:
        init_home()
    except Exception as e:
        log(f"❌ Error ตอนตั้ง Home: {e}")
    finally:
        status_var.set("พร้อม")

threading.Thread(target=boot_init, daemon=True).start()

def on_close():
    try:
        release_camera()
        release_board()
    finally:
        root.destroy()

root.protocol("WM_DELETE_WINDOW", on_close)
root.mainloop()
