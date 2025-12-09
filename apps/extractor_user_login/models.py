from django.db import models
from django.contrib.auth.hashers import check_password

# Role Model (Admin, GMB, Search, Company)
class Role(models.Model):
    roles_id = models.AutoField(primary_key=True)
    roles_keys = models.CharField(max_length=50, unique=True, null=True, blank=True)
    roles_name = models.CharField(max_length=255, null=True, blank=True)
    roles_is_active = models.BooleanField(default=True)
    roles_is_deleted = models.BooleanField(default=False)
    roles_created_at = models.DateTimeField(auto_now_add=True)
    roles_updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "roles"
        
    def __str__(self):
        return self.roles_name if self.roles_name else self.roles_keys


# User Model
class User(models.Model):
    users_id = models.AutoField(primary_key=True)
    # Link to Role table using the unique 'roles_keys'
    users_roles_keys = models.ForeignKey(Role, to_field="roles_keys", db_column="users_roles_keys", on_delete=models.CASCADE, null=True, blank=True)
    
    users_first_name = models.CharField(max_length=255, null=True, blank=True)
    users_last_name = models.CharField(max_length=255, null=True, blank=True)
    
    # Core login fields
    users_password = models.TextField(null=True, blank=True) # Stores the hashed password
    users_phone_number = models.CharField(max_length=20, unique=True, null=True, blank=True)
    
    # Status flags
    users_is_active = models.BooleanField(default=True)
    users_is_deleted = models.BooleanField(default=False)
    users_created_at = models.DateTimeField(auto_now_add=True)
    users_updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "users"
        
    def __str__(self):
        return f"{self.users_first_name} ({self.users_roles_keys.roles_keys if self.users_roles_keys else 'No Role'})"
        
    def check_password(self, raw_password):
        # Helper method for password validation
        return check_password(raw_password, self.users_password)