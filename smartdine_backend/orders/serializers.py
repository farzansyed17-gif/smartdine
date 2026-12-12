
from rest_framework import serializers
from .models import (
    Order,
    OrderItem,
    Restaurant,
    MenuCategory,
    MenuItem
)


class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = ['item_name', 'quantity', 'price']


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True)
    restaurant = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = Order
        fields = [
            'id',
            'restaurant',
            'customer_name',
            'payment_method',
            'total_amount',
            'status',
            'payment_status',
            'created_at',
            'items',
        ]

    def create(self, validated_data):
        items_data = validated_data.pop('items')
        order = Order.objects.create(**validated_data)

        for item_data in items_data:
            OrderItem.objects.create(order=order, **item_data)

        return order


class RestaurantSerializer(serializers.ModelSerializer):
    class Meta:
        model = Restaurant
        fields = [
            'id',
            'restaurant_name',
            'owner_name',
            'phone_number',
            'address',
            'description',
            'logo',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']


class MenuCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = MenuCategory
        fields = ['id', 'name', 'description', 'created_at']
        read_only_fields = ['id', 'created_at']


class MenuItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = MenuItem
        fields = [
            'id',
            'category',
            'name',
            'description',
            'price',
            'image',
            'is_available',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']
