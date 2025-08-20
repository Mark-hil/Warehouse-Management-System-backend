import random
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from inventory_management.models import Warehouse, Category, Item, Inventory
from user_accounts.models import Permission

User = get_user_model()

class Command(BaseCommand):
    help = 'Creates test data for warehouse management system'

    def handle(self, *args, **options):
        self.stdout.write('Creating test data...')
        
        # Create warehouses
        warehouse1 = Warehouse.objects.create(
            warehouse_name='Main Warehouse',
            location='New York',
            capacity=1000
        )
        
        warehouse2 = Warehouse.objects.create(
            warehouse_name='West Coast Warehouse',
            location='Los Angeles',
            capacity=800
        )
        
        self.stdout.write(f'Created warehouses: {warehouse1.warehouse_name}, {warehouse2.warehouse_name}')
        
        # Create categories
        categories = []
        for name in ['Electronics', 'Clothing', 'Furniture', 'Food', 'Office Supplies']:
            category = Category.objects.create(
                name=name,
                description=f'Test {name} category'
            )
            categories.append(category)
            
        self.stdout.write(f'Created {len(categories)} categories')
        
        # Create items
        items = []
        for i in range(1, 11):
            item = Item.objects.create(
                name=f'Test Item {i}',
                description=f'Description for test item {i}',
                unit='pcs',
                unit_price=9.99 * i,
                category=random.choice(categories)
            )
            items.append(item)
            
        self.stdout.write(f'Created {len(items)} items')
        
        # Create inventory for warehouses
        for warehouse in [warehouse1, warehouse2]:
            for item in items:
                Inventory.objects.create(
                    item=item,
                    warehouse=warehouse,
                    available_quantity=random.randint(10, 100),
                    minimum_quantity=5
                )
        
        self.stdout.write('Created inventory for all warehouses')
        
        # Create admin user
        admin = User.objects.create_superuser(
            username='admin3',
            email='admin3@example.com',
            password='admin123',
            role=User.Roles.ADMIN,
            assigned_warehouse=warehouse1
        )
        
        # Create warehouse managers
        warehouse1_manager = User.objects.create_user(
            username='warehouse1_manager',
            email='manager1@example.com',
            password='manager123',
            role=User.Roles.WAREHOUSE_MANAGER,
            assigned_warehouse=warehouse1,
            is_staff=True
        )
        
        warehouse2_manager = User.objects.create_user(
            username='warehouse2_manager',
            email='manager2@example.com',
            password='manager123',
            role=User.Roles.WAREHOUSE_MANAGER,
            assigned_warehouse=warehouse2,
            is_staff=True
        )
        
        # Create team leads
        for i, warehouse in enumerate([warehouse1, warehouse2], 1):
            User.objects.create_user(
                username=f'teamlead{i}',
                email=f'teamlead{i}@example.com',
                password='teamlead123',
                role=User.Roles.TEAM_LEAD,
                assigned_warehouse=warehouse,
                is_staff=True
            )
        
        # Create approvers
        for i, warehouse in enumerate([warehouse1, warehouse2], 1):
            User.objects.create_user(
                username=f'approver{i}',
                email=f'approver{i}@example.com',
                password='approver123',
                role=User.Roles.APPROVER,
                assigned_warehouse=warehouse,
                is_staff=True
            )
        
        # Create regular staff
        for i in range(1, 6):
            User.objects.create_user(
                username=f'staff{i}',
                email=f'staff{i}@example.com',
                password='staff123',
                role=User.Roles.TEAM_LEAD if i % 2 == 0 else User.Roles.APPROVER,
                assigned_warehouse=warehouse1 if i % 2 == 0 else warehouse2,
                is_staff=True
            )
        
        self.stdout.write(self.style.SUCCESS('Successfully created test data!'))
        self.stdout.write('\nTest users created:')
        self.stdout.write('- Admin: username=admin, password=admin123')
        self.stdout.write('- Warehouse 1 Manager: username=warehouse1_manager, password=manager123')
        self.stdout.write('- Warehouse 2 Manager: username=warehouse2_manager, password=manager123')
        self.stdout.write('- Team Leads: teamlead1, teamlead2 (password: teamlead123)')
        self.stdout.write('- Approvers: approver1, approver2 (password: approver123)')
        self.stdout.write('- Staff users: staff1-staff5 (password: staff123)')
