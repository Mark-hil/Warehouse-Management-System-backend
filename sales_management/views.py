from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db.models import Sum, Count
from django.utils import timezone
from .models import Customer, Sale, SaleItem, Payment, PriceHistory, Report
from .serializers import (
    CustomerSerializer, SaleSerializer, SaleItemSerializer,
    PaymentSerializer, PriceHistorySerializer, ReportSerializer
)

class CustomerViewSet(viewsets.ModelViewSet):
    queryset = Customer.objects.all()
    serializer_class = CustomerSerializer
    permission_classes = [permissions.IsAuthenticated]

    @action(detail=True, methods=['get'])
    def purchase_history(self, request, pk=None):
        customer = self.get_object()
        sales = Sale.objects.filter(customer=customer)
        serializer = SaleSerializer(sales, many=True)
        return Response(serializer.data)

class SaleViewSet(viewsets.ModelViewSet):
    queryset = Sale.objects.all()
    serializer_class = SaleSerializer
    permission_classes = [permissions.IsAuthenticated]

    @action(detail=False, methods=['get'])
    def sales_summary(self, request):
        today = timezone.now().date()
        sales_data = Sale.objects.filter(sale_date=today).aggregate(
            total_sales=Sum('total_amount'),
            total_orders=Count('sale_id')
        )
        return Response(sales_data)

    @action(detail=True, methods=['get'])
    def sale_items(self, request, pk=None):
        sale = self.get_object()
        items = SaleItem.objects.filter(sale=sale)
        serializer = SaleItemSerializer(items, many=True)
        return Response(serializer.data)

