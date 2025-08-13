from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import ValidationError
from .models import User, Patient, Doctor, Nurse, Pharmacist, MedicalRecord, Prescription
import re


class CustomUserCreationForm(UserCreationForm):
    """Custom user creation form with additional fields"""
    email = forms.EmailField(required=True)
    first_name = forms.CharField(max_length=30, required=True)
    last_name = forms.CharField(max_length=30, required=True)
    user_type = forms.ChoiceField(
        choices=User.USER_TYPES,
        required=True,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    phone = forms.CharField(
        max_length=15,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter phone number'
        })
    )

    class Meta:
        model = User
        fields = ("username", "email", "first_name", "last_name", "user_type", "phone", "password1", "password2")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Add Bootstrap classes to all fields
        for field_name, field in self.fields.items():
            if field_name not in ['user_type']:  # Skip fields that already have classes
                field.widget.attrs.update({'class': 'form-control'})


class PatientForm(forms.ModelForm):
    """Form for creating and editing patient information"""
    date_of_birth = forms.DateField(
        widget=forms.DateInput(attrs={
            'type': 'date',
            'class': 'form-control'
        }),
        help_text="Patient's date of birth"
    )

    class Meta:
        model = Patient
        fields = ['patient_id', 'first_name', 'last_name', 'date_of_birth',
                  'phone', 'address', 'emergency_contact']
        widgets = {
            'patient_id': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Auto-generated if left blank'
            }),
            'first_name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter first name'
            }),
            'last_name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter last name'
            }),
            'phone': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter phone number'
            }),
            'address': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Enter full address'
            }),
            'emergency_contact': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Emergency contact name and phone'
            }),
        }

    def clean_phone(self):
        phone = self.cleaned_data.get('phone')
        if phone:
            # Simple phone validation
            phone_pattern = re.compile(r'^\+?1?\d{9,15}$')
            if not phone_pattern.match(phone.replace('-', '').replace(' ', '').replace('(', '').replace(')', '')):
                raise ValidationError("Enter a valid phone number.")
        return phone


class MedicalRecordForm(forms.ModelForm):
    """Form for creating medical records with encrypted fields"""

    # Override fields to add help text and styling
    patient = forms.ModelChoiceField(
        queryset=Patient.objects.all(),
        widget=forms.Select(attrs={
            'class': 'form-select',
            'required': True
        }),
        help_text="Select the patient for this medical record"
    )

    diagnosis = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 4,
            'placeholder': 'Enter detailed diagnosis...'
        }),
        help_text="This field will be encrypted for security"
    )

    treatment = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 4,
            'placeholder': 'Enter treatment plan and procedures...'
        }),
        help_text="This field will be encrypted for security"
    )

    notes = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'Additional clinical notes (optional)...'
        }),
        help_text="This field will be encrypted for security"
    )

    class Meta:
        model = MedicalRecord
        fields = ['patient', 'diagnosis', 'treatment', 'notes']

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)

        # Filter patients based on user permissions
        if user and hasattr(user, 'user_type'):
            if user.user_type == 'patient':
                # Patients can only create records for themselves
                try:
                    patient = Patient.objects.get(user=user)
                    self.fields['patient'].queryset = Patient.objects.filter(id=patient.id)
                    self.fields['patient'].initial = patient
                    self.fields['patient'].widget.attrs['readonly'] = True
                except Patient.DoesNotExist:
                    self.fields['patient'].queryset = Patient.objects.none()

    def clean_diagnosis(self):
        diagnosis = self.cleaned_data.get('diagnosis')
        if len(diagnosis.strip()) < 10:
            raise ValidationError("Diagnosis must be at least 10 characters long.")
        return diagnosis

    def clean_treatment(self):
        treatment = self.cleaned_data.get('treatment')
        if len(treatment.strip()) < 10:
            raise ValidationError("Treatment plan must be at least 10 characters long.")
        return treatment


