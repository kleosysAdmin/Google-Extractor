from rest_framework import serializers
from django.contrib.auth.hashers import make_password
from .models import User, Role

class UserRegistrationSerializer(serializers.ModelSerializer):
    role = serializers.CharField(write_only=True, required=True)
    password = serializers.CharField(write_only=True, required=True)
    confirm_password = serializers.CharField(write_only=True, required=True)
    
    class Meta:
        model = User
        fields = ['users_first_name', 'users_last_name', 'users_phone_number', 
                  'password', 'confirm_password', 'role']
        
    def validate(self, data):
        # Check if passwords match
        if data.get('password') != data.get('confirm_password'):
            raise serializers.ValidationError({"confirm_password": "Passwords do not match."})
        
        # Check if role exists
        role_key = data.get('role')
        try:
            role = Role.objects.get(roles_keys=role_key)
        except Role.DoesNotExist:
            raise serializers.ValidationError({"role": f"Role '{role_key}' does not exist."})
        
        # Check if phone number already exists
        if User.objects.filter(users_phone_number=data.get('users_phone_number')).exists():
            raise serializers.ValidationError({"users_phone_number": "This phone number is already registered."})
        
        return data
    
    def create(self, validated_data):
        # Remove confirm_password from validated data
        validated_data.pop('confirm_password')
        
        # Get role object
        role_key = validated_data.pop('role')
        role = Role.objects.get(roles_keys=role_key)
        
        # Hash password
        password = validated_data.pop('password')
        hashed_password = make_password(password)
        
        # Create user
        user = User.objects.create(
            users_roles_keys=role,
            users_password=hashed_password,
            users_is_active=True,
            users_is_deleted=False,
            **validated_data
        )
        
        return user