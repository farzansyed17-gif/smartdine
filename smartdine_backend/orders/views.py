
from rest_framework.decorators import api_view, parser_classes
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser

from .models import Order, Restaurant, MenuCategory, MenuItem
from .serializers import (
    OrderSerializer,
    RestaurantSerializer,
    MenuCategorySerializer,
    MenuItemSerializer
)


# ORDER MANAGEMENT

@api_view(['GET', 'POST'])
def order_list(request):

    # OWNER: View restaurant orders
    if request.method == 'GET':

        if not request.user.is_authenticated or not request.user.is_staff:
            return Response(
                {"error": "Owner login required"},
                status=401
            )

        restaurant = Restaurant.objects.filter(
            owner=request.user
        ).first()

        if restaurant is None:
            return Response(
                {"error": "Restaurant profile not found"},
                status=404
            )

        orders = Order.objects.filter(
            restaurant=restaurant
        ).order_by('-created_at')

        return Response(
            OrderSerializer(orders, many=True).data
        )

    # CUSTOMER: Place order
    restaurant_id = request.data.get('restaurant_id')

    if not restaurant_id:
        return Response(
            {"error": "Restaurant ID is required"},
            status=400
        )

    restaurant = Restaurant.objects.filter(
        id=restaurant_id
    ).first()

    if restaurant is None:
        return Response(
            {"error": "Restaurant not found"},
            status=404
        )

    serializer = OrderSerializer(data=request.data)

    if serializer.is_valid():
        serializer.save(restaurant=restaurant)

        return Response(
            serializer.data,
            status=201
        )

    return Response(
        serializer.errors,
        status=400
    )


# UPDATE ORDER STATUS

@api_view(['PATCH'])
def update_order(request, order_id):

    if not request.user.is_authenticated or not request.user.is_staff:
        return Response(
            {"error": "Owner login required"},
            status=401
        )

    restaurant = Restaurant.objects.filter(
        owner=request.user
    ).first()

    if restaurant is None:
        return Response(
            {"error": "Restaurant profile not found"},
            status=404
        )

    try:
        order = Order.objects.get(
            id=order_id,
            restaurant=restaurant
        )
    except Order.DoesNotExist:
        return Response(
            {"error": "Order not found"},
            status=404
        )

    new_status = request.data.get('status')
    new_payment_status = request.data.get('payment_status')

    if new_status is not None:
        if new_status not in [
            'Pending',
            'Preparing',
            'Ready',
            'Completed'
        ]:
            return Response(
                {"error": "Invalid order status"},
                status=400
            )

        order.status = new_status

    if new_payment_status is not None:
        if new_payment_status not in ['Unpaid', 'Paid']:
            return Response(
                {"error": "Invalid payment status"},
                status=400
            )

        order.payment_status = new_payment_status

    order.save()

    return Response(OrderSerializer(order).data)


# RESTAURANT PROFILE

@api_view(['GET', 'POST', 'PATCH'])
@parser_classes([MultiPartParser, FormParser, JSONParser])
def restaurant_profile(request):

    if not request.user.is_authenticated or not request.user.is_staff:
        return Response(
            {"error": "Owner login required"},
            status=401
        )

    restaurant = Restaurant.objects.filter(
        owner=request.user
    ).first()

    if request.method == 'GET':

        if restaurant is None:
            return Response(
                {"error": "Restaurant profile not found"},
                status=404
            )

        return Response(
            RestaurantSerializer(restaurant).data
        )

    if request.method == 'POST':

        if restaurant is not None:
            return Response(
                {"error": "Profile already exists. Use PATCH."},
                status=400
            )

        serializer = RestaurantSerializer(
            data=request.data
        )

        if serializer.is_valid():
            serializer.save(owner=request.user)

            return Response(
                serializer.data,
                status=201
            )

        return Response(
            serializer.errors,
            status=400
        )

    if restaurant is None:
        return Response(
            {"error": "Create restaurant profile first"},
            status=404
        )

    serializer = RestaurantSerializer(
        restaurant,
        data=request.data,
        partial=True
    )

    if serializer.is_valid():
        serializer.save()

        return Response(
            serializer.data
        )

    return Response(
        serializer.errors,
        status=400
    )


# MENU CATEGORY MANAGEMENT

@api_view(['GET', 'POST'])
def category_list(request):

    if not request.user.is_authenticated or not request.user.is_staff:
        return Response(
            {"error": "Owner login required"},
            status=401
        )

    restaurant = Restaurant.objects.filter(
        owner=request.user
    ).first()

    if restaurant is None:
        return Response(
            {"error": "Create restaurant profile first"},
            status=404
        )

    if request.method == 'GET':

        categories = MenuCategory.objects.filter(
            restaurant=restaurant
        )

        return Response(
            MenuCategorySerializer(
                categories,
                many=True
            ).data
        )

    serializer = MenuCategorySerializer(
        data=request.data
    )

    if serializer.is_valid():
        serializer.save(restaurant=restaurant)

        return Response(
            serializer.data,
            status=201
        )

    return Response(
        serializer.errors,
        status=400
    )


# MENU ITEM MANAGEMENT

@api_view(['GET', 'POST'])
@parser_classes([MultiPartParser, FormParser, JSONParser])
def menu_item_list(request):

    if not request.user.is_authenticated or not request.user.is_staff:
        return Response(
            {"error": "Owner login required"},
            status=401
        )

    restaurant = Restaurant.objects.filter(
        owner=request.user
    ).first()

    if restaurant is None:
        return Response(
            {"error": "Create restaurant profile first"},
            status=404
        )

    if request.method == 'GET':

        items = MenuItem.objects.filter(
            restaurant=restaurant
        )

        return Response(
            MenuItemSerializer(items, many=True).data
        )

    serializer = MenuItemSerializer(
        data=request.data
    )

    if serializer.is_valid():

        category = serializer.validated_data.get('category')

        if category and category.restaurant_id != restaurant.id:
            return Response(
                {"error": "Invalid category"},
                status=400
            )

        serializer.save(restaurant=restaurant)

        return Response(
            serializer.data,
            status=201
        )

    return Response(
        serializer.errors,
        status=400
    )


