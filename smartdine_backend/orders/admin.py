
from django.contrib import admin
from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 1


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'customer_name',
        'payment_method',
        'total_amount',
        'status',
        'payment_status',
        'created_at',
    )

    list_filter = ('status', 'payment_status', 'payment_method')

    search_fields = ('customer_name',)

    inlines = [OrderItemInline]


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ('item_name', 'quantity', 'price', 'order')
    search_fields = ('item_name',)
