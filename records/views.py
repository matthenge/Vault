from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied
from django.conf import settings
from django.contrib import messages
from django.template import TemplateDoesNotExist
from django.utils import timezone
from datetime import date, timedelta
from django.http import JsonResponse
from django_otp.decorators import otp_required
from django_otp.plugins.otp_totp.models import TOTPDevice
from django_otp import match_token
import qrcode
import io
import base64
import uuid
from .models import *
from .forms import *


def login_view(request):
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']

        user = authenticate(request, username=username, password=password)
        if user:
            # Check if user has 2FA enabled
            totp_devices = TOTPDevice.objects.filter(user=user, confirmed=True)
            if totp_devices.exists():
                # Store user info in session for 2FA verification
                request.session['pre_2fa_user_id'] = user.id
                request.session['pre_2fa_user_backend'] = user.backend

                # Log partial login attempt
                AccessLog.objects.create(
                    user=user,
                    action='LOGIN_PARTIAL',
                    resource='AUTH',
                    ip_address=get_client_ip(request),
                    success=True
                )

                # Redirect to 2FA verification
                return redirect('verify_2fa')
            else:
                # No 2FA required, complete login
                AccessLog.objects.create(
                    user=user,
                    action='LOGIN_SUCCESS',
                    resource='AUTH',
                    ip_address=get_client_ip(request),
                    success=True
                )
                login(request, user)
                return redirect('dashboard')
        else:
            # Log failed attempt (no user, so user=None)
            AccessLog.objects.create(
                user=None,
                action='LOGIN_FAILED',
                resource='AUTH',
                ip_address=get_client_ip(request),
                success=False,
                username_attempted=username  # Store the attempted username
            )
            messages.error(request, 'Invalid credentials')

    return render(request, 'login.html')


def verify_2fa_view(request):
    # Check if user is in the process of 2FA verification
    if 'pre_2fa_user_id' not in request.session:
        messages.error(request, 'Please log in first.')
        return redirect('login')

    user_id = request.session['pre_2fa_user_id']
    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        messages.error(request, 'Invalid session. Please log in again.')
        return redirect('login')

    if request.method == 'POST':
        token = request.POST.get('token')

        # Verify the 2FA token
        device = match_token(user, token)
        if device:
            # Token is valid, complete the login
            user.backend = request.session.get('pre_2fa_user_backend', 'django.contrib.auth.backends.ModelBackend')
            login(request, user)

            # Clean up session
            del request.session['pre_2fa_user_id']
            if 'pre_2fa_user_backend' in request.session:
                del request.session['pre_2fa_user_backend']

            # Log successful 2FA login
            AccessLog.objects.create(
                user=user,
                action='LOGIN_SUCCESS_2FA',
                resource='AUTH',
                ip_address=get_client_ip(request),
                success=True
            )

            messages.success(request, 'Successfully logged in with 2FA!')
            return redirect('dashboard')
        else:
            # Invalid token
            AccessLog.objects.create(
                user=user,
                action='LOGIN_FAILED_2FA',
                resource='AUTH',
                ip_address=get_client_ip(request),
                success=False
            )
            messages.error(request, 'Invalid 2FA token. Please try again.')

    context = {
        'user': user,
    }
    return render(request, 'verify_2fa.html', context)


@login_required
def logout_view(request):
    # Log logout action
    AccessLog.objects.create(
        user=request.user,
        action='LOGOUT',
        resource='AUTH',
        ip_address=get_client_ip(request),
        success=True
    )
    logout(request)
    messages.success(request, 'You have been logged out successfully.')
    return redirect('login')


