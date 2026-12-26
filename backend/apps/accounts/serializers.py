from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from .models import Customer, Industry, get_central_industry

User = get_user_model()


class RegisterSerializer(serializers.Serializer):
    """Validates and creates a new Customer or Industry user account."""

    name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
    role = serializers.ChoiceField(choices=['customer', 'industry'])
    age = serializers.IntegerField(required=False, min_value=1, max_value=120)
    industry_id = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=150,
    )

    def validate_name(self, value):
        cleaned_name = value.strip()
        if not cleaned_name:
            raise serializers.ValidationError('Full name is required.')
        return cleaned_name

    def validate_email(self, value):
        cleaned_email = value.strip().lower()
        if User.objects.filter(email__iexact=cleaned_email).exists():
            raise serializers.ValidationError('Email already registered')
        return cleaned_email

    def validate_password(self, value):
        try:
            validate_password(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages)
        return value

    def validate(self, attrs):
        role = attrs.get('role')

        if role == 'customer':
            if attrs.get('age') is None:
                raise serializers.ValidationError(
                    {'age': 'Age is required for customers'}
                )
        elif role == 'industry':
            if Industry.objects.exists():
                raise serializers.ValidationError(
                    {
                        'role': (
                            'A central Industry account already exists. '
                            'IEMS supports only one Industry.'
                        )
                    }
                )
            industry_id = attrs.get('industry_id', '').strip()
            if not industry_id:
                raise serializers.ValidationError(
                    {'industry_id': 'Industry ID is required'}
                )
            if Industry.objects.filter(industry_id=industry_id).exists():
                raise serializers.ValidationError(
                    {'industry_id': 'Industry ID already registered'}
                )
            attrs['industry_id'] = industry_id

        return attrs

    def create(self, validated_data):
        # Create the auth User and role profile together so neither exists alone.
        with transaction.atomic():
            user = User.objects.create_user(
                username=validated_data['email'],
                email=validated_data['email'],
                password=validated_data['password'],
                first_name=validated_data['name'],
            )

            if validated_data['role'] == 'customer':
                Customer.objects.create(
                    user=user,
                    industry=get_central_industry(),
                    age=validated_data['age'],
                )
            else:
                from apps.producer_panel.models import Producer

                industry = Industry.objects.create(
                    user=user,
                    industry_id=validated_data['industry_id'],
                )
                Producer.objects.get_or_create(
                    industry=industry,
                    defaults={'name': validated_data['name']},
                )

        return user


class LoginSerializer(serializers.Serializer):
    """Validates login credentials."""

    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate_email(self, value):
        return value.strip().lower()
