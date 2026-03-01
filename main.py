import serial
import firebase_admin
from firebase_admin import credentials, db
from datetime import datetime
import time
import sys

# ---- CONFIGURE THESE ----
SERIAL_PORT     = "COM7"          # Change to your port
BAUD_RATE       = 115200
FIREBASE_URL    = "https://smart-bmi-e8d84-default-rtdb.firebaseio.com"
SERVICE_ACCOUNT = "serviceAccountKey.json"
# -------------------------

def init_firebase():
    cred = credentials.Certificate(SERVICE_ACCOUNT)
    firebase_admin.initialize_app(cred, {"databaseURL": FIREBASE_URL})
    print("[Firebase] Connected successfully.")

def init_serial():
    try:
        ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=2)
        time.sleep(2)
        print(f"[Serial] Connected to {SERIAL_PORT}")
        return ser
    except serial.SerialException as e:
        print(f"[Error] Serial port failed: {e}")
        sys.exit(1)

def calculate_bmi(weight_kg, height_cm):
    if height_cm <= 0 or weight_kg <= 0:
        return 0.0
    height_m = height_cm / 100.0
    return round(weight_kg / (height_m ** 2), 2)

def bmi_category(bmi):
    if bmi <= 0:       return "N/A"
    elif bmi < 18.5:   return "Underweight"
    elif bmi < 25.0:   return "Normal"
    elif bmi < 30.0:   return "Overweight"
    else:              return "Obese"

def send_to_firebase(spo2, temp, weight, height):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    bmi       = calculate_bmi(weight, height)
    category  = bmi_category(bmi)

    ref = db.reference("/smartbmi")

    # Mirror the same paths your ESP32 uses
    ref.update({
        "spo2":      spo2,
        "temperature":      temp,
        "weight":    weight,
        "height":    height,
        "bmi":       bmi,
        "category":  category,
        "timestamp": timestamp
    })

    # Also log to history
    log_key = datetime.now().strftime("%Y%m%d_%H%M%S")
    db.reference(f"/smartbmi/history/{log_key}").set({
        "spo2":     spo2,
        "temp":     temp,
        "weight":   weight,
        "height":   height,
        "bmi":      bmi,
        "category": category,
        "timestamp": timestamp
    })

    print(f"\n[{timestamp}]")
    print(f"  SpO2   : {spo2:.1f} %")
    print(f"  Temp   : {temp:.2f} °C")
    print(f"  Weight : {weight:.2f} kg")
    print(f"  Height : {height:.1f} cm")
    print(f"  BMI    : {bmi} ({category})")
    print(f"  Firebase ✓")

def parse_line(line):
    """Expects format: DATA:spo2,temp,weight,height"""
    line = line.strip()
    if not line.startswith("DATA:"):
        return None
    try:
        parts = line.replace("DATA:", "").split(",")
        if len(parts) != 4:
            return None
        return tuple(float(p) for p in parts)
    except ValueError:
        return None

def main():
    init_firebase()
    ser = init_serial()

    print("\n[Listening] Waiting for ESP32 data... (Ctrl+C to stop)\n")

    while True:
        try:
            raw = ser.readline().decode("utf-8", errors="ignore")

            if not raw.strip():
                continue

            # Show all serial output for debugging
            print(f"[Serial] {raw.strip()}")

            result = parse_line(raw)
            if result:
                spo2, temp, weight, height = result
                send_to_firebase(spo2, temp, weight, height)

        except KeyboardInterrupt:
            print("\n[Stopped] Closing.")
            ser.close()
            sys.exit(0)
        except Exception as e:
            print(f"[Error] {e}")
            time.sleep(1)

if __name__ == "__main__":
    main()