@login_required
def dashboard_view(request):
    # Additional 2FA check for sensitive operations
    if not request.user.is_verified():
        # User is logged in but hasn't completed 2FA
        messages.warning(request, 'Please complete two-factor authentication for full access.')
        # Still allow basic access but with limited functionality

    context = {}
    user_type = request.user.user_type

    # Handle case where user_type might be empty or None
    if not user_type:
        user_type = 'general'

    if user_type == 'doctor':
        try:
            doctor = Doctor.objects.get(user=request.user)
            context['patients'] = Patient.objects.all()
            context['recent_records'] = MedicalRecord.objects.filter(
                doctor=doctor
            ).order_by('-created_at')[:5]
        except Doctor.DoesNotExist:
            messages.warning(request, 'Doctor profile not found. Please contact admin.')
            user_type = 'general'

    elif user_type == 'nurse':
        context['patients'] = Patient.objects.all()

    elif user_type == 'pharmacist':
        context['prescriptions'] = Prescription.objects.filter(
            is_filled=False
        ).order_by('-prescribed_date')

    elif user_type == 'patient':
        try:
            patient = Patient.objects.get(user=request.user)
            context['medical_records'] = MedicalRecord.objects.filter(patient=patient)
            context['prescriptions'] = Prescription.objects.filter(patient=patient)
        except Patient.DoesNotExist:
            messages.warning(request, 'Patient profile not found. Please contact admin.')
            user_type = 'general'

    # Always include user info in context
    context['user'] = request.user
    context['user_type'] = user_type
    context['is_2fa_verified'] = request.user.is_verified()

    # Try specific template first, fall back to general dashboard
    template_name = f'dashboard_{user_type}.html'
    try:
        return render(request, template_name, context)
    except TemplateDoesNotExist:
        # Fallback to general dashboard
        return render(request, 'dashboard_general.html', context)


@login_required
@permission_required('records.view_sensitive_data', raise_exception=True)
def medical_record_detail(request, record_id):
    record = get_object_or_404(MedicalRecord, record_id=record_id)

    # `view_sensitive_data` is granted to every doctor account-wide, so the
    # permission check above alone would let any doctor pull up any patient's
    # PHI by guessing/enumerating record IDs. Scope access to the doctor
    # actually assigned to this record (or an administrator).
    is_assigned_doctor = record.doctor.user_id == request.user.id
    if not (request.user.is_superuser or is_assigned_doctor):
        AccessLog.objects.create(
            user=request.user,
            action='VIEW_MEDICAL_RECORD_DENIED',
            resource=f'MedicalRecord:{record_id}',
            ip_address=get_client_ip(request),
            success=False,
        )
        raise PermissionDenied('You do not have access to this medical record.')

    # Decrypt sensitive data
    decrypted_diagnosis = record.decrypt_field(record.diagnosis)
    decrypted_treatment = record.decrypt_field(record.treatment)
    decrypted_notes = record.decrypt_field(record.notes)

    # Log access
    AccessLog.objects.create(
        user=request.user,
        action='VIEW_MEDICAL_RECORD',
        resource=f'MedicalRecord:{record_id}',
        ip_address=get_client_ip(request)
    )

    context = {
        'record': record,
        'diagnosis': decrypted_diagnosis,
        'treatment': decrypted_treatment,
        'notes': decrypted_notes,
    }
    return render(request, 'medical_record_detail.html', context)


@login_required
def create_medical_record(request):
    if request.method == 'POST':
        form = MedicalRecordForm(request.POST, user=request.user)
        if form.is_valid():
            record = form.save(commit=False)

            # Generate unique record ID
            record.record_id = f"MR-{uuid.uuid4().hex[:8].upper()}"

            # Encrypt sensitive data before saving
            record.diagnosis = record.encrypt_field(form.cleaned_data['diagnosis'])
            record.treatment = record.encrypt_field(form.cleaned_data['treatment'])
            record.notes = record.encrypt_field(form.cleaned_data['notes'])

            try:
                record.doctor = Doctor.objects.get(user=request.user)
            except Doctor.DoesNotExist:
                messages.error(request, 'Only doctors can create medical records.')
                return redirect('dashboard')

            record.save()

            # Log creation
            AccessLog.objects.create(
                user=request.user,
                action='CREATE_MEDICAL_RECORD',
                resource=f'MedicalRecord:{record.record_id}',
                ip_address=get_client_ip(request)
            )

            messages.success(request, 'Medical record created successfully')
            return redirect('dashboard')
    else:
        form = MedicalRecordForm(user=request.user)

    return render(request, 'create_record.html', {'form': form})


