from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db.models import Count, Sum, Avg, F, Q, DurationField
from django.db.models.functions import ExtractDay, TruncDate
from django.db.models.expressions import ExpressionWrapper
from django.utils import timezone
from datetime import timedelta
from procurement_system.models import Purchase, Supplier, PurchaseItem
from .models import ReportItem, MaintenanceHistory
from .serializers import ReportItemSerializer, MaintenanceHistorySerializer

class ReportItemViewSet(viewsets.ModelViewSet):
    queryset = ReportItem.objects.all()
    serializer_class = ReportItemSerializer
    permission_classes = [permissions.IsAuthenticated]

class MaintenanceHistoryViewSet(viewsets.ModelViewSet):
    queryset = MaintenanceHistory.objects.all()
    serializer_class = MaintenanceHistorySerializer
    permission_classes = [permissions.IsAuthenticated]


class ProcurementReportView(viewsets.ViewSet):
    permission_classes = [permissions.IsAuthenticated]

    def get_date_range(self, time_range):
        today = timezone.now().date()
        if time_range == 'today':
            return today, today
        elif time_range == 'yesterday':
            yesterday = today - timedelta(days=1)
            return yesterday, yesterday
        elif time_range == 'last_7_days':
            return today - timedelta(days=7), today
        elif time_range == 'last_30_days':
            return today - timedelta(days=30), today
        elif time_range == 'this_month':
            return today.replace(day=1), today
        elif time_range == 'last_month':
            first_day_this_month = today.replace(day=1)
            last_day_last_month = first_day_this_month - timedelta(days=1)
            first_day_last_month = last_day_last_month.replace(day=1)
            return first_day_last_month, last_day_last_month
        elif time_range == 'this_year':
            return today.replace(month=1, day=1), today
        elif time_range == 'last_year':
            return (
                today.replace(year=today.year-1, month=1, day=1),
                today.replace(year=today.year-1, month=12, day=31)
            )
        else:  # all_time
            return None, None

    @action(detail=False, methods=['get'])
    def metrics(self, request):
        time_range = request.query_params.get('range', 'last_30_days')
        start_date, end_date = self.get_date_range(time_range)
        
        # Base queryset with date filtering if applicable
        purchase_qs = Purchase.objects.all()
        if start_date and end_date:
            purchase_qs = purchase_qs.filter(purchase_date__range=[start_date, end_date])
        
        # Calculate metrics
        total_orders = purchase_qs.count()
        total_spent = purchase_qs.aggregate(total=Sum('total_amount'))['total'] or 0
        
        # Calculate average days to delivery (using created_at as order date and expected_delivery_date)
        avg_delivery_days = 0
        delivery_days = purchase_qs.filter(
            created_at__isnull=False,
            expected_delivery_date__isnull=False
        ).annotate(
            delivery_days=ExpressionWrapper(
                F('expected_delivery_date') - TruncDate('created_at'),
                output_field=DurationField()
            )
        ).aggregate(
            avg_days=Avg('delivery_days')
        )['avg_days']
        
        if delivery_days:
            avg_delivery_days = delivery_days.days
        
        # Count orders by status
        orders_by_status = purchase_qs.values('status').annotate(
            count=Count('purchase_id')
        ).order_by('-count')
        
        # Calculate spending trend (last 7 days)
        spending_trend = purchase_qs.filter(
            purchase_date__gte=timezone.now().date() - timedelta(days=7)
        ).values('purchase_date').annotate(
            amount=Sum('total_amount')
        ).order_by('purchase_date')
        
        # Get top suppliers with their purchase counts and total spent
        top_suppliers = []
        for supplier in Supplier.objects.all():
            supplier_purchases = supplier.purchases.all()
            if start_date and end_date:
                supplier_purchases = supplier_purchases.filter(
                    purchase_date__range=[start_date, end_date]
                )
            
            order_count = supplier_purchases.count()
            if order_count > 0:
                total_spent = supplier_purchases.aggregate(
                    total=Sum('total_amount')
                )['total'] or 0
                
                top_suppliers.append({
                    'id': str(supplier.supplier_id),
                    'name': supplier.supplier_name,
                    'orders_count': order_count,
                    'total_spent': float(total_spent)
                })
        
        # Sort by total spent in descending order and take top 5
        top_suppliers = sorted(
            top_suppliers, 
            key=lambda x: x['total_spent'], 
            reverse=True
        )[:5]
        
        data = {
            'total_orders': total_orders,
            'total_spent': float(total_spent),
            'average_lead_time_days': avg_delivery_days,
            'pending_orders': purchase_qs.filter(status='pending').count(),
            'orders_by_status': list(orders_by_status),
            'spending_trend': [
                {'date': item['purchase_date'].strftime('%Y-%m-%d'), 'amount': float(item['amount'] or 0)}
                for item in spending_trend
            ],
            'top_suppliers': top_suppliers
        }
        
        return Response(data)
