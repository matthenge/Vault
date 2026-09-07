from django.db import models
from django.contrib.auth.models import AbstractUser
from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
import base64
import binascii


class User(AbstractUser):
    USER_TYPES = [
        ('doctor', 'Doctor'),
        ('nurse', 'Nurse'),
        ('pharmacist', 'Pharmacist'),
        ('patient', 'Patient'),
        ('admin', 'Admin'),
    ]
    user_type = models.CharField(max_length=20, choices=USER_TYPES)
    phone = models.CharField(max_length=15, blank=True)


class Patient(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True)
    patient_id = models.CharField(max_length=20, unique=True)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    date_of_birth = models.DateField()
    phone = models.CharField(max_length=15)
    address = models.TextField()
    emergency_contact = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.patient_id})"


class Doctor(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    license_number = models.CharField(max_length=50, unique=True)
    specialization = models.CharField(max_length=100)
    department = models.CharField(max_length=100)

    def __str__(self):
        return f"Dr. {self.user.first_name} {self.user.last_name}"


class Nurse(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    license_number = models.CharField(max_length=50, unique=True)
    department = models.CharField(max_length=100)

    def __str__(self):
        return f"Nurse {self.user.first_name} {self.user.last_name}"


class Pharmacist(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    license_number = models.CharField(max_length=50, unique=True)
    pharmacy_name = models.CharField(max_length=100)

    def __str__(self):
        return f"Pharm. {self.user.first_name} {self.user.last_name}"


# Sensitive Information (Encrypted)
class MedicalRecord(models.Model):
    record_id = models.CharField(max_length=20, unique=True)
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE)
    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE)
    diagnosis = models.TextField()  # Will be encrypted
    treatment = models.TextField()  # Will be encrypted
    notes = models.TextField(blank=True)  # Will be encrypted
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        permissions = [
            ("view_sensitive_data", "Can view sensitive medical data"),
            ("edit_medical_records", "Can edit medical records"),
        ]

    def encrypt_field(self, data):
        if not data:
            return data
        key = settings.ENCRYPTION_KEY.encode()
        f = Fernet(key)
        encrypted_data = f.encrypt(data.encode())
        return base64.urlsafe_b64encode(encrypted_data).decode()

    def decrypt_field(self, encrypted_data):
        if not encrypted_data:
            return encrypted_data
        try:
            key = settings.ENCRYPTION_KEY.encode()
            f = Fernet(key)
            decoded_data = base64.urlsafe_b64decode(encrypted_data.encode())
            decrypted_data = f.decrypt(decoded_data)
            return decrypted_data.decode()
        except (InvalidToken, binascii.Error, ValueError):
            return "Unable to decrypt"


class Prescription(models.Model):
    prescription_id = models.CharField(max_length=20, unique=True)
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE)
    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE)
    medication_name = models.CharField(max_length=200)  # Will be encrypted
    dosage = models.CharField(max_length=200)  # Will be encrypted
    frequency = models.CharField(max_length=200)
    duration = models.CharField(max_length=200)
    prescribed_date = models.DateTimeField(auto_now_add=True)
    is_filled = models.BooleanField(default=False)
    filled_by = models.ForeignKey(Pharmacist, null=True, blank=True, on_delete=models.SET_NULL)

    def encrypt_field(self, data):
        if not data:
            return data
        key = settings.ENCRYPTION_KEY.encode()
        f = Fernet(key)
        encrypted_data = f.encrypt(data.encode())
        return base64.urlsafe_b64encode(encrypted_data).decode()

    def decrypt_field(self, encrypted_data):
        if not encrypted_data:
            return encrypted_data
        try:
            key = settings.ENCRYPTION_KEY.encode()
            f = Fernet(key)
            decoded_data = base64.urlsafe_b64decode(encrypted_data.encode())
            decrypted_data = f.decrypt(decoded_data)
            return decrypted_data.decode()
        except (InvalidToken, binascii.Error, ValueError):
            return "Unable to decrypt"


class AccessLog(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)  # Allow null for failed logins
    action = models.CharField(max_length=50)
    resource = models.CharField(max_length=100)
    timestamp = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField()
    success = models.BooleanField(default=True)
    username_attempted = models.CharField(max_length=150, blank=True)  # Store username for failed attempts

    def __str__(self):
        user_info = self.user.username if self.user else self.username_attempted
        return f"{self.action} by {user_info} at {self.timestamp}"