class PrescriptionForm(forms.ModelForm):
    """Form for creating prescriptions with encrypted medication fields"""

    patient = forms.ModelChoiceField(
        queryset=Patient.objects.all(),
        widget=forms.Select(attrs={
            'class': 'form-select',
            'required': True
        }),
        help_text="Select the patient for this prescription"
    )

    medication_name = forms.CharField(
        max_length=200,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter medication name',
            'autocomplete': 'off'
        }),
        help_text="This field will be encrypted for security"
    )

    dosage = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'e.g., 500mg',
        }),
        help_text="This field will be encrypted for security"
    )

    frequency = forms.ChoiceField(
        choices=[
            ('once_daily', 'Once daily'),
            ('twice_daily', 'Twice daily (BID)'),
            ('three_times_daily', 'Three times daily (TID)'),
            ('four_times_daily', 'Four times daily (QID)'),
            ('every_4_hours', 'Every 4 hours'),
            ('every_6_hours', 'Every 6 hours'),
            ('every_8_hours', 'Every 8 hours'),
            ('every_12_hours', 'Every 12 hours'),
            ('as_needed', 'As needed (PRN)'),
            ('with_meals', 'With meals'),
            ('before_meals', 'Before meals'),
            ('at_bedtime', 'At bedtime'),
            ('weekly', 'Weekly'),
            ('other', 'Other (specify in notes)')
        ],
        widget=forms.Select(attrs={
            'class': 'form-select'
        }),
        help_text="How often should the medication be taken?"
    )

    duration = forms.ChoiceField(
        choices=[
            ('3_days', '3 days'),
            ('5_days', '5 days'),
            ('7_days', '1 week'),
            ('10_days', '10 days'),
            ('14_days', '2 weeks'),
            ('21_days', '3 weeks'),
            ('30_days', '1 month'),
            ('60_days', '2 months'),
            ('90_days', '3 months'),
            ('6_months', '6 months'),
            ('12_months', '1 year'),
            ('ongoing', 'Ongoing'),
            ('until_finished', 'Until finished'),
            ('as_directed', 'As directed by physician')
        ],
        widget=forms.Select(attrs={
            'class': 'form-select'
        }),
        help_text="Total duration of treatment"
    )

    # Additional fields for prescription details
    quantity = forms.IntegerField(
        required=False,
        min_value=1,
        max_value=180,
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'placeholder': '30',
            'min': '1',
            'max': '180'
        }),
        help_text="Number of pills/doses to dispense"
    )

    refills = forms.ChoiceField(
        choices=[
            (0, 'No refills'),
            (1, '1 refill'),
            (2, '2 refills'),
            (3, '3 refills'),
            (6, '6 refills'),
            (12, '12 refills')
        ],
        initial=0,
        widget=forms.Select(attrs={
            'class': 'form-select'
        }),
        help_text="Number of authorized refills"
    )

    instructions = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'Special instructions (e.g., take with food, avoid alcohol)...'
        }),
        help_text="Additional instructions for the patient"
    )

    priority = forms.ChoiceField(
        choices=[
            ('normal', 'Normal'),
            ('urgent', 'Urgent'),
            ('stat', 'STAT (Immediate)')
        ],
        initial='normal',
        widget=forms.Select(attrs={
            'class': 'form-select'
        }),
        help_text="Prescription priority level"
    )

    class Meta:
        model = Prescription
        fields = ['patient', 'medication_name', 'dosage', 'frequency', 'duration']

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)

        # Filter patients based on user permissions
        if user and hasattr(user, 'user_type'):
            if user.user_type == 'patient':
                # Patients cannot create prescriptions
                self.fields['patient'].queryset = Patient.objects.none()
            elif user.user_type == 'pharmacist':
                # Pharmacists can view but not create prescriptions
                for field in self.fields.values():
                    field.widget.attrs['readonly'] = True

    def clean_medication_name(self):
        medication_name = self.cleaned_data.get('medication_name')
        if len(medication_name.strip()) < 2:
            raise ValidationError("Medication name must be at least 2 characters long.")
        return medication_name.strip()

    def clean_dosage(self):
        dosage = self.cleaned_data.get('dosage')
        if not dosage:
            raise ValidationError("Dosage is required.")

        # Basic dosage format validation
        dosage_pattern = re.compile(r'^\d+(\.\d+)?\s*(mg|g|ml|units|mcg|iu)?$', re.IGNORECASE)
        if not dosage_pattern.match(dosage.strip()):
            raise ValidationError("Enter a valid dosage (e.g., 500mg, 1.5g, 10ml)")

        return dosage.strip()

    def clean_quantity(self):
        quantity = self.cleaned_data.get('quantity')
        if quantity and quantity > 180:
            raise ValidationError("Quantity cannot exceed 180 units for safety reasons.")
        return quantity


