# modules/auth/password_handler.py

import bcrypt

def hash_password(plain_password):
    """
    Takes a plain text password like "mypassword123"
    Returns an encrypted version like "$2b$12$abc123..."
    NEVER store the plain password — always store this hash.
    """
    # Convert password string to bytes, then hash it
    password_bytes = plain_password.encode('utf-8')
    salt = bcrypt.gensalt(rounds=12)  # Higher rounds = more secure but slower
    hashed = bcrypt.hashpw(password_bytes, salt)
    return hashed.decode('utf-8')  # Convert back to string for database storage

def verify_password(plain_password, stored_hash):
    """
    Checks if the password entered matches the stored hash.
    Returns True if correct, False if wrong.
    """
    password_bytes = plain_password.encode('utf-8')
    hash_bytes = stored_hash.encode('utf-8')
    return bcrypt.checkpw(password_bytes, hash_bytes)

def hash_answer(plain_answer):
    """
    Same as hash_password but for security question answers.
    Convert to lowercase first for consistent comparison.
    """
    normalized = plain_answer.strip().lower()
    return hash_password(normalized)

def verify_answer(plain_answer, stored_hash):
    """Verify a security question answer."""
    normalized = plain_answer.strip().lower()
    return verify_password(normalized, stored_hash)