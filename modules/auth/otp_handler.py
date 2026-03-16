# modules/auth/otp_handler.py

import random
import string
from datetime import datetime, timedelta
from database.connection import get_db_connection
from flask_mail import Message

def generate_otp(length=6):
    """
    Generates a random 6-digit OTP number.
    Example output: "483921"
    """
    return ''.join(random.choices(string.digits, k=length))

def store_otp(contact, otp_code, otp_type):
    """
    Saves the OTP to the database with an expiry time.
    contact = email address or phone number
    otp_type = 'email' or 'phone'
    """
    conn = get_db_connection()
    if not conn:
        return False
    
    try:
        cursor = conn.cursor()
        
        # First, delete any old unused OTPs for this contact
        cursor.execute("""
            DELETE FROM otp_store 
            WHERE contact = %s AND otp_type = %s AND is_used = FALSE
        """, (contact, otp_type))
        
        # Calculate expiry time (5 minutes from now)
        expires_at = datetime.now() + timedelta(minutes=5)
        
        # Insert new OTP
        cursor.execute("""
            INSERT INTO otp_store (contact, otp_code, otp_type, expires_at)
            VALUES (%s, %s, %s, %s)
        """, (contact, otp_code, otp_type, expires_at))
        
        conn.commit()
        return True
    except Exception as e:
        print(f"Error storing OTP: {e}")
        return False
    finally:
        cursor.close()
        conn.close()

def verify_otp(contact, entered_otp, otp_type):
    """
    Checks if the OTP entered by user is correct and not expired.
    Returns True if valid, False if wrong or expired.
    """
    conn = get_db_connection()
    if not conn:
        return False
    
    try:
        cursor = conn.cursor()
        
        # Find the latest unused OTP for this contact
        cursor.execute("""
            SELECT otp_code, expires_at FROM otp_store
            WHERE contact = %s AND otp_type = %s AND is_used = FALSE
            ORDER BY created_at DESC
            LIMIT 1
        """, (contact, otp_type))
        
        result = cursor.fetchone()
        
        if not result:
            return False  # No OTP found
        
        stored_otp, expires_at = result
        
        # Check if expired
        if datetime.now() > expires_at:
            return False  # OTP expired
        
        # Check if OTP matches
        if stored_otp == entered_otp:
            # Mark OTP as used so it can't be reused
            cursor.execute("""
                UPDATE otp_store SET is_used = TRUE
                WHERE contact = %s AND otp_type = %s AND otp_code = %s
            """, (contact, otp_type, stored_otp))
            conn.commit()
            return True
        
        return False
        
    except Exception as e:
        print(f"Error verifying OTP: {e}")
        return False
    finally:
        cursor.close()
        conn.close()

def send_email_otp(mail, recipient_email, otp_code):
    """
    Sends OTP to user's email using Flask-Mail.
    """
    try:
        msg = Message(
            subject="🛡️ Titanium - Your Verification Code",
            recipients=[recipient_email],
            html=f"""
            <div style="font-family: Arial; max-width: 500px; margin: auto; 
                        background: #0a0f1e; color: white; padding: 30px; 
                        border-radius: 10px;">
                <h2 style="color: #00d4ff;">🛡️ TITANIUM</h2>
                <h3>Secure Transaction System</h3>
                <p>Your email verification code is:</p>
                <div style="font-size: 36px; font-weight: bold; 
                            color: #00d4ff; letter-spacing: 8px; 
                            padding: 20px; background: #1a2035; 
                            border-radius: 8px; text-align: center;">
                    {otp_code}
                </div>
                <p style="color: #aaa; margin-top: 20px;">
                    This code expires in <strong>5 minutes</strong>.<br>
                    Never share this code with anyone.
                </p>
            </div>
            """
        )
        mail.send(msg)
        return True
    except Exception as e:
        print(f"Email sending failed: {e}")
        return False