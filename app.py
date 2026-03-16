# app.py

from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from flask_mail import Mail
from flask_cors import CORS
from config import Config
from database.connection import get_db_connection
from modules.auth.password_handler import hash_password, verify_password, hash_answer, verify_answer
from modules.auth.otp_handler import generate_otp, store_otp, verify_otp, send_email_otp
from modules.auth.face_handler import encode_face_from_image, match_face, check_liveness_from_frames
import json
import secrets
import os
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()

# ============================================
# INITIALIZE FLASK APP
# ============================================
app = Flask(__name__, static_folder='static')
app.config.from_object(Config)
CORS(app)
mail = Mail(app)

# ============================================
# ROUTE 1: HOME → Redirect to Login
# ============================================
@app.route('/')
def home():
    return redirect(url_for('login'))


@app.route('/test-image')
def test_image():
    return '<img src="/static/images/login-background.png" style="width:100%">'

# ============================================
# ROUTE 2: REGISTRATION - STEP 1
# Bank Account + User ID + Password + Email OTP + Phone OTP
# ============================================
@app.route('/register/step1', methods=['GET', 'POST'])
def register_step1():
    if request.method == 'GET':
        return render_template('register_step1.html')
    
    # POST: Process the registration form
    data = request.get_json()
    action = data.get('action')
    
    # --- Action: Send Email OTP ---
    if action == 'send_email_otp':
        email = data.get('email')
        if not email:
            return jsonify({'success': False, 'message': 'Email required'})
        
        # Check if email already registered
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT user_id FROM users WHERE email = %s", (email,))
        if cursor.fetchone():
            cursor.close()
            conn.close()
            return jsonify({'success': False, 'message': 'Email already registered'})
        cursor.close()
        conn.close()
        
        otp = generate_otp()
        store_otp(email, otp, 'email')
        sent = send_email_otp(mail, email, otp)
        
        if sent:
            return jsonify({'success': True, 'message': f'OTP sent to {email}'})
        else:
            return jsonify({'success': False, 'message': 'Failed to send OTP. Check email config.'})
    
    # --- Action: Verify Email OTP ---
    elif action == 'verify_email_otp':
        email = data.get('email')
        otp = data.get('otp')
        
        if verify_otp(email, otp, 'email'):
            session['email_verified'] = email
            return jsonify({'success': True, 'message': 'Email verified ✓'})
        else:
            return jsonify({'success': False, 'message': 'Invalid or expired OTP'})
    
    # --- Action: Send Phone OTP (simulated — print to console) ---
    elif action == 'send_phone_otp':
        phone = data.get('phone')
        if not phone:
            return jsonify({'success': False, 'message': 'Phone number required'})
        
        otp = generate_otp()
        store_otp(phone, otp, 'phone')
        
        # For demo: print OTP to console (replace with SMS API in production)
        print(f"📱 PHONE OTP for {phone}: {otp}")
        
        return jsonify({'success': True, 'message': f'OTP sent to {phone}', 
                       'demo_otp': otp})  # Remove demo_otp in production
    
    # --- Action: Verify Phone OTP ---
    elif action == 'verify_phone_otp':
        phone = data.get('phone')
        otp = data.get('otp')
        
        if verify_otp(phone, otp, 'phone'):
            session['phone_verified'] = phone
            return jsonify({'success': True, 'message': 'Phone verified ✓'})
        else:
            return jsonify({'success': False, 'message': 'Invalid or expired OTP'})
    
    # --- Action: Submit Full Step 1 Form ---
    elif action == 'submit_step1':
        bank_account = data.get('bank_account')
        username = data.get('username')
        password = data.get('password')
        email = data.get('email')
        phone = data.get('phone')
        
        # Validation
        if not all([bank_account, username, password, email, phone]):
            return jsonify({'success': False, 'message': 'All fields are required'})
        
        if session.get('email_verified') != email:
            return jsonify({'success': False, 'message': 'Email not verified'})
        
        if session.get('phone_verified') != phone:
            return jsonify({'success': False, 'message': 'Phone not verified'})
        
        # Store step1 data in session temporarily
        session['reg_step1'] = {
            'bank_account': bank_account,
            'username': username,
            'password_hash': hash_password(password),
            'email': email,
            'phone': phone
        }
        
        return jsonify({'success': True, 'message': 'Step 1 complete', 
                       'redirect': '/register/step2'})

# ============================================
# ROUTE 3: REGISTRATION - STEP 2
# Face Registration
# ============================================
@app.route('/register/step2', methods=['GET', 'POST'])
def register_step2():
    if request.method == 'GET':
        if 'reg_step1' not in session:
            return redirect(url_for('register_step1'))
        return render_template('register_step2.html')
    
    data = request.get_json()
    action = data.get('action')
    
    if action == 'register_face':
        image_data = data.get('image')
        
        if not image_data:
            return jsonify({'success': False, 'message': 'No image received'})
        
        encoding, message = encode_face_from_image(image_data)
        
        if encoding is None:
            return jsonify({'success': False, 'message': message})
        
        # Store face encoding in session
        session['reg_face_encoding'] = json.dumps(encoding)
        
        return jsonify({'success': True, 'message': 'Face registered successfully ✓'})

