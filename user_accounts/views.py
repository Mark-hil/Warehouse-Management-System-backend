from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db import models
from .models import User, Permission, Notification
from .serializers import UserSerializer, PermissionSerializer, NotificationSerializer
from .permissions import HasRolePermission, HasPermission
from rest_framework.exceptions import PermissionDenied, ValidationError
from django.contrib.auth.hashers import make_password

class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_permissions(self):
        """
        Instantiates and returns the list of permissions that this view requires.
        """
        if self.action == 'create':
            # Only admin can create users
            return [HasRolePermission(['admin'])]
        elif self.action in ['update', 'partial_update', 'destroy']:
            # Only admin can update/delete users
            return [HasRolePermission(['admin'])]
        elif self.action == 'me':
            # Any authenticated user can access their own profile
            return [permissions.IsAuthenticated()]
        return [permission() for permission in self.permission_classes]
    
    def get_queryset(self):
        """
        Filter the queryset based on the user's role and permissions.
        """
        user = self.request.user
        queryset = super().get_queryset()
        
        # Admin can see all users
        if user.is_admin or user.is_superuser:
            return queryset
            
        # Warehouse managers can see users in their assigned warehouse
        if user.is_warehouse_manager and user.assigned_warehouse:
            return queryset.filter(assigned_warehouse=user.assigned_warehouse)
            
        # Team leads can see users in their assigned warehouse
        if user.is_team_lead and user.assigned_warehouse:
            return queryset.filter(
                assigned_warehouse=user.assigned_warehouse,
                role__in=[User.Roles.TEAM_LEAD, User.Roles.APPROVER]
            )
            
        # Approvers can see users in their assigned warehouse
        if user.is_approver:
            return queryset.filter(assigned_branch=user.assigned_branch)
            
        # Default: users can only see themselves
        return queryset.filter(id=user.id)
        
    def create(self, request, *args, **kwargs):
        """
        Create a new user with the provided data.
        Only admins can create users.
        """
        # Ensure the user has permission to create users
        if not request.user.is_admin:
            return Response(
                {'error': 'You do not have permission to create users'},
                status=status.HTTP_403_FORBIDDEN
            )
            
        # The password will be handled by the serializer
        return super().create(request, *args, **kwargs)
        
    def update(self, request, *args, **kwargs):
        """
        Update a user's information.
        Only admins can update users.
        """
        # Ensure the user has permission to update users
        if not request.user.is_admin and request.user.id != int(kwargs.get('pk')):
            return Response(
                {'error': 'You can only update your own profile'},
                status=status.HTTP_403_FORBIDDEN
            )
            
        # Password will be handled by the serializer
        return super().update(request, *args, **kwargs)

    @action(detail=False, methods=['get'], url_path='me')
    def me(self, request):
        serializer = self.get_serializer(request.user)
        return Response(serializer.data)

    @action(detail=False, methods=['get'], url_path='dashboard-stats')
    def dashboard_stats(self, request):

        total_users = User.objects.count()
        active_users = User.objects.filter(is_active=True).count()
        staff_users = User.objects.filter(is_staff=True).count()

        # Get user activity data for the last 7 days
        from datetime import datetime, timedelta
        from django.utils import timezone
        from django.db.models import Count

        today = timezone.now().date()
        last_week = today - timedelta(days=7)
        
        # Get daily active users
        daily_activity = User.objects.filter(
            created_at__date__gte=last_week
        ).annotate(
            day=models.functions.TruncDate('created_at')
        ).values('day').annotate(
            active=Count('id', filter=models.Q(is_active=True))
        ).order_by('day')

        # Initialize activity data for all days
        activity_by_day = {}
        for i in range(8):
            day = last_week + timedelta(days=i)
            day_str = day.strftime('%Y-%m-%d')
            activity_by_day[day_str] = {
                'day': day_str,
                'active': 0,
                'new': 0,
                'inactive': 0
            }

        # Fill in actual values
        for entry in daily_activity:
            day_str = entry['day'].strftime('%Y-%m-%d')
            if day_str in activity_by_day:
                activity_by_day[day_str]['active'] = entry['active']

        # Get new users per day
        new_users = User.objects.filter(
            created_at__date__gte=last_week
        ).annotate(
            day=models.functions.TruncDate('created_at')
        ).values('day').annotate(
            new=Count('id')
        ).order_by('day')

        for entry in new_users:
            day_str = entry['day'].strftime('%Y-%m-%d')
            if day_str in activity_by_day:
                activity_by_day[day_str]['new'] = entry['new']

        # Calculate inactive users
        for day_data in activity_by_day.values():
            day_data['inactive'] = total_users - day_data['active']

        return Response({
            'total_users': total_users,
            'active_users': active_users,
            'staff_users': staff_users,
            'monthly_stats': [
                {'month': 'Jan', 'users': total_users - 20},
                {'month': 'Feb', 'users': total_users - 15},
                {'month': 'Mar', 'users': total_users - 10},
                {'month': 'Apr', 'users': total_users - 5},
                {'month': 'May', 'users': total_users}
            ],
            'role_distribution': [
                {'role': 'Admin', 'count': staff_users},
                {'role': 'Requester', 'count': total_users - staff_users}
            ],
            'user_activity': list(activity_by_day.values())
        })

class PermissionViewSet(viewsets.ModelViewSet):
    queryset = Permission.objects.all()
    serializer_class = PermissionSerializer
    permission_classes = [permissions.IsAuthenticated]

class NotificationViewSet(viewsets.ModelViewSet):
    queryset = Notification.objects.all()
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user)
