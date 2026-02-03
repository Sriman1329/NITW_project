import serial
import time
import io
from PIL import Image
import numpy as np
import tensorflow as tf

# ---- SETTINGS ----
MODEL_PATH = r"C:\Users\Srimannarayana\Desktop\project\model_quant.tflite"
SERIAL_PORT = 'COM10'  # Change to your COM port (e.g., COM3, COM4, etc.)
BAUD_RATE = 115200
IMG_WIDTH, IMG_HEIGHT = 96, 96  # As per model input size
THRESHOLD = 0.5

# ---- CLASS LABELS ----
LABELS = {
    0: "Start",
    1: "Stop"
}

# ---- LOAD TFLITE MODEL ----
interpreter = tf.lite.Interpreter(model_path=MODEL_PATH)
interpreter.allocate_tensors()
input_details = interpreter.get_input_details()
output_details = interpreter.get_output_details()
print("[INFO] Model loaded.")

# ---- SERIAL CONNECTION ----
ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=5)
print("[INFO] Serial connected.")

# ---- IMAGE PREPROCESSING ----
def preprocess_image(image_bytes):
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    image = image.resize((IMG_WIDTH, IMG_HEIGHT))
    image_np = np.array(image, dtype=np.float32) / 255.0
    image_np = np.expand_dims(image_np, axis=0)
    return image_np

# ---- CLASSIFICATION ----
def classify(image_bytes):
    input_data = preprocess_image(image_bytes)
    interpreter.set_tensor(input_details[0]['index'], input_data)
    interpreter.invoke()
    output_data = interpreter.get_tensor(output_details[0]['index'])
    predicted_class = int(np.argmax(output_data))
    confidence = float(np.max(output_data))
    return predicted_class, confidence

# ---- MAIN LOOP ----
buffer = b""
image_start = b"<IMG>"
image_end = b"</IMG>"

print("[INFO] Waiting for ESP32 image data...")

while True:
    try:
        byte = ser.read()
        if not byte:
            continue
        buffer += byte

        if image_start in buffer and image_end in buffer:
            start_index = buffer.index(image_start) + len(image_start)
            end_index = buffer.index(image_end)
            image_bytes = buffer[start_index:end_index]
            buffer = buffer[end_index + len(image_end):]

            try:
                cls, conf = classify(image_bytes)
                label = LABELS.get(cls, "Unknown")
                print(f"[INFO] Prediction: {label.upper()} ({conf:.2f})")

                # Send command to ESP32
                if label == "Start":
                    ser.write(b'START\n')
                elif label == "Stop":
                    ser.write(b'STOP\n')
                else:
                    print("[WARN] Unknown label predicted.")

            except Exception as e:
                print("[ERROR] Classification failed:", e)

    except serial.SerialException as e:
        print("[ERROR] Serial connection error:", e)
        break
    except KeyboardInterrupt:
        print("[INFO] Exiting...")
        ser.close()
        break
