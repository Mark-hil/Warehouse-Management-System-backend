import logging
from django.db.models.signals import post_save, pre_save, m2m_changed
from django.dispatch import receiver
from django.db import transaction, models
from django.utils import timezone
from .models import Sale, SaleItem, Payment, Customer
from inventory_management.models import Inventory

logger = logging.getLogger(__name__)

@receiver(post_save, sender=SaleItem)
def update_sale_total(sender, instance, created, **kwargs):
    """Update the sale total amount when a sale item is added or modified."""
    if created or instance.pk:
        with transaction.atomic():
            sale = instance.sale
            total = sum(item.total_price for item in sale.saleitem_set.all())
            Sale.objects.filter(pk=sale.pk).update(total_amount=total)

@receiver(pre_save, sender=SaleItem)
def calculate_total_price(sender, instance, **kwargs):
    """Calculate the total price for a sale item before saving."""
    instance.total_price = (instance.unit_price * instance.quantity) - instance.discount

@receiver(post_save, sender=Payment)
def update_sale_status(sender, instance, created, **kwargs):
    """
    Update the sale status when a payment is created or updated.
    Also updates the customer's last_purchase_date and total_spent.
    """
    sale = instance.sale
    
    # Calculate total paid amount
    total_paid = Payment.objects.filter(sale=sale).aggregate(
        total_paid=models.Sum('amount')
    )['total_paid'] or 0
    
    # Update sale status based on payment amount
    if total_paid >= sale.total_amount:
        sale.status = 'paid'
    elif total_paid > 0:
        sale.status = 'partially_paid'
    else:
        sale.status = 'pending'
    
    # Update sale timestamps
    if created:
        sale.updated_at = timezone.now()
    
    # Save the sale
    sale.save(update_fields=['status', 'updated_at'])
    
    # Update customer's last purchase date if the field exists
    if created and sale.customer_id:
        try:
            customer = Customer.objects.get(customer_id=sale.customer_id)
            
            # Only update if the field exists on the model
            if hasattr(customer, 'last_purchase_date'):
                customer.last_purchase_date = timezone.now()
                
            # Only update total_spent if the field exists on the model
            if hasattr(customer, 'total_spent'):
                total_spent = Sale.objects.filter(
                    customer=customer,
                    status='paid'
                ).aggregate(
                    total=models.Sum('total_amount')
                )['total'] or 0
                
                customer.total_spent = total_spent
                
            # Only save if we have fields to update
            update_fields = []
            if hasattr(customer, 'last_purchase_date'):
                update_fields.append('last_purchase_date')
            if hasattr(customer, 'total_spent'):
                update_fields.append('total_spent')
                
            if update_fields:
                customer.save(update_fields=update_fields)
                
        except Customer.DoesNotExist:
            pass  # Handle case where customer was deleted
        except Exception as e:
            logger.warning(f"Error updating customer data: {str(e)}")

@receiver(post_save, sender=SaleItem)
def update_inventory(sender, instance, created, **kwargs):
    """Update inventory quantities when a sale is made."""
    if created:
        with transaction.atomic():
            inventory = Inventory.objects.select_for_update().get(item=instance.item)
            if inventory.available_quantity >= instance.quantity:
                inventory.available_quantity -= instance.quantity
                inventory.save()
            else:
                raise ValueError("Insufficient inventory quantity")

@receiver(post_save, sender=Payment)
def update_sale_status(sender, instance, created, **kwargs):
    """Update sale status when payment is received."""
    if created or instance.status == 'COMPLETED':
        with transaction.atomic():
            sale = instance.sale
            total_paid = sum(
                payment.amount 
                for payment in Payment.objects.filter(
                    sale=sale, 
                    status='COMPLETED'
                )
            )
            
            if total_paid >= sale.total_amount:
                sale.status = 'PAID'
            elif total_paid > 0:
                sale.status = 'PARTIALLY_PAID'
            else:
                sale.status = 'UNPAID'
            
            sale.save()
