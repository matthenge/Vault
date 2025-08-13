# records/management/commands/create_test_users.py

from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from records.models import User, Patient, Doctor, Nurse, Pharmacist
from django.db import transaction
import uuid

User = get_user_model()


class Command(BaseCommand):
    help = 'Create test users for the medical records system'

    def add_arguments(self, parser):
        parser.add_argument(
            '--all',
            action='store_true',
            help='Create all test users',
        )
        parser.add_argument(
            '--doctors',
            type=int,
            default=2,
            help='Number of doctors to create (default: 2)',
        )
        parser.add_argument(
            '--nurses',
            type=int,
            default=3,
            help='Number of nurses to create (default: 3)',
        )
        parser.add_argument(
            '--pharmacists',
            type=int,
            default=1,
            help='Number of pharmacists to create (default: 1)',
        )
        parser.add_argument(
            '--patients',
            type=int,
            default=5,
            help='Number of patients to create (default: 5)',
        )

    def handle(self, *args, **options):
        with transaction.atomic():
            if options['all']:
                self.create_all_users(options)
            else:
                self.stdout.write('Use --all to create test users, or specify individual counts')
                return

        self.stdout.write(
            self.style.SUCCESS('Successfully created test users!')
        )

    def create_all_users(self, options):
        # Create admin user
        self.create_admin_user()

        # Create doctors
        for i in range(options['doctors']):
            self.create_doctor(i + 1)

        # Create nurses
        for i in range(options['nurses']):
            self.create_nurse(i + 1)

        # Create pharmacists
        for i in range(options['pharmacists']):
            self.create_pharmacist(i + 1)

        # Create patients
        for i in range(options['patients']):
            self.create_patient(i + 1)

    def create_admin_user(self):
        if not User.objects.filter(username='admin').exists():
            admin = User.objects.create_user(
                username='admin',
                email='admin@hospital.com',
                password='admin123',
                first_name='System',
                last_name='Administrator',
                user_type='admin',
                is_staff=True,
                is_superuser=True
            )
            self.stdout.write(f'Created admin user: admin / admin123')

    def create_doctor(self, num):
        username = f'doctor{num}'
        if not User.objects.filter(username=username).exists():
            user = User.objects.create_user(
                username=username,
                email=f'doctor{num}@hospital.com',
                password='doctor123',
                first_name=f'John',
                last_name=f'Doctor{num}',
                user_type='doctor',
                phone=f'555-010{num}'
            )

            specializations = ['Cardiology', 'Neurology', 'Pediatrics', 'Internal Medicine', 'Surgery']
            departments = ['Emergency', 'ICU', 'Cardiology', 'Neurology', 'General']

            doctor = Doctor.objects.create(
                user=user,
                license_number=f'MD-{10000 + num}',
                specialization=specializations[num % len(specializations)],
                department=departments[num % len(departments)]
            )

            self.stdout.write(f'Created doctor: {username} / doctor123')

    def create_nurse(self, num):
        username = f'nurse{num}'
        if not User.objects.filter(username=username).exists():
            user = User.objects.create_user(
                username=username,
                email=f'nurse{num}@hospital.com',
                password='nurse123',
                first_name=f'Jane',
                last_name=f'Nurse{num}',
                user_type='nurse',
                phone=f'555-020{num}'
            )

            departments = ['Emergency', 'ICU', 'General Ward', 'Pediatrics', 'Surgery']

            nurse = Nurse.objects.create(
                user=user,
                license_number=f'RN-{20000 + num}',
                department=departments[num % len(departments)]
            )

            self.stdout.write(f'Created nurse: {username} / nurse123')

    def create_pharmacist(self, num):
        username = f'pharmacist{num}'
        if not User.objects.filter(username=username).exists():
            user = User.objects.create_user(
                username=username,
                email=f'pharmacist{num}@hospital.com',
                password='pharm123',
                first_name=f'Robert',
                last_name=f'Pharmacist{num}',
                user_type='pharmacist',
                phone=f'555-030{num}'
            )

            pharmacies = ['Main Hospital Pharmacy', 'Emergency Pharmacy', 'Outpatient Pharmacy']

            pharmacist = Pharmacist.objects.create(
                user=user,
                license_number=f'RPh-{30000 + num}',
                pharmacy_name=pharmacies[num % len(pharmacies)]
            )

            self.stdout.write(f'Created pharmacist: {username} / pharm123')

    def create_patient(self, num):
        username = f'patient{num}'

        # Create user account for patient (optional)
        user = None
        if num <= 3:  # Only first 3 patients get user accounts
            if not User.objects.filter(username=username).exists():
                user = User.objects.create_user(
                    username=username,
                    email=f'patient{num}@email.com',
                    password='patient123',
                    first_name=f'Patient',
                    last_name=f'User{num}',
                    user_type='patient',
                    phone=f'555-040{num}'
                )
                self.stdout.write(f'Created patient user: {username} / patient123')

        # Create patient profile
        patient_id = f'P-{str(uuid.uuid4().hex[:8]).upper()}'
        if not Patient.objects.filter(patient_id=patient_id).exists():
            first_names = ['Alice', 'Bob', 'Charlie', 'Diana', 'Edward', 'Fiona', 'George']
            last_names = ['Smith', 'Johnson', 'Williams', 'Brown', 'Jones', 'Garcia', 'Miller']

            from datetime import date, timedelta
            import random

            # Generate random birth date (18-80 years old)
            today = date.today()
            min_age = 18
            max_age = 80
            birth_date = today - timedelta(days=random.randint(min_age * 365, max_age * 365))

            patient = Patient.objects.create(
                user=user,
                patient_id=patient_id,
                first_name=first_names[num % len(first_names)],
                last_name=last_names[num % len(last_names)],
                date_of_birth=birth_date,
                phone=f'555-100{num:02d}',
                address=f'{num * 100} Main St, City, State 12345',
                emergency_contact=f'Emergency Contact {num} - 555-200{num:02d}'
            )

            self.stdout.write(f'Created patient: {patient.patient_id} - {patient.first_name} {patient.last_name}')

    def print_summary(self):
        self.stdout.write('\n' + '=' * 50)
        self.stdout.write('SUMMARY OF CREATED USERS:')
        self.stdout.write('=' * 50)

        users_by_type = {}
        for user_type, _ in User.USER_TYPES:
            count = User.objects.filter(user_type=user_type).count()
            users_by_type[user_type] = count

        for user_type, count in users_by_type.items():
            self.stdout.write(f'{user_type.title()}: {count} users')

        self.stdout.write(f'\nTotal patients: {Patient.objects.count()}')
        self.stdout.write(f'Total doctors: {Doctor.objects.count()}')
        self.stdout.write(f'Total nurses: {Nurse.objects.count()}')
        self.stdout.write(f'Total pharmacists: {Pharmacist.objects.count()}')
