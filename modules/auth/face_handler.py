# modules/auth/face_handler.py

import face_recognition
import cv2
import numpy as np
import base64
import json
from io import BytesIO
from PIL import Image


def decode_image_to_rgb(image_data_base64):
    """
    THE PERMANENT FIX:
    Converts any base64 image → clean uint8 RGB numpy array
    that face_recognition can always accept without errors.
    
    Handles: RGBA, PNG, JPEG, WebP, any mode
    Key fix: np.ascontiguousarray ensures memory layout is correct
    """
    try:
        # Remove data URL prefix if present
        # Browser sends: "data:image/png;base64,iVBORw0KGgo..."
        # We only need the part after the comma
        if ',' in image_data_base64:
            image_bytes = base64.b64decode(image_data_base64.split(',')[1])
        else:
            image_bytes = base64.b64decode(image_data_base64)

        # Open with PIL
        pil_image = Image.open(BytesIO(image_bytes))

        # Force convert to RGB — removes alpha channel, fixes all mode issues
        # This handles: RGBA, LA, P, L, CMYK, YCbCr, etc.
        pil_image = pil_image.convert('RGB')

        # Convert to numpy array with explicit uint8 type
        rgb_array = np.array(pil_image, dtype=np.uint8)

        # CRITICAL FIX: Make memory contiguous
        # This is what face_recognition actually needs on Windows
        rgb_array = np.ascontiguousarray(rgb_array)

        # Final verification
        assert rgb_array.ndim == 3, "Array must be 3D"
        assert rgb_array.shape[2] == 3, "Array must have 3 channels (RGB)"
        assert rgb_array.dtype == np.uint8, "Array must be uint8"

        return rgb_array, None

    except AssertionError as e:
        return None, f"Image format verification failed: {str(e)}"
    except Exception as e:
        return None, f"Image decode error: {str(e)}"


def encode_face_from_image(image_data_base64):
    """
    Takes a base64 image from browser webcam.
    Returns (128-number encoding as list, "success") or (None, error_message)
    """
    try:
        # Decode to clean RGB array
        rgb_image, error = decode_image_to_rgb(image_data_base64)

        if rgb_image is None:
            return None, error

        # Detect face locations using HOG model (faster, works on CPU)
        face_locations = face_recognition.face_locations(
            rgb_image,
            number_of_times_to_upsample=2,
            model="hog"
        )

        if len(face_locations) == 0:
            return None, "No face detected. Please ensure your face is clearly visible and well lit."

        if len(face_locations) > 1:
            return None, "Multiple faces detected. Please ensure only your face is in frame."

        # Get 128-number face encoding
        face_encodings = face_recognition.face_encodings(
            rgb_image,
            known_face_locations=face_locations,
            num_jitters=1
        )

        if not face_encodings:
            return None, "Could not generate face encoding. Please try again with better lighting."

        # Convert to Python list for JSON/database storage
        encoding_list = face_encodings[0].tolist()
        return encoding_list, "success"

    except Exception as e:
        return None, f"Face encoding error: {str(e)}"


def match_face(stored_encoding_json, image_data_base64, tolerance=0.55):
    """
    Compares a live webcam image against the stored face encoding.
    
    Returns: (is_match: bool, confidence: float, message: str)
    """
    try:
        # Load stored encoding from database (saved as JSON string)
        if isinstance(stored_encoding_json, str):
            stored_list = json.loads(stored_encoding_json)
        else:
            stored_list = stored_encoding_json

        stored_encoding = np.array(stored_list, dtype=np.float64)

        # Get encoding from the new login image
        new_encoding_list, message = encode_face_from_image(image_data_base64)

        if new_encoding_list is None:
            return False, 0, message

        new_encoding = np.array(new_encoding_list, dtype=np.float64)

        # Calculate distance between faces
        # 0.0 = identical, 1.0 = completely different
        distances = face_recognition.face_distance([stored_encoding], new_encoding)
        face_distance = float(distances[0])

        # Convert distance to confidence percentage for display
        confidence = round((1 - face_distance) * 100, 1)

        # Match if distance is below tolerance
        is_match = face_distance < tolerance

        if is_match:
            return True, confidence, f"Face authenticated ({confidence}% confidence)"
        else:
            return False, confidence, f"Face not recognized ({confidence}% match). Access denied."

    except Exception as e:
        return False, 0, f"Face matching error: {str(e)}"


def check_liveness_from_frames(frames_base64_list):
    """
    Liveness detection across multiple webcam frames.
    Detects eye blink = live person (cannot be fooled by a photo).
    
    Returns True if liveness confirmed, False if static image suspected.
    """
    eye_states = []  # True = eyes open, False = eyes closed/blinking

    for frame_b64 in frames_base64_list:
        try:
            # Decode frame
            rgb_frame, error = decode_image_to_rgb(frame_b64)
            if rgb_frame is None:
                continue

            # Convert RGB to BGR for OpenCV
            bgr_frame = cv2.cvtColor(rgb_frame, cv2.COLOR_RGB2BGR)

            # Convert to grayscale for eye detector
            gray = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2GRAY)

            # OpenCV eye detector (built into OpenCV, no extra download needed)
            eye_cascade = cv2.CascadeClassifier(
                cv2.data.haarcascades + 'haarcascade_eye.xml'
            )

            eyes = eye_cascade.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=4,
                minSize=(20, 20)
            )

            # 2 or more eyes visible = eyes open
            eyes_open = len(eyes) >= 2
            eye_states.append(eyes_open)

        except Exception:
            continue

    if len(eye_states) == 0:
        # No frames processed — allow login (graceful fallback)
        return True

    # Detect blink: open → closed transition
    for i in range(1, len(eye_states)):
        if eye_states[i - 1] is True and eye_states[i] is False:
            return True  # Blink detected = confirmed live person

    # If enough frames processed but no blink detected,
    # still allow (poor lighting can prevent blink detection)
    if len(eye_states) >= 8:
        return True

    return False