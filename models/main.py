from fastapi import FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
import cv2
import numpy as np
from datetime import datetime
import face_recognition
import mediapipe as mp
from deepface import DeepFace
import dlib
from tensorflow.keras.models import load_model
from ultralytics import YOLO
import json
from typing import Dict
import base64

app = FastAPI()

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize all required models and detectors
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "project\\backend\\haarcascade_frontalface_default.xml")
detector = dlib.get_frontal_face_detector()
predictor = dlib.shape_predictor("project\\backend\shape_predictor_68_face_landmarks.dat")
face_rec_model = dlib.face_recognition_model_v1("project\\backend\\dlib_face_recognition_resnet_model_v1.dat")
emotion_model = load_model("project\\backend\\Emotion_Detection.h5")  # Updated line
yolo_model = YOLO('project\\backend\\yolov8n.pt')
mp_face_mesh = mp.solutions.face_mesh.FaceMesh(refine_landmarks=True)

# Emotion labels
emotion_labels = ['Angry', 'Disgust', 'Fear', 'Happy', 'Sad', 'Surprise', 'Neutral']

# Load known faces
known_face_encodings = []
known_face_names = []

def eye_aspect_ratio(eye_landmarks):
    """Calculate the eye aspect ratio for blink detection"""
    vertical_dist1 = np.linalg.norm(np.array(eye_landmarks[1]) - np.array(eye_landmarks[5]))
    vertical_dist2 = np.linalg.norm(np.array(eye_landmarks[2]) - np.array(eye_landmarks[4]))
    horizontal_dist = np.linalg.norm(np.array(eye_landmarks[0]) - np.array(eye_landmarks[3]))
    return (vertical_dist1 + vertical_dist2) / (2.0 * horizontal_dist)

def detect_dark_surroundings(frame, face_box):
    """Detect if surroundings are unusually dark"""
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    brightness = np.mean(gray)
    x, y, w, h = face_box
    face_region = gray[y:y+h, x:x+w]
    face_brightness = np.mean(face_region)
    return face_brightness > brightness + 30

def analyze_texture(face_region):
    """Analyze texture for potential spoofing"""
    gray_face = cv2.cvtColor(face_region, cv2.COLOR_BGR2GRAY)
    laplacian = cv2.Laplacian(gray_face, cv2.CV_64F)
    variance = laplacian.var()
    return variance < 25

def detect_smile(face_region):
    """Detect smile using DeepFace"""
    try:
        analysis = DeepFace.analyze(face_region, actions=['emotion'], enforce_detection=False)
        if isinstance(analysis, list):
            analysis = analysis[0]
        return analysis.get('dominant_emotion') == 'happy'
    except:
        return False

def calculate_eyebrow_movement(landmarks, frame_height):
    """Calculate eyebrow movement"""
    LEFT_EYEBROW = [65, 66, 70, 63, 105]
    LEFT_EYE = [159, 145]
    eyebrow_y = sum([landmarks[i].y for i in LEFT_EYEBROW]) / len(LEFT_EYEBROW)
    eye_y = sum([landmarks[i].y for i in LEFT_EYE]) / len(LEFT_EYE)
    return (eye_y - eyebrow_y) * frame_height

@app.post("/api/process-frame")
async def process_frame(file: UploadFile = File(...)) -> Dict:
    # Read and decode image
    contents = await file.read()
    nparr = np.frombuffer(contents, np.uint8)
    frame = cv2.imdecode(nparr, cv2.COLOR_BGR2RGB)
    
    # Initialize results dictionary
    results = {
        "faces_detected": 0,
        "phone_detected": False,
        "dark_surroundings": False,
        "suspicious_texture": False,
        "smile_detected": False,
        "blink_detected": False,
        "eyebrow_movement": False,
        "emotion": None,
        "identity_verified": False,
        "timestamp": datetime.now().isoformat()
    }

    # YOLO detection for phones
    yolo_results = yolo_model(frame)
    for detection in yolo_results[0].boxes:
        if int(detection.cls) == 67:  # Phone class
            results["phone_detected"] = True
            break

    # Face detection and analysis
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(50, 50))
    results["faces_detected"] = len(faces)

    for (x, y, w, h) in faces:
        face_region = frame[y:y+h, x:x+w]
        
        # Check surroundings and texture
        results["dark_surroundings"] = detect_dark_surroundings(frame, (x, y, w, h))
        results["suspicious_texture"] = analyze_texture(face_region)
        
        # Smile detection
        results["smile_detected"] = detect_smile(face_region)
        
        # Face landmarks and blink detection
        dlib_rect = dlib.rectangle(x, y, x+w, y+h)
        landmarks = predictor(gray, dlib_rect)
        
        # Get eye landmarks
        left_eye = [(landmarks.part(i).x, landmarks.part(i).y) for i in range(36, 42)]
        right_eye = [(landmarks.part(i).x, landmarks.part(i).y) for i in range(42, 48)]
        
        # Blink detection
        left_ear = eye_aspect_ratio(left_eye)
        right_ear = eye_aspect_ratio(right_eye)
        results["blink_detected"] = left_ear < 0.2 or right_ear < 0.2

        # Emotion detection
        face_resized = cv2.resize(gray[y:y+h, x:x+w], (48, 48))
        face_resized = face_resized.reshape(1, 48, 48, 1).astype('float32') / 255.0
        emotion_pred = emotion_model.predict(face_resized)
        results["emotion"] = emotion_labels[np.argmax(emotion_pred)]

        # Face recognition
        face_encoding = face_recognition.face_encodings(frame, [(y, x+w, y+h, x)])[0]
        if len(known_face_encodings) > 0:
            matches = face_recognition.compare_faces(known_face_encodings, face_encoding)
            if True in matches:
                results["identity_verified"] = True

    # Mediapipe face mesh for eyebrow movement
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    mesh_results = mp_face_mesh.process(rgb_frame)
    if mesh_results.multi_face_landmarks:
        for face_landmarks in mesh_results.multi_face_landmarks:
            eyebrow_movement = calculate_eyebrow_movement(face_landmarks.landmark, frame.shape[0])
            results["eyebrow_movement"] = eyebrow_movement > 5.0

    # Convert processed frame to base64
    _, buffer = cv2.imencode('.jpg', frame)
    frame_base64 = base64.b64encode(buffer).decode('utf-8')
    results["processed_frame"] = frame_base64

    return results

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