class PaymentViewSet(viewsets.ModelViewSet):
    queryset = Payment.objects.all()
    serializer_class = PaymentSerializer
    permission_classes = [permissions.IsAuthenticated]

    @action(detail=True, methods=['post'])
    def refund(self, request, pk=None):
        """
        Process a refund for a payment.
        """
        import logging
        logger = logging.getLogger(__name__)
        
        try:
            logger.info("=" * 80)
            logger.info(f"[REFUND] Starting refund process for payment ID: {pk}")
            logger.info(f"[REFUND] Request data: {request.data}")
            logger.info(f"[REFUND] Request user: {request.user} (ID: {request.user.id if request.user.is_authenticated else 'not authenticated'})")
            
            # Get the payment object with related fields
            payment = Payment.objects.select_related('sale').get(pk=pk)
            logger.info(f"[REFUND] Found payment - ID: {payment.payment_id}, Status: {payment.status}, "
                       f"Amount: {payment.amount}, Sale ID: {payment.sale_id if payment.sale else 'None'}")
            
            # Check if payment is already refunded
            if payment.status == 'REFUNDED':
                error_msg = f'Payment {payment.payment_id} has already been refunded.'
                logger.warning(f"[REFUND] {error_msg}")
                return Response(
                    {'detail': error_msg},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Get the refund amount (default to full amount if not specified)
            refund_amount = request.data.get('amount')
            if refund_amount is None:
                refund_amount = str(payment.amount)
                logger.info(f"[REFUND] No amount specified, using full amount: {refund_amount}")
            
            try:
                # Convert to float, handling both comma and dot decimal separators
                refund_amount = float(str(refund_amount).replace(',', '.'))
                payment_amount = float(payment.amount)
                logger.info(f"[REFUND] Processed refund amount: {refund_amount}")
                
                # Define a small epsilon for floating point comparison
                EPSILON = 0.01
                
                if refund_amount <= 0:
                    error_msg = f'Refund amount must be greater than 0. Got: {refund_amount}'
                    logger.error(f"[REFUND] {error_msg}")
                    raise ValueError(error_msg)
                    
                # Use math.isclose for floating point comparison with tolerance
                if refund_amount > (payment_amount + EPSILON):
                    error_msg = f'Refund amount ({refund_amount}) cannot exceed original payment amount ({payment_amount})'
                    logger.error(f"[REFUND] {error_msg}")
                    raise ValueError(error_msg)
                    
            except (ValueError, TypeError) as e:
                error_msg = f'Invalid refund amount: {str(e)}. Please provide a valid number.'
                logger.error(f"[REFUND] {error_msg}")
                return Response(
                    {'detail': error_msg},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            logger.info(f"[REFUND] Creating refund record for payment {payment.payment_id}")
            
            # Update the existing payment record for the refund
            try:
                # Store the original payment details in transaction_details
                payment.transaction_details = {
                    **payment.transaction_details,
                    'refund_details': {
                        'refund_amount': float(refund_amount),
                        'refund_reason': request.data.get('reason', 'Refund requested'),
                        'processed_by': request.user.id if request.user.is_authenticated else None,
                        'processed_at': timezone.now().isoformat(),
                        'original_payment_amount': float(payment.amount)
                    },
                    'refunded': True,
                    'refunded_at': timezone.now().isoformat()
                }
                
                # Update payment status to REFUNDED
                payment.status = 'REFUNDED'
                payment.save(update_fields=['status', 'transaction_details'])
                
                logger.info(f"[REFUND] Updated payment {payment.payment_id} with refund details")
                
                # Update sale status
                logger.info(f"[REFUND] Updating sale status for sale {payment.sale_id}")
                self._update_sale_status(payment.sale)
                
                # Return the updated payment details
                serializer = self.get_serializer(payment)
                logger.info(f"[REFUND] Refund completed successfully - Payment ID: {payment.payment_id}")
                logger.info("=" * 80)
                return Response(serializer.data, status=status.HTTP_200_OK)
                
            except Exception as e:
                logger.error(f"[REFUND] Error creating refund record: {str(e)}", exc_info=True)
                raise
            
        except Payment.DoesNotExist:
            return Response(
                {'detail': 'Payment not found.'},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response(
                {'detail': str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    def _update_sale_status(self, sale):
        """
        Update the sale status based on payment statuses.
        """
        payments = sale.payment_set.all()
        total_paid = sum(p.amount for p in payments if p.status == 'COMPLETED' and p.amount > 0)
        total_refunded = abs(sum(p.amount for p in payments if p.status == 'COMPLETED' and p.amount < 0))
        
        if total_paid <= 0:
            sale.status = 'UNPAID'
        elif total_paid >= sale.total_amount and total_refunded == 0:
            sale.status = 'PAID'
        elif total_refunded >= total_paid:
            sale.status = 'REFUNDED'
        else:
            sale.status = 'PARTIALLY_REFUNDED'
        
        sale.updated_at = timezone.now()
        sale.save(update_fields=['status', 'updated_at'])

    @action(detail=False, methods=['get'])
    def payment_summary(self, request):
        today = timezone.now().date()
        payment_data = Payment.objects.filter(
            payment_date__date=today
        ).values('payment_method').annotate(
            total_amount=Sum('amount'),
            count=Count('payment_id')
        )
        return Response(payment_data)

class PriceHistoryViewSet(viewsets.ModelViewSet):
    queryset = PriceHistory.objects.all()
    serializer_class = PriceHistorySerializer
    permission_classes = [permissions.IsAuthenticated]

    @action(detail=False, methods=['get'])
    def current_prices(self, request):
        today = timezone.now().date()
        current_prices = PriceHistory.objects.filter(
            effective_from__lte=today,
            effective_to__isnull=True
        )
        serializer = self.get_serializer(current_prices, many=True)
        return Response(serializer.data)

class ReportViewSet(viewsets.ModelViewSet):
    queryset = Report.objects.all()
    serializer_class = ReportSerializer
    permission_classes = [permissions.IsAuthenticated]

    @action(detail=False, methods=['post'])
    def generate_report(self, request):
        report_type = request.data.get('report_type')
        parameters = request.data.get('parameters', {})
        
        # Create a new report instance
        report = Report.objects.create(
            report_type=report_type,
            generated_by=request.user,
            parameters=parameters,
            result_data={},  # Will be updated after processing
            name=f"{report_type} Report - {timezone.now().strftime('%Y-%m-%d %H:%M')}"
        )
        
        # Process report based on type
        if report_type == 'SALES':
            result_data = self._process_sales_report(parameters)
        elif report_type == 'INVENTORY':
            result_data = self._process_inventory_report(parameters)
        else:
            return Response(
                {'error': 'Invalid report type'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Update report with results
        report.result_data = result_data
        report.save()
        
        serializer = self.get_serializer(report)
        return Response(serializer.data)

    def _process_sales_report(self, parameters):
        # Implement sales report logic
        start_date = parameters.get('start_date')
        end_date = parameters.get('end_date')
        
        sales_data = Sale.objects.filter(
            sale_date__range=[start_date, end_date]
        ).aggregate(
            total_sales=Sum('total_amount'),
            total_orders=Count('sale_id')
        )
        
        return sales_data

    def _process_inventory_report(self, parameters):
        # Implement inventory report logic
        from inventory_management.models import Inventory
        
        warehouse_id = parameters.get('warehouse_id')
        category_id = parameters.get('category_id')
        
        query = Inventory.objects.all()
        if warehouse_id:
            query = query.filter(warehouse_id=warehouse_id)
            
        inventory_data = query.aggregate(
            total_items=Count('inventory_id'),
            total_quantity=Sum('available_quantity')
        )
        
        return inventory_data
