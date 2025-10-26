from django.contrib.auth.management.commands import createsuperuser
from django.core.management import CommandError
from django.contrib.auth import get_user_model

class Command(createsuperuser.Command):
    """
    Custom management command to create a superuser and set the SUPERADMIN role.
    """
    help = 'Create a superuser and assign the SUPERADMIN role for the online shop.'

    def handle(self, *args, **options):
        # Let the original command handle the entire user creation process.
        # This is robust and handles all the validation and prompting.
        super().handle(*args, **options)
        
        # Now, find the user that was just created.
        # The most reliable way is to find the most recently created superuser.
        User = get_user_model()
        try:
            # Find the newest superuser in the database
            user = User.objects.filter(is_superuser=True).latest('date_joined')
            
            # Set our custom role and save the change
            user.role = User.Role.SUPERADMIN
            user.save()
            
            self.stdout.write(self.style.SUCCESS(f"Successfully updated user '{user.email}' with SUPERADMIN role."))
        
        except User.DoesNotExist:
            # This is a fallback and should rarely, if ever, be reached.
            raise CommandError("An error occurred: Could not find the superuser that was just created.")