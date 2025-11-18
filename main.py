from pyfirmata2 import Arduino
import time
from tkinter import Tk, Button, Label, Frame, messagebox

# ---------------------- Arduino Setup ----------------------
board = Arduino('COM8')
print("✅ เริ่มการทำงาน")

# ตั้งค่า Servo
servo_pan = board.get_pin('d:7:s')     # Pan servo (left-right)
servo_tilt = board.get_pin('d:8:s')    # Tilt servo (up-down)
servo_arm = board.get_pin('d:10:s')    # Arm servo
servo_grip = board.get_pin('d:5:s')    # Grip servo
servo_body = board.get_pin('d:12:s')   # Body rotation

# ---------------------- ฟังก์ชันควบคุมหุ่นยนต์ ----------------------
def reset():
    servo_body.write(90)           
    servo_pan.write(180)    # pan ยก
    servo_tilt.write(5)     # tilt ยืด
    servo_arm.write(30)    
    servo_grip.write(50)  
    time.sleep(2)

def grip_close():
    servo_grip.write(180) 
    time.sleep(1)

def grip_open():
    servo_grip.write(0)
    time.sleep(1)

def move_pan_tilt(pan_angle, tilt_angle):
    servo_pan.write(pan_angle)    
    servo_tilt.write(tilt_angle)  
    time.sleep(3)

# ---------------------- ลำดับการทำงานหลัก ----------------------
def run_sequence():
    try:
        print("▶ เริ่มลำดับการทำงาน")
        
        # ลำดับการทำงานของคุณ
        reset()
        grip_close()
        move_pan_tilt(10, 60)
        servo_body.write(0)
        time.sleep(1)
        move_pan_tilt(40, 20)
        servo_arm.write(70)
        time.sleep(1)
        grip_open()
        time.sleep(1)
        
        reset()
        print("✅ เสร็จสิ้นการทำงาน")
        messagebox.showinfo("สถานะ", "การทำงานเสร็จสมบูรณ์")
        
    except Exception as e:
        messagebox.showerror("ข้อผิดพลาด", f"เกิดข้อผิดพลาด: {str(e)}")
    finally:
        btn_start.config(state="normal")

# ---------------------- GUI Application ----------------------
def create_gui():
    root = Tk()
    root.title("ระบบควบคุมหุ่นยนต์ Arduino")
    root.geometry("400x300")
    
    # สร้างเฟรมหลัก
    main_frame = Frame(root, padx=20, pady=20)
    main_frame.pack(expand=True)
    
    # หัวข้อโปรแกรม
    Label(main_frame, text="ระบบควบคุมหุ่นยนต์", font=("Tahoma", 16)).pack(pady=10)
    
    # ปุ่มเริ่มการทำงาน
    global btn_start
    btn_start = Button(
        main_frame,
        text="เริ่มการทำงาน",
        command=lambda: [btn_start.config(state="disabled"), run_sequence()],
        bg="#4CAF50",
        fg="white",
        font=("Tahoma", 14),
        width=15,
        height=2
    )
    btn_start.pack(pady=20)
    
    # ปุ่มออกจากโปรแกรม
    Button(
        main_frame,
        text="ออกจากโปรแกรม",
        command=lambda: [board.exit(), root.destroy()],
        bg="#F44336",
        fg="white",
        font=("Tahoma", 12),
        width=12
    ).pack(pady=10)
    
    root.mainloop()

# ---------------------- เริ่มต้นโปรแกรม ----------------------
if __name__ == "__main__":
    create_gui()