# UPDATE OR DELETE MENU ITEM

@api_view(['PATCH', 'DELETE'])
@parser_classes([MultiPartParser, FormParser, JSONParser])
def menu_item_detail(request, item_id):

    if not request.user.is_authenticated or not request.user.is_staff:
        return Response(
            {"error": "Owner login required"},
            status=401
        )

    restaurant = Restaurant.objects.filter(
        owner=request.user
    ).first()

    if restaurant is None:
        return Response(
            {"error": "Restaurant profile not found"},
            status=404
        )

    try:
        item = MenuItem.objects.get(
            id=item_id,
            restaurant=restaurant
        )
    except MenuItem.DoesNotExist:
        return Response(
            {"error": "Menu item not found"},
            status=404
        )

    if request.method == 'DELETE':
        item.delete()

        return Response({
            "message": "Menu item deleted successfully"
        })

    serializer = MenuItemSerializer(
        item,
        data=request.data,
        partial=True
    )

    if serializer.is_valid():

        category = serializer.validated_data.get(
            'category',
            item.category
        )

        if category and category.restaurant_id != restaurant.id:
            return Response(
                {"error": "Invalid category"},
                status=400
            )

        serializer.save()

        return Response(
            serializer.data
        )

    return Response(
        serializer.errors,
        status=400
    )


# PUBLIC RESTAURANT MENU

@api_view(['GET'])
def public_menu(request, restaurant_id):

    try:
        restaurant = Restaurant.objects.get(
            id=restaurant_id
        )
    except Restaurant.DoesNotExist:
        return Response(
            {"error": "Restaurant not found"},
            status=404
        )

    categories = MenuCategory.objects.filter(
        restaurant=restaurant
    )

    items = MenuItem.objects.filter(
        restaurant=restaurant,
        is_available=True
    )

    return Response({
        "restaurant": {
            "id": restaurant.id,
            "name": restaurant.restaurant_name,
            "description": restaurant.description,
            "address": restaurant.address
        },
        "categories": MenuCategorySerializer(
            categories,
            many=True
        ).data,
        "items": MenuItemSerializer(
            items,
            many=True
        ).data
    })

from django.http import JsonResponse
from django.views.decorators.http import require_GET
from .models import Order


@require_GET
def track_order(request):
    order_id = request.GET.get("order_id", "").strip()
    customer_name = request.GET.get("customer_name", "").strip()

    if not order_id or not customer_name:
        return JsonResponse(
            {"error": "Order ID and customer name are required."},
            status=400
        )

    try:
        order = Order.objects.get(
            id=order_id,
            customer_name__iexact=customer_name
        )
    except (Order.DoesNotExist, ValueError, TypeError):
        return JsonResponse(
            {"error": "Order not found. Please check your details."},
            status=404
        )

    return JsonResponse({
        "order_id": order.id,
        "customer_name": order.customer_name,
        "status": order.status,
        "payment_status": order.payment_status
    })

from django.http import JsonResponse
from django.views.decorators.http import require_GET
from .models import Order


@require_GET
def track_order(request):
    order_id = request.GET.get("order_id", "").strip()
    customer_name = request.GET.get("customer_name", "").strip()

    if not order_id or not customer_name:
        return JsonResponse(
            {"error": "Order ID and customer name are required."},
            status=400
        )

    try:
        order = Order.objects.get(
            id=order_id,
            customer_name__iexact=customer_name
        )
    except (Order.DoesNotExist, ValueError, TypeError):
        return JsonResponse(
            {"error": "Order not found. Please check your details."},
            status=404
        )

    return JsonResponse({
        "order_id": order.id,
        "customer_name": order.customer_name,
        "status": order.status,
        "payment_status": order.payment_status
    })

from django.http import JsonResponse
from django.views.decorators.http import require_GET
from .models import Order


@require_GET
def track_order(request):
    order_id = request.GET.get("order_id", "").strip()
    customer_name = request.GET.get("customer_name", "").strip()

    if not order_id or not customer_name:
        return JsonResponse(
            {"error": "Order ID and customer name are required."},
            status=400
        )

    try:
        order = Order.objects.get(
            id=order_id,
            customer_name__iexact=customer_name
        )
    except (Order.DoesNotExist, ValueError, TypeError):
        return JsonResponse(
            {"error": "Order not found. Please check your details."},
            status=404
        )

    return JsonResponse({
        "order_id": order.id,
        "customer_name": order.customer_name,
        "status": order.status,
        "payment_status": order.payment_status
    })

from django.http import JsonResponse
from django.views.decorators.http import require_GET
from .models import Order


@require_GET
def track_order(request):
    order_id = request.GET.get("order_id", "").strip()
    customer_name = request.GET.get("customer_name", "").strip()

    if not order_id or not customer_name:
        return JsonResponse(
            {"error": "Order ID and customer name are required."},
            status=400
        )

    try:
        order = Order.objects.get(
            id=order_id,
            customer_name__iexact=customer_name
        )
    except (Order.DoesNotExist, ValueError, TypeError):
        return JsonResponse(
            {"error": "Order not found. Please check your details."},
            status=404
        )

    return JsonResponse({
        "order_id": order.id,
        "customer_name": order.customer_name,
        "status": order.status,
        "payment_status": order.payment_status
    })