class DoctorProfileForm(forms.ModelForm):
    """Form for doctor profile management"""

    class Meta:
        model = Doctor
        fields = ['license_number', 'specialization', 'department']
        widgets = {
            'license_number': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter medical license number'
            }),
            'specialization': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g., Internal Medicine, Cardiology'
            }),
            'department': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g., Emergency Department, ICU'
            }),
        }

    def clean_license_number(self):
        license_number = self.cleaned_data.get('license_number')
        if license_number:
            # Check if license number already exists for other doctors
            existing = Doctor.objects.filter(license_number=license_number)
            if self.instance.pk:
                existing = existing.exclude(pk=self.instance.pk)
            if existing.exists():
                raise ValidationError("This license number is already registered.")
        return license_number


class NurseProfileForm(forms.ModelForm):
    """Form for nurse profile management"""

    class Meta:
        model = Nurse
        fields = ['license_number', 'department']
        widgets = {
            'license_number': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter nursing license number'
            }),
            'department': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g., Emergency Department, ICU, Pediatrics'
            }),
        }


class PharmacistProfileForm(forms.ModelForm):
    """Form for pharmacist profile management"""

    class Meta:
        model = Pharmacist
        fields = ['license_number', 'pharmacy_name']
        widgets = {
            'license_number': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter pharmacy license number'
            }),
            'pharmacy_name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g., Main Hospital Pharmacy'
            }),
        }


class PatientSearchForm(forms.Form):
    """Form for searching patients in the patient list"""

    search = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Search by name, ID, or phone...',
            'id': 'searchInput'
        })
    )

    age_filter = forms.ChoiceField(
        required=False,
        choices=[
            ('', 'All Ages'),
            ('0-18', 'Children (0-18)'),
            ('18-65', 'Adults (18-65)'),
            ('65+', 'Seniors (65+)')
        ],
        widget=forms.Select(attrs={
            'class': 'form-select',
            'id': 'ageFilter'
        })
    )

    status_filter = forms.ChoiceField(
        required=False,
        choices=[
            ('', 'All Patients'),
            ('active', 'Active'),
            ('inactive', 'Inactive'),
            ('new', 'New Patients')
        ],
        widget=forms.Select(attrs={
            'class': 'form-select',
            'id': 'statusFilter'
        })
    )


class TwoFactorSetupForm(forms.Form):
    """Form for 2FA token verification"""

    token = forms.CharField(
        max_length=6,
        min_length=6,
        widget=forms.TextInput(attrs={
            'class': 'form-control form-control-lg text-center',
            'placeholder': '000000',
            'maxlength': '6',
            'pattern': '[0-9]{6}',
            'autocomplete': 'one-time-code',
            'autofocus': True,
            'style': 'font-size: 1.5em; letter-spacing: 0.5em; font-family: monospace;'
        }),
        help_text="Enter the 6-digit code from your authenticator app"
    )

    def clean_token(self):
        token = self.cleaned_data.get('token')
        if not re.match(r'^\d{6}$', token):
            raise ValidationError("Token must be exactly 6 digits.")
        return token


class ContactForm(forms.Form):
    """Form for contacting patients or support"""

    message_type = forms.ChoiceField(
        choices=[
            ('appointment', 'Appointment Reminder'),
            ('prescription', 'Prescription Ready'),
            ('follow_up', 'Follow-up Required'),
            ('general', 'General Message'),
            ('emergency', 'Emergency Alert')
        ],
        widget=forms.Select(attrs={'class': 'form-select'})
    )

    subject = forms.CharField(
        max_length=200,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter message subject'
        })
    )

    message = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 5,
            'placeholder': 'Enter your message...'
        })
    )

    urgent = forms.BooleanField(
        required=False,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        help_text="Mark as urgent if immediate attention is required"
    )


# Custom validation mixins
class EncryptedFieldMixin:
    """Mixin for forms with encrypted fields"""

    def clean(self):
        cleaned_data = super().clean()

        # Log which fields will be encrypted
        encrypted_fields = getattr(self.Meta.model, 'ENCRYPTED_FIELDS', [])
        for field_name in encrypted_fields:
            if field_name in cleaned_data:
                # Add encryption indicator to help text
                if field_name in self.fields:
                    original_help = self.fields[field_name].help_text or ""
                    if "encrypted" not in original_help.lower():
                        self.fields[field_name].help_text = f"{original_help} (This field will be encrypted)"

        return cleaned_data


# Apply mixin to forms with encrypted fields
class SecureMedicalRecordForm(EncryptedFieldMixin, MedicalRecordForm):
    pass


class SecurePrescriptionForm(EncryptedFieldMixin, PrescriptionForm):
    pass