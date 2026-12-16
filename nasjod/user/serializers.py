from rest_framework import serializers
from .models import User, UserContributor

class UserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False)
    confirm_password = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = User
        fields = [
            'id', 'identifier', 'username', 'email', 'sex', 'birth_date', 'first_name',
            'last_name', 'phone_number', 'created_at', 'updated_at', 'address',
            'photo', 'password', 'confirm_password', 'is_staff', 'is_superuser', 'is_active',
            'groups', 'user_permissions',
        ]
        extra_kwargs = {
            'id': {'read_only': True},
            'identifier': {'read_only': True},
            'created_at': {'read_only': True},
            'updated_at': {'read_only': True},
            'is_staff': {'read_only': True},
            'is_superuser': {'read_only': True},
            'is_active': {'read_only': True},
            'groups': {'read_only': True},
            'user_permissions': {'read_only': True},
        }

    def validate(self, data):
        password = data.get('password')
        confirm_password = data.pop('confirm_password', None)

        if password:
            if not confirm_password:
                raise serializers.ValidationError({"confirm_password": "This field is required when setting a password."})
            if password != confirm_password:
                raise serializers.ValidationError({"password": "Passwords must match."})
        return data

    def create(self, validated_data):
        password = validated_data.pop('password', None)
        user = User.objects.create(**validated_data)
        if password:
            user.set_password(password)
        user.save()
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        if password:
            instance.set_password(password)
        return super().update(instance, validated_data)


class UserContributorSerializer(serializers.ModelSerializer):

    class Meta:
        model = UserContributor
        fields = '__all__'

    def create(self, validated_data):
        # Check if a UserContributor with the same name and email already exists
        name = validated_data.get('name')
        email = validated_data.get('email')

        existing_instance = UserContributor.objects.filter(name=name, email=email).first()

        if existing_instance:
            # If an instance exists, update the masjids field
            new_masjids = validated_data.get('masjids')
            if new_masjids:
                # Append the new value to the existing one
                if existing_instance.masjids:
                    existing_instance.masjids = f"{existing_instance.masjids};{new_masjids}"
                else:
                    existing_instance.masjids = new_masjids
            # Save and return the updated instance
            existing_instance.save()
            return existing_instance
        else:
            # If no such instance exists, create a new one
            return super().create(validated_data)
