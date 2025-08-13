from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, Patient, Doctor, Nurse, Pharmacist, MedicalRecord, Prescription, AccessLog


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    """Custom admin for User model with additional fields"""

    # Add user_type and phone to the user admin
    fieldsets = UserAdmin.fieldsets + (
        ('Additional Info', {
            'fields': ('user_type', 'phone')
        }),
    )

    # Add to list display
    list_display = ['username', 'email', 'first_name', 'last_name', 'user_type', 'is_active', 'date_joined']
    list_filter = ['user_type', 'is_active', 'is_staff', 'date_joined']
    search_fields = ['username', 'email', 'first_name', 'last_name']

    # Add user_type to add form
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Additional Info', {
            'fields': ('email', 'first_name', 'last_name', 'user_type', 'phone')
        }),
    )


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ['patient_id', 'first_name', 'last_name', 'date_of_birth', 'phone', 'created_at']
    list_filter = ['created_at', 'date_of_birth']
    search_fields = ['patient_id', 'first_name', 'last_name', 'phone']
    readonly_fields = ['created_at']

    fieldsets = (
        ('Personal Information', {
            'fields': ('user', 'patient_id', 'first_name', 'last_name', 'date_of_birth')
        }),
        ('Contact Information', {
            'fields': ('phone', 'address', 'emergency_contact')
        }),
        ('System Information', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = ['user', 'license_number', 'specialization', 'department']
    list_filter = ['specialization', 'department']
    search_fields = ['user__first_name', 'user__last_name', 'license_number', 'specialization']

    fieldsets = (
        ('User Account', {
            'fields': ('user',)
        }),
        ('Professional Information', {
            'fields': ('license_number', 'specialization', 'department')
        }),
    )


@admin.register(Nurse)
class NurseAdmin(admin.ModelAdmin):
    list_display = ['user', 'license_number', 'department']
    list_filter = ['department']
    search_fields = ['user__first_name', 'user__last_name', 'license_number']


@admin.register(Pharmacist)
class PharmacistAdmin(admin.ModelAdmin):
    list_display = ['user', 'license_number', 'pharmacy_name']
    list_filter = ['pharmacy_name']
    search_fields = ['user__first_name', 'user__last_name', 'license_number']


@admin.register(MedicalRecord)
class MedicalRecordAdmin(admin.ModelAdmin):
    list_display = ['record_id', 'patient', 'doctor', 'created_at', 'updated_at']
    list_filter = ['created_at', 'updated_at', 'doctor__specialization']
    search_fields = ['record_id', 'patient__first_name', 'patient__last_name', 'doctor__user__first_name']
    readonly_fields = ['record_id', 'created_at', 'updated_at']

    fieldsets = (
        ('Record Information', {
            'fields': ('record_id', 'patient', 'doctor')
        }),
        ('Medical Data (Encrypted)', {
            'fields': ('diagnosis', 'treatment', 'notes'),
            'description': 'These fields contain encrypted data'
        }),
        ('System Information', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(Prescription)
class PrescriptionAdmin(admin.ModelAdmin):
    list_display = ['prescription_id', 'patient', 'doctor', 'prescribed_date', 'is_filled', 'filled_by']
    list_filter = ['prescribed_date', 'is_filled', 'doctor__specialization']
    search_fields = ['prescription_id', 'patient__first_name', 'patient__last_name']
    readonly_fields = ['prescription_id', 'prescribed_date']

    fieldsets = (
        ('Prescription Information', {
            'fields': ('prescription_id', 'patient', 'doctor')
        }),
        ('Medication (Encrypted)', {
            'fields': ('medication_name', 'dosage', 'frequency', 'duration'),
            'description': 'Medication name and dosage are encrypted'
        }),
        ('Fulfillment', {
            'fields': ('is_filled', 'filled_by')
        }),
        ('System Information', {
            'fields': ('prescribed_date',),
            'classes': ('collapse',)
        }),
    )


@admin.register(AccessLog)
class AccessLogAdmin(admin.ModelAdmin):
    list_display = ['timestamp', 'user', 'action', 'resource', 'success', 'ip_address']
    list_filter = ['timestamp', 'action', 'success']
    search_fields = ['user__username', 'action', 'resource', 'ip_address']
    readonly_fields = ['timestamp', 'user', 'action', 'resource', 'success', 'ip_address', 'username_attempted']

    def has_add_permission(self, request):
        # Don't allow manual creation of access logs
        return False

    def has_change_permission(self, request, obj=None):
        # Don't allow editing access logs
        return False


# Register the custom user admin
# admin.site.unregister(User)
# admin.site.register(User, CustomUserAdmin)

# Customize admin site headers
admin.site.site_header = "Medical Records Administration"
admin.site.site_title = "Medical Records Admin"
admin.site.index_title = "Welcome to Medical Records Administration"
