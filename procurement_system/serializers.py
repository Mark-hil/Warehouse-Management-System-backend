from rest_framework import serializers
from django.contrib.auth import get_user_model
from inventory_management.models import Item
from inventory_management.serializers import ItemSerializer
from .models import Supplier, Purchase, PurchaseItem, Procurement, ProcurementItem
from user_accounts.serializers import UserSerializer

User = get_user_model()

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email']

class SupplierSerializer(serializers.ModelSerializer):
    items_supplied = serializers.SerializerMethodField(read_only=True)
    items_supplied_input = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        write_only=True,
        help_text="List of item names supplied by this supplier",
        source='items_supplied'
    )
    
    def get_items_supplied(self, obj):
        return list(obj.items_supplied.values_list('name', flat=True))
    
    class Meta:
        model = Supplier
        fields = '__all__'
        read_only_fields = ('created_at', 'updated_at')
    
    def _get_or_create_items(self, item_names):
        """Get or create items by their names"""
        items = []
        for name in item_names:
            name = name.strip()
            if not name:
                continue
                
            # Try to get existing item or create if it doesn't exist
            item, created = Item.objects.get_or_create(
                name__iexact=name,
                defaults={'name': name, 'unit': 'unit', 'unit_price': 0}
            )
            items.append(item)
            
            if created:
                print(f"Created new item: {name}")
            else:
                print(f"Found existing item: {name}")
                
        return items
    
    def create(self, validated_data):
        print("=== CREATE SUPPLIER ===")
        # Get item names from items_supplied_input (write-only field)
        item_names = validated_data.pop('items_supplied', [])
        print("Validated data:", validated_data)
        print("Item names from request:", item_names)
        
        # Create supplier first
        supplier = Supplier.objects.create(**validated_data)
        
        # Process items
        if item_names:
            items = self._get_or_create_items(item_names)
            if items:
                print(f"Adding {len(items)} items to supplier {supplier.supplier_id}")
                supplier.items_supplied.set(items)
        
        return supplier
    
    def update(self, instance, validated_data):
        print("=== UPDATE SUPPLIER ===")
        print("Instance before update:", {f.name: getattr(instance, f.name) for f in instance._meta.fields})
        print("Current items:", list(instance.items_supplied.values_list('name', flat=True)))
        
        # Get item names from items_supplied_input (write-only field)
        item_names = validated_data.pop('items_supplied', None)
        print("Validated data:", validated_data)
        
        # Update other fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        
        # Update many-to-many relationship if item_names is provided
        if item_names is not None:
            items = self._get_or_create_items(item_names)
            print(f"Updating {len(items)} items for supplier {instance.supplier_id}")
            instance.items_supplied.set(items)
            print("Items after update:", list(instance.items_supplied.values_list('name', flat=True)))
        
        instance.save()
        return instance

class PurchaseItemSerializer(serializers.ModelSerializer):
    item_details = ItemSerializer(source='item', read_only=True)

    class Meta:
        model = PurchaseItem
        fields = ['purchase_item_id', 'purchase', 'item', 'item_details', 'quantity']

class ProcurementItemSerializer(serializers.ModelSerializer):
    item_details = ItemSerializer(source='item', read_only=True)

    class Meta:
        model = ProcurementItem
        fields = ['procurement_item_id', 'procurement', 'item', 'item_details', 'requested_quantity']

class PurchaseSerializer(serializers.ModelSerializer):
    items = PurchaseItemSerializer(many=True, read_only=True)
    supplier_details = SupplierSerializer(source='supplier', read_only=True)
    created_by_details = UserSerializer(source='created_by', read_only=True)
    approved_by_details = UserSerializer(source='approved_by', read_only=True)

    class Meta:
        model = Purchase
        fields = [
            'purchase_id', 'supplier', 'supplier_details', 'purchase_date',
            'expected_delivery_date', 'status', 'total_amount', 'notes',
            'created_by', 'created_by_details', 'approved_by', 'approved_by_details',
            'created_at', 'updated_at', 'items'
        ]

class ProcurementSerializer(serializers.ModelSerializer):
    items = ProcurementItemSerializer(many=True, read_only=True)
    requested_by_details = UserSerializer(source='requested_by', read_only=True)
    approved_by_details = UserSerializer(source='approved_by', read_only=True)

    class Meta:
        model = Procurement
        fields = ['procurement_id', 'request_date', 'required_by', 'description', 'status', 
                'requested_by', 'requested_by_details', 
                'approved_by', 'approved_by_details', 'items']