# ============================================
# ROUTE 4: REGISTRATION - STEP 3
# Behavioral Security Questions with Answer Locking
# ============================================
@app.route('/register/step3', methods=['GET', 'POST'])
def register_step3():
    if request.method == 'GET':
        if 'reg_step1' not in session or 'reg_face_encoding' not in session:
            return redirect(url_for('register_step1'))
        
        return render_template('register_step3.html', 
                             questions=Config.SECURITY_QUESTIONS,
                             options=Config.SECURITY_QUESTION_OPTIONS)
    
    data = request.get_json()
    action = data.get('action')
    
    if action == 'submit_security_questions':
        answers = data.get('answers')  # [{question_id: 1, answer: "Recipient details"}, ...]
        
        if not answers or len(answers) < 6:
            return jsonify({'success': False, 'message': 'All 6 questions must be answered'})
        
        # Now create the user in database with everything collected
        step1_data = session.get('reg_step1')
        face_encoding = session.get('reg_face_encoding')
        
        conn = get_db_connection()
        if not conn:
            return jsonify({'success': False, 'message': 'Database connection failed'})
        
        try:
            cursor = conn.cursor()
            
            # Insert user into users table
            cursor.execute("""
                INSERT INTO users 
                (bank_account_number, username, password_hash, email, phone_number, face_encoding)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING user_id
            """, (
                step1_data['bank_account'],
                step1_data['username'],
                step1_data['password_hash'],
                step1_data['email'],
                step1_data['phone'],
                face_encoding
            ))
            
            user_id = cursor.fetchone()[0]
            
            # Insert security questions with LOCKED ANSWERS (with timestamps)
            for ans in answers:
                question_text = Config.SECURITY_QUESTIONS.get(ans['question_id'])
                answer_hash = hash_answer(ans['answer'])
                
                cursor.execute("""
                    INSERT INTO security_questions_answers 
                    (user_id, question_id, question_text, answer_hash, locked_at)
                    VALUES (%s, %s, %s, %s, %s)
                """, (
                    user_id,
                    ans['question_id'],
                    question_text,
                    answer_hash,
                    datetime.now()  # UNIQUE: Timestamp when answer was locked
                ))
            
            # Create initial behavioral baseline (empty — will fill as user transacts)
            cursor.execute("""
                INSERT INTO behavioral_baseline (user_id, known_recipients)
                VALUES (%s, %s)
            """, (user_id, '[]'))
            
            conn.commit()
            
            # Clear registration session data
            session.pop('reg_step1', None)
            session.pop('reg_face_encoding', None)
            session.pop('email_verified', None)
            session.pop('phone_verified', None)
            
            return jsonify({
                'success': True, 
                'message': 'Registration complete! Please login.',
                'redirect': '/login'
            })
            
        except Exception as e:
            conn.rollback()
            error_msg = str(e)
            if 'unique' in error_msg.lower():
                return jsonify({'success': False, 'message': 'Username or email already exists'})
            return jsonify({'success': False, 'message': f'Registration failed: {error_msg}'})
        finally:
            cursor.close()
            conn.close()

# ============================================
# ROUTE 5: LOGIN
# Password + Email OTP + Phone OTP
# ============================================
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        return render_template('login.html')
    
    data = request.get_json()
    action = data.get('action')
    
    # --- Send OTP during login ---
    if action == 'send_login_otps':
        username = data.get('username')
        password = data.get('password')
        
        # Find user
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT user_id, password_hash, email, phone_number, is_active, failed_login_attempts
            FROM users WHERE username = %s
        """, (username,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if not user:
            return jsonify({'success': False, 'message': 'Invalid username or password'})
        
        user_id, password_hash, email, phone, is_active, failed_attempts = user
        
        # Check if account is locked (5+ failed attempts)
        if failed_attempts >= 5:
            return jsonify({'success': False, 
                          'message': 'Account locked due to multiple failed attempts. Contact support.'})
        
        if not is_active:
            return jsonify({'success': False, 'message': 'Account is deactivated'})
        
        # Verify password
        if not verify_password(password, password_hash):
            # Increment failed attempts
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE users SET failed_login_attempts = failed_login_attempts + 1,
                last_failed_login = %s WHERE user_id = %s
            """, (datetime.now(), user_id))
            conn.commit()
            cursor.close()
            conn.close()
            return jsonify({'success': False, 'message': 'Invalid username or password'})
        
        # Password correct — send OTPs
        email_otp = generate_otp()
        phone_otp = generate_otp()
        
        store_otp(email, email_otp, 'email')
        store_otp(phone, phone_otp, 'phone')
        
        send_email_otp(mail, email, email_otp)
        print(f"📱 PHONE OTP for {phone}: {phone_otp}")  # Demo only
        
        # Store user_id in session temporarily
        session['login_user_id'] = user_id
        session['login_email'] = email
        session['login_phone'] = phone
        
        return jsonify({
            'success': True, 
            'message': 'OTPs sent. Check your email and phone.',
            'demo_phone_otp': phone_otp,
            'masked_email': email[:3] + '***' + email[email.index('@'):]
        })
    
    # --- Verify both OTPs and proceed to face auth ---
    elif action == 'verify_login_otps':
        email_otp = data.get('email_otp')
        phone_otp = data.get('phone_otp')
        
        login_email = session.get('login_email')
        login_phone = session.get('login_phone')
        
        if not login_email or not login_phone:
            return jsonify({'success': False, 'message': 'Session expired. Start login again.'})
        
        email_valid = verify_otp(login_email, email_otp, 'email')
        phone_valid = verify_otp(login_phone, phone_otp, 'phone')
        
        if email_valid and phone_valid:
            session['otps_verified'] = True
            return jsonify({'success': True, 'message': 'OTPs verified ✓', 
                          'redirect': '/face-auth'})
        elif not email_valid:
            return jsonify({'success': False, 'message': 'Email OTP is incorrect or expired'})
        else:
            return jsonify({'success': False, 'message': 'Phone OTP is incorrect or expired'})

