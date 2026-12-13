from django.contrib.auth import get_user_model, authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework import status

from rest_framework_simplejwt.tokens import RefreshToken

from .models import Customer, Industry

User = get_user_model()


@api_view(['POST'])
@permission_classes([AllowAny])
def register(request):

    name = request.data.get('name')
    email = request.data.get('email')
    password = request.data.get('password')
    role = request.data.get('role')

    if not name or not email or not password or not role:
        return Response(
            {'error': 'All required fields must be provided'},
            status=status.HTTP_400_BAD_REQUEST
        )

    if role not in ['customer', 'industry']:
        return Response(
            {'error': 'Invalid role'},
            status=status.HTTP_400_BAD_REQUEST
        )

    if User.objects.filter(email=email).exists():
        return Response(
            {'error': 'Email already registered'},
            status=status.HTTP_400_BAD_REQUEST
        )

    try:
        validate_password(password)
    except ValidationError as e:
        return Response(
            {'error': e.messages},
            status=status.HTTP_400_BAD_REQUEST
        )

    try:
        with transaction.atomic():

            user = User.objects.create_user(
                username=email,
                email=email,
                password=password,
                first_name=name
            )

            if role == 'customer':
                age = request.data.get('age')

                if age is None:
                    return Response(
                        {'error': 'Age is required for customers'},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                Customer.objects.create(
                    user=user,
                    age=age
                )

            else:
                industry_id = request.data.get('industry_id')

                if not industry_id:
                    return Response(
                        {'error': 'Industry ID is required'},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                Industry.objects.create(
                    user=user,
                    industry_id=industry_id
                )

    except Exception as e:
        return Response(
            {'error': str(e)},
            status=status.HTTP_400_BAD_REQUEST
        )

    return Response(
        {'message': 'Registration successful'},
        status=status.HTTP_201_CREATED
    )


@api_view(['POST'])
@permission_classes([AllowAny])
def login(request):

    email = request.data.get('email')
    password = request.data.get('password')

    if not email or not password:
        return Response(
            {'error': 'Email and password are required'},
            status=status.HTTP_400_BAD_REQUEST
        )

    user_obj = User.objects.filter(email=email).first()

    if user_obj is None:
        return Response(
            {'error': 'Invalid email or password'},
            status=status.HTTP_401_UNAUTHORIZED
        )

    user = authenticate(
        request,
        username=user_obj.username,
        password=password
    )

    if user is None:
        return Response(
            {'error': 'Invalid email or password'},
            status=status.HTTP_401_UNAUTHORIZED
        )

    refresh = RefreshToken.for_user(user)

    if Customer.objects.filter(user=user).exists():
        role = 'customer'
    elif Industry.objects.filter(user=user).exists():
        role = 'industry'
    else:
        role = 'unknown'

    return Response(
        {
            'message': 'Login successful',
            'role': role,
            'user': {
                'id': user.id,
                'name': user.first_name,
                'email': user.email
            },
            'tokens': {
                'refresh': str(refresh),
                'access': str(refresh.access_token)
            }
        },
        status=status.HTTP_200_OK
    )