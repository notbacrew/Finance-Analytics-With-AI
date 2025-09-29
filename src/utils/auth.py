from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
import os
import base64

# For password hashing
def hash_password(password: str, salt: bytes = None) -> tuple[bytes, bytes]:
    if salt is None:
        salt = os.urandom(16) # Generate a random salt
    
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32, # 256-bit key
        salt=salt,
        iterations=100000,
        backend=default_backend()
    )
    key = kdf.derive(password.encode('utf-8'))
    return key, salt

def verify_password(stored_key: bytes, stored_salt: bytes, provided_password: str) -> bool:
    key, _ = hash_password(provided_password, stored_salt)
    return stored_key == key

# For data encryption (e.g., database) - Placeholder for future use
def encrypt_data(data: bytes, key: bytes) -> bytes:
    iv = os.urandom(16)
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv), backend=default_backend())
    encryptor = cipher.encryptor()
    
    padder = padding.PKCS7(algorithms.AES.block_size).padder()
    padded_data = padder.update(data) + padder.finalize()
    
    ciphertext = encryptor.update(padded_data) + encryptor.finalize()
    return base64.urlsafe_b64encode(iv + ciphertext)

def decrypt_data(encrypted_data: bytes, key: bytes) -> bytes:
    decoded_data = base64.urlsafe_b64decode(encrypted_data)
    iv = decoded_data[:16]
    ciphertext = decoded_data[16:]
    
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv), backend=default_backend())
    decryptor = cipher.decryptor()
    
    unpadder = padding.PKCS7(algorithms.AES.block_size).unpadder()
    decrypted_padded_data = decryptor.update(ciphertext) + decryptor.finalize()
    return unpadder.update(decrypted_padded_data) + unpadder.finalize()