# ============================================
# ROUTE 6: FACE AUTHENTICATION
# ============================================
@app.route('/face-auth', methods=['GET', 'POST'])
def face_auth():
    if request.method == 'GET':
        if not session.get('otps_verified'):
            return redirect(url_for('login'))
        return render_template('face_auth.html')
    
    data = request.get_json()
    action = data.get('action')
    
    if action == 'verify_face':
        image_data = data.get('image')
        frames = data.get('frames', [])  # Multiple frames for liveness
        
        user_id = session.get('login_user_id')
        
        if not user_id:
            return jsonify({'success': False, 'message': 'Session expired'})
        
        # Step 1: Liveness check (blink detection)
        if frames:
            is_live = check_liveness_from_frames(frames)
            if not is_live:
                return jsonify({
                    'success': False, 
                    'message': 'Liveness check failed. Please blink naturally during capture.',
                    'liveness_failed': True
                })
        
        # Step 2: Get stored face encoding from database
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT face_encoding FROM users WHERE user_id = %s", (user_id,))
        result = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if not result or not result[0]:
            return jsonify({'success': False, 'message': 'No face registered for this account'})
        
        stored_encoding = result[0]
        
        # Step 3: Match face
        is_match, confidence, message = match_face(stored_encoding, image_data)
        
        if is_match:
            # Reset failed login attempts
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE users SET failed_login_attempts = 0 WHERE user_id = %s
            """, (user_id,))
            
            # Create session token
            session_token = secrets.token_hex(32)
            ip_address = request.remote_addr
            device_info = request.headers.get('User-Agent', 'Unknown')
            
            cursor.execute("""
                INSERT INTO sessions (session_id, user_id, ip_address, device_info)
                VALUES (%s, %s, %s, %s)
            """, (session_token, user_id, ip_address, device_info))
            
            conn.commit()
            cursor.close()
            conn.close()
            
            # Store in Flask session
            session['user_id'] = user_id
            session['session_token'] = session_token
            session['login_time'] = datetime.now().isoformat()
            
            # Clean up login temp data
            session.pop('login_user_id', None)
            session.pop('login_email', None)
            session.pop('login_phone', None)
            session.pop('otps_verified', None)
            
            return jsonify({
                'success': True,
                'confidence': confidence,
                'message': message,
                'redirect': '/dashboard'
            })
        else:
            return jsonify({
                'success': False,
                'confidence': confidence,
                'message': message
            })

# ============================================
# ROUTE 7: DASHBOARD (Protected)
# ============================================
@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT username, email FROM users WHERE user_id = %s", 
                  (session['user_id'],))
    user = cursor.fetchone()
    cursor.close()
    conn.close()
    
    return render_template('dashboard.html', 
                         username=user[0],
                         login_time=session.get('login_time'))

# ============================================
# ROUTE 8: SESSION STATUS (for countdown timer)
# ============================================
@app.route('/api/session-status')
def session_status():
    if 'session_token' not in session:
        return jsonify({'active': False})
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT last_activity, session_status FROM sessions 
        WHERE session_id = %s
    """, (session['session_token'],))
    result = cursor.fetchone()
    cursor.close()
    conn.close()
    
    if not result:
        return jsonify({'active': False})
    
    last_activity, status = result
    time_elapsed = (datetime.now() - last_activity).total_seconds()
    time_remaining = max(0, (15 * 60) - time_elapsed)  # 15 minutes
    
    return jsonify({
        'active': status == 'active' and time_remaining > 0,
        'time_remaining_seconds': int(time_remaining),
        'status': status
    })

# ============================================
# ROUTE 9: LOGOUT
# ============================================
@app.route('/logout')
def logout():
    if 'session_token' in session:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE sessions SET session_status = 'expired' 
            WHERE session_id = %s
        """, (session['session_token'],))
        conn.commit()
        cursor.close()
        conn.close()
    
    session.clear()
    return redirect(url_for('login'))

# ============================================
# RUN THE APP
# ============================================
if __name__ == '__main__':
    app.run(debug=True, port=5000)