target = r'C:\Users\manal\titanium\venv\Lib\site-packages\face_recognition_models\__init__.py'

content = """import os

_ROOT = os.path.dirname(os.path.abspath(__file__))

def pose_predictor_model_location():
    return os.path.join(_ROOT, 'models', 'shape_predictor_68_face_landmarks.dat')

def pose_predictor_five_point_model_location():
    return os.path.join(_ROOT, 'models', 'shape_predictor_5_face_landmarks.dat')

def face_recognition_model_location():
    return os.path.join(_ROOT, 'models', 'dlib_face_recognition_resnet_model_v1.dat')

def cnn_face_detector_model_location():
    return os.path.join(_ROOT, 'models', 'mmod_human_face_detector.dat')
"""

with open(target, 'w') as f:
    f.write(content)

print('Patched correctly!')