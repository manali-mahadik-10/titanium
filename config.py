# config.py

import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Flask settings
    SECRET_KEY = os.getenv('FLASK_SECRET_KEY', 'fallback-secret-key')
    DEBUG = os.getenv('FLASK_DEBUG', 'True') == 'True'
    
    # Email settings
    MAIL_SERVER = 'smtp.gmail.com'
    MAIL_PORT = 587
    MAIL_USE_TLS = True
    MAIL_USERNAME = os.getenv('MAIL_USERNAME')
    MAIL_PASSWORD = os.getenv('MAIL_PASSWORD')
    MAIL_DEFAULT_SENDER = os.getenv('MAIL_DEFAULT_SENDER')
    
    # OTP settings
    OTP_EXPIRY_MINUTES = 5
    
    # Session settings
    SESSION_TIMEOUT_MINUTES = 15
    
    # Face recognition settings
    FACE_MATCH_TOLERANCE = 0.55  # Lower = stricter matching
    
    # Security question IDs and texts
    SECURITY_QUESTIONS = {
        1: "Before confirming a transaction, what do you usually check first?",
        2: "Which is your preferred high-value transaction authorization technique?",
        3: "Which device do you usually use for financial transactions?",
        4: "What is your preferred time for performing transactions?",
        5: "If something looks unfamiliar during a transaction, what do you usually do?",
        6: "While performing transactions, what kind of network do you usually use?"
    }
    
    # Security question answer options
    SECURITY_QUESTION_OPTIONS = {
        1: ["Available balance", "Recipient details", "Transaction charges", "Transaction reference"],
        2: ["Face authentication", "OTP verification", "Application PIN", "Multi-factor"],
        3: ["Personal mobile phone", "Laptop", "Tablet", "Secondary/shared device"],
        4: ["Morning", "Afternoon", "Evening", "Late night"],
        5: ["Cancel immediately", "Recheck details", "Contact support", "Try again"],
        6: ["Private network", "Public network", "Home-based network", "Cellular network"]
    }