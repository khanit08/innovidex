# run_automated.py - ระบบควบคุมอัตโนมัติสำหรับ Innovedx 2025
import subprocess
import time
import os
import signal
import sys

def start_node(script_name):
    """เริ่มต้น node ด้วย subprocess"""
    return subprocess.Popen(
        [sys.executable, script_name],
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
    )

def cleanup(processes):
    """ทำความสะอาดและปิดกระบวนการทั้งหมด"""
    print("\n🛑 กำลังปิดระบบทั้งหมด...")
    for p in processes:
        try:
            os.kill(p.pid, signal.CTRL_BREAK_EVENT)
        except:
            pass
    time.sleep(2)
    print("✅ ปิดระบบเรียบร้อย")

def main():
    print("🚀 เริ่มระบบอัตโนมัติสำหรับ Innovedx 2025")
    print("="*50)
    
    # เริ่มต้นโหนดทั้งสอง
    processes = [
        start_node("node1.py"),
        start_node("node2.py")
    ]
    
    print("\n🔍 กำลังตรวจสอบระบบ...")
    time.sleep(5)  # รอให้ระบบเริ่มต้น
    
    try:
        # รอจนกว่าระบบจะทำงานเสร็จเอง
        while True:
            time.sleep(1)
            
            # ตรวจสอบว่าโหนดยังทำงานอยู่หรือไม่
            for p in processes:
                if p.poll() is not None:
                    print(f"⚠️ โหนด {processes.index(p)+1} หยุดทำงาน")
                    cleanup(processes)
                    return
    
    except KeyboardInterrupt:
        print("\nผู้ใช้ขอหยุดการทำงาน")
        cleanup(processes)

if __name__ == "__main__":
    main()