@login_required
def create_prescription(request):
    if request.method == 'POST':
        form = PrescriptionForm(request.POST)
        if form.is_valid():
            prescription = form.save(commit=False)

            # Generate unique prescription ID
            prescription.prescription_id = f"RX-{uuid.uuid4().hex[:8].upper()}"

            try:
                prescription.doctor = Doctor.objects.get(user=request.user)
            except Doctor.DoesNotExist:
                messages.error(request, 'Only doctors can create prescriptions.')
                return redirect('dashboard')

            # Encrypt sensitive medication data
            prescription.medication_name = prescription.encrypt_field(form.cleaned_data['medication_name'])
            prescription.dosage = prescription.encrypt_field(form.cleaned_data['dosage'])

            prescription.save()

            # Log creation
            AccessLog.objects.create(
                user=request.user,
                action='CREATE_PRESCRIPTION',
                resource=f'Prescription:{prescription.prescription_id}',
                ip_address=get_client_ip(request)
            )

            messages.success(request, 'Prescription created successfully')
            return redirect('dashboard')
    else:
        form = PrescriptionForm()

    return render(request, 'create_prescription.html', {'form': form})


@login_required
def patient_list(request):
    """Display list of all patients with statistics"""

    # Check user permissions
    if request.user.user_type not in ['doctor', 'nurse', 'admin']:
        messages.error(request, 'You do not have permission to view patient list.')
        return redirect('dashboard')

    # Get all patients
    patients = Patient.objects.all().order_by('last_name', 'first_name')

    # Calculate age and status for each patient
    today = date.today()
    one_week_ago = timezone.now() - timedelta(days=7)

    for patient in patients:
        # Calculate age
        patient.calculated_age = today.year - patient.date_of_birth.year
        if today.month < patient.date_of_birth.month or \
                (today.month == patient.date_of_birth.month and today.day < patient.date_of_birth.day):
            patient.calculated_age -= 1

        # Determine status
        if patient.created_at >= one_week_ago:
            patient.status = 'new'
            patient.status_class = 'bg-warning'
        else:
            patient.status = 'active'
            patient.status_class = 'bg-success'

    # Calculate statistics
    total_patients = patients.count()
    new_patients = patients.filter(created_at__gte=one_week_ago).count()

    # Calculate birthdays this month
    current_month = today.month
    birthdays_this_month = patients.filter(
        date_of_birth__month=current_month
    ).count()

    # Active patients (had some activity in the last month)
    one_month_ago = timezone.now() - timedelta(days=30)
    # This would need a last_activity field or medical records check
    active_patients = total_patients  # Simplified for now

    # Log access
    from .models import AccessLog
    AccessLog.objects.create(
        user=request.user,
        action='VIEW_PATIENT_LIST',
        resource='PatientList',
        ip_address=get_client_ip(request),
        success=True
    )

    context = {
        'patients': patients,
        'total_patients': total_patients,
        'active_patients': active_patients,
        'new_patients': new_patients,
        'birthdays_this_month': birthdays_this_month,
    }

    return render(request, 'patient_list.html', context)


def get_client_ip(request):
    """Get client IP address.

    X-Forwarded-For is client-supplied and trivially spoofable, so it is
    only trusted when the deployment explicitly runs behind a proxy that
    sets it (settings.TRUST_X_FORWARDED_FOR); otherwise these access-log
    entries could be forged with an arbitrary IP.
    """
    if getattr(settings, 'TRUST_X_FORWARDED_FOR', False):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


# 2FA Setup Views
@login_required
def setup_2fa(request):
    device = TOTPDevice.objects.filter(user=request.user, confirmed=False).first()
    if not device:
        device = TOTPDevice.objects.create(user=request.user, confirmed=False)

    # Generate QR code
    qr_code_url = device.config_url
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(qr_code_url)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    img.save(buffer, format='PNG')
    buffer.seek(0)
    qr_code_data = base64.b64encode(buffer.getvalue()).decode()

    context = {
        'qr_code_data': qr_code_data,
        'secret_key': device.key,
    }
    return render(request, 'setup_2fa.html', context)


@login_required
def confirm_2fa(request):
    if request.method == 'POST':
        token = request.POST.get('token')
        device = TOTPDevice.objects.filter(user=request.user, confirmed=False).first()

        if device and device.verify_token(token):
            device.confirmed = True
            device.save()
            messages.success(request, '2FA has been successfully enabled!')
            return redirect('dashboard')
        else:
            messages.error(request, 'Invalid token. Please try again.')

    return render(request, 'confirm_2fa.html')
