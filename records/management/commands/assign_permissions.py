# records/management/commands/assign_permissions.py

from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission, Group
from django.contrib.contenttypes.models import ContentType
from records.models import User, MedicalRecord, Prescription, Patient, AccessLog

User = get_user_model()


class Command(BaseCommand):
    help = 'Assign permissions to users based on their user type'

    def add_arguments(self, parser):
        parser.add_argument(
            '--user',
            type=str,
            help='Username to assign permissions to (optional)',
        )
        parser.add_argument(
            '--user-type',
            type=str,
            choices=['doctor', 'nurse', 'pharmacist', 'patient', 'admin'],
            help='User type to assign permissions to (optional)',
        )
        parser.add_argument(
            '--create-groups',
            action='store_true',
            help='Create permission groups',
        )
        parser.add_argument(
            '--assign-all',
            action='store_true',
            help='Assign permissions to all users',
        )

    def handle(self, *args, **options):
        if options['create_groups']:
            self.create_permission_groups()

        if options['assign_all']:
            self.assign_all_permissions()
        elif options['user']:
            self.assign_user_permissions(options['user'])
        elif options['user_type']:
            self.assign_by_user_type(options['user_type'])
        else:
            self.stdout.write('Use --assign-all, --user <username>, or --user-type <type>')

    def create_permission_groups(self):
        """Create permission groups for each user type"""

        self.stdout.write('Creating permission groups...')

        # Doctor Group
        doctor_group, created = Group.objects.get_or_create(name='Doctors')
        if created:
            doctor_permissions = [
                'add_medicalrecord', 'change_medicalrecord', 'view_medicalrecord',
                'view_sensitive_data', 'edit_medical_records',
                'add_prescription', 'change_prescription', 'view_prescription',
                'view_patient', 'change_patient',
                'view_accesslog',
            ]
            self.assign_permissions_to_group(doctor_group, doctor_permissions)
            self.stdout.write(f'✅ Created Doctors group with {len(doctor_permissions)} permissions')

        # Nurse Group
        nurse_group, created = Group.objects.get_or_create(name='Nurses')
        if created:
            nurse_permissions = [
                'view_medicalrecord', 'view_patient', 'change_patient',
                'view_prescription', 'view_accesslog',
            ]
            self.assign_permissions_to_group(nurse_group, nurse_permissions)
            self.stdout.write(f'✅ Created Nurses group with {len(nurse_permissions)} permissions')

        # Pharmacist Group
        pharmacist_group, created = Group.objects.get_or_create(name='Pharmacists')
        if created:
            pharmacist_permissions = [
                'view_prescription', 'change_prescription',
                'view_patient', 'view_accesslog',
            ]
            self.assign_permissions_to_group(pharmacist_group, pharmacist_permissions)
            self.stdout.write(f'✅ Created Pharmacists group with {len(pharmacist_permissions)} permissions')

        # Patient Group
        patient_group, created = Group.objects.get_or_create(name='Patients')
        if created:
            patient_permissions = [
                'view_medicalrecord', 'view_prescription',  # Will be filtered in views
            ]
            self.assign_permissions_to_group(patient_group, patient_permissions)
            self.stdout.write(f'✅ Created Patients group with {len(patient_permissions)} permissions')

        # Admin Group
        admin_group, created = Group.objects.get_or_create(name='Administrators')
        if created:
            admin_permissions = Permission.objects.filter(
                content_type__app_label='records'
            )
            admin_group.permissions.set(admin_permissions)
            self.stdout.write(f'✅ Created Administrators group with all permissions')

    def assign_permissions_to_group(self, group, permission_codenames):
        """Assign permissions to a group"""
        for codename in permission_codenames:
            try:
                permission = Permission.objects.get(codename=codename)
                group.permissions.add(permission)
            except Permission.DoesNotExist:
                self.stdout.write(f'⚠️  Permission {codename} not found')

    def assign_all_permissions(self):
        """Assign permissions to all users based on their user type"""

        self.stdout.write('Assigning permissions to all users...')

        users_updated = 0
        for user in User.objects.all():
            if self.assign_user_permissions_by_type(user):
                users_updated += 1

        self.stdout.write(f'✅ Updated permissions for {users_updated} users')

    def assign_user_permissions(self, username):
        """Assign permissions to specific user"""
        try:
            user = User.objects.get(username=username)
            if self.assign_user_permissions_by_type(user):
                self.stdout.write(f'✅ Updated permissions for {username}')
            else:
                self.stdout.write(f'❌ No permissions assigned to {username}')
        except User.DoesNotExist:
            self.stdout.write(f'❌ User {username} not found')

    def assign_by_user_type(self, user_type):
        """Assign permissions to all users of specific type"""
        users = User.objects.filter(user_type=user_type)

        if not users.exists():
            self.stdout.write(f'❌ No users found with type: {user_type}')
            return

        users_updated = 0
        for user in users:
            if self.assign_user_permissions_by_type(user):
                users_updated += 1

        self.stdout.write(f'✅ Updated permissions for {users_updated} {user_type} users')

    def assign_user_permissions_by_type(self, user):
        """Assign permissions based on user type and add to appropriate group"""

        if not user.user_type:
            return False

        # Clear existing permissions and groups
        user.user_permissions.clear()
        user.groups.clear()

        permission_mapping = {
            'doctor': {
                'group': 'Doctors',
                'permissions': [
                    'add_medicalrecord', 'change_medicalrecord', 'view_medicalrecord',
                    'view_sensitive_data', 'edit_medical_records',
                    'add_prescription', 'change_prescription', 'view_prescription',
                    'view_patient', 'change_patient', 'view_accesslog',
                ]
            },
            'nurse': {
                'group': 'Nurses',
                'permissions': [
                    'view_medicalrecord', 'view_patient', 'change_patient',
                    'view_prescription', 'view_accesslog',
                ]
            },
            'pharmacist': {
                'group': 'Pharmacists',
                'permissions': [
                    'view_prescription', 'change_prescription',
                    'view_patient', 'view_accesslog',
                ]
            },
            'patient': {
                'group': 'Patients',
                'permissions': [
                    'view_medicalrecord', 'view_prescription',
                ]
            },
            'admin': {
                'group': 'Administrators',
                'permissions': 'all',  # Special case for all permissions
                'staff': True,
                'superuser': True
            }
        }

        if user.user_type not in permission_mapping:
            return False

        config = permission_mapping[user.user_type]

        # Add to group
        try:
            group = Group.objects.get(name=config['group'])
            user.groups.add(group)
        except Group.DoesNotExist:
            self.stdout.write(f'⚠️  Group {config["group"]} not found')

        # Assign individual permissions
        if config['permissions'] == 'all':
            # Admin gets all permissions
            permissions = Permission.objects.filter(content_type__app_label='records')
            user.user_permissions.set(permissions)

            # Make admin staff and superuser
            user.is_staff = True
            user.is_superuser = True
            user.save()
        else:
            # Assign specific permissions
            for codename in config['permissions']:
                try:
                    permission = Permission.objects.get(codename=codename)
                    user.user_permissions.add(permission)
                except Permission.DoesNotExist:
                    self.stdout.write(f'⚠️  Permission {codename} not found for {user.username}')

        self.stdout.write(f'✅ {user.username} ({user.user_type}) - permissions assigned')
        return True

    def show_user_permissions(self, username):
        """Show current permissions for a user"""
        try:
            user = User.objects.get(username=username)

            self.stdout.write(f'\n📋 Permissions for {username} ({user.user_type}):')
            self.stdout.write('=' * 50)

            # Show groups
            groups = user.groups.all()
            if groups:
                self.stdout.write(f'Groups: {", ".join([g.name for g in groups])}')

            # Show individual permissions
            permissions = user.user_permissions.all()
            if permissions:
                self.stdout.write('Individual Permissions:')
                for perm in permissions:
                    self.stdout.write(f'  - {perm.codename}')

            # Show effective permissions (including from groups)
            all_perms = user.get_all_permissions()
            self.stdout.write(f'\nTotal Permissions: {len(all_perms)}')

        except User.DoesNotExist:
            self.stdout.write(f'❌ User {username} not found')

# Usage examples:
# python manage.py assign_permissions --create-groups
# python manage.py assign_permissions --assign-all
# python manage.py assign_permissions --user doctor1
# python manage.py assign_permissions --user-type doctor