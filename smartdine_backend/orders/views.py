
import logging
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum, Count, Avg
from django.db.models.functions import TruncDate
from django.http import JsonResponse
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_GET

from rest_framework.decorators import api_view, parser_classes
from rest_framework.parsers import (
    MultiPartParser,
    FormParser,
    JSONParser,
)
from rest_framework.response import Response

from .models import (
    Order,
    OrderItem,
    Restaurant,
    MenuCategory,
    MenuItem,
    Review,
)
from .serializers import (
    OrderSerializer,
    RestaurantSerializer,
    MenuCategorySerializer,
    MenuItemSerializer,
)

logger = logging.getLogger(__name__)


# --------------------------------------------------
# HELPER: OWNER RESTAURANT
# --------------------------------------------------

def get_owner_restaurant(request):
    user = request.user

    if (
        not user.is_authenticated
        or not user.is_staff
        or not user.is_active
    ):
        return None

    return Restaurant.objects.filter(owner=user).first()


# --------------------------------------------------
# ORDER MANAGEMENT
# --------------------------------------------------

@api_view(['GET', 'POST'])
def order_list(request):

    if request.method == 'GET':

        restaurant = get_owner_restaurant(request)

        if restaurant is None:
            return Response(
                {"error": "Owner login or restaurant profile required"},
                status=401
            )

        orders = (
            Order.objects
            .filter(restaurant=restaurant)
            .prefetch_related('items')
            .order_by('-created_at')
        )

        return Response(OrderSerializer(orders, many=True).data)

    restaurant_id = request.data.get('restaurant_id')

    customer_name = str(
        request.data.get('customer_name', '')
    ).strip()

    payment_method = request.data.get('payment_method')
    submitted_items = request.data.get('items')

    if not restaurant_id:
        return Response(
            {"error": "Restaurant ID is required"},
            status=400
        )

    if not customer_name or len(customer_name) > 100:
        return Response(
            {"error": "Enter a valid customer name"},
            status=400
        )

    if payment_method not in ['Cash', 'UPI', 'Card']:
        return Response(
            {"error": "Invalid payment method"},
            status=400
        )

    if not isinstance(submitted_items, list) or not submitted_items:
        return Response(
            {"error": "Your cart is empty"},
            status=400
        )

    try:
        restaurant = Restaurant.objects.get(id=restaurant_id)
    except (
        Restaurant.DoesNotExist,
        ValueError,
        TypeError,
    ):
        return Response(
            {"error": "Restaurant not found"},
            status=404
        )

    quantities = {}

    try:
        for submitted_item in submitted_items:

            if not isinstance(submitted_item, dict):
                raise ValueError

            item_id = int(submitted_item.get('menu_item_id'))
            quantity = int(submitted_item.get('quantity'))

            if (
                item_id <= 0
                or quantity <= 0
                or quantity > 50
            ):
                raise ValueError

            quantities[item_id] = (
                quantities.get(item_id, 0) + quantity
            )

            if quantities[item_id] > 50:
                raise ValueError

    except (ValueError, TypeError, AttributeError):
        return Response(
            {"error": "Invalid menu item or quantity"},
            status=400
        )

    menu_items = MenuItem.objects.filter(
        restaurant=restaurant,
        is_available=True,
        id__in=quantities.keys()
    )

    menu_item_map = {
        item.id: item for item in menu_items
    }

    if len(menu_item_map) != len(quantities):
        return Response(
            {"error": "One or more menu items are unavailable"},
            status=400
        )

    calculated_total = Decimal('0.00')
    order_items = []

    for item_id, quantity in quantities.items():

        menu_item = menu_item_map[item_id]
        actual_price = menu_item.price

        calculated_total += actual_price * quantity

        order_items.append(
            OrderItem(
                item_name=menu_item.name,
                quantity=quantity,
                price=actual_price
            )
        )

    try:
        with transaction.atomic():

            order = Order.objects.create(
                restaurant=restaurant,
                customer_name=customer_name,
                payment_method=payment_method,
                total_amount=calculated_total,
                payment_status='Unpaid'
            )

            for item in order_items:
                item.order = order

            OrderItem.objects.bulk_create(order_items)

    except Exception:
        logger.exception("ORDER CREATION FAILED")
        return Response(
            {"error": "Unable to place order. Please try again."},
            status=500
        )

    order.refresh_from_db()

    return Response(
        OrderSerializer(order).data,
        status=201
    )


# --------------------------------------------------
# UPDATE ORDER STATUS AND PAYMENT
# --------------------------------------------------

@api_view(['PATCH'])
def update_order(request, order_id):

    restaurant = get_owner_restaurant(request)

    if restaurant is None:
        return Response(
            {"error": "Owner login required"},
            status=401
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

    allowed_statuses = [
        'Pending',
        'Accepted',
        'Rejected',
        'Preparing',
        'Ready',
        'Completed',
    ]

    if new_status is not None:

        if new_status not in allowed_statuses:
            return Response(
                {"error": "Invalid order status"},
                status=400
            )

        # Allow any valid status update.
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


# --------------------------------------------------
# RESTAURANT PROFILE
# --------------------------------------------------

@api_view(['GET', 'POST', 'PATCH'])
@parser_classes([
    MultiPartParser,
    FormParser,
    JSONParser,
])
def restaurant_profile(request):

    if (
        not request.user.is_authenticated
        or not request.user.is_staff
        or not request.user.is_active
    ):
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

        return Response(RestaurantSerializer(restaurant).data)

    if request.method == 'POST':

        if restaurant is not None:
            return Response(
                {"error": "Profile already exists. Use PATCH."},
                status=400
            )

        serializer = RestaurantSerializer(data=request.data)

        if serializer.is_valid():
            serializer.save(owner=request.user)

            return Response(
                serializer.data,
                status=201
            )

        return Response(serializer.errors, status=400)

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
        return Response(serializer.data)

    return Response(serializer.errors, status=400)


# --------------------------------------------------
# MENU CATEGORY MANAGEMENT
# --------------------------------------------------

@api_view(['GET', 'POST'])
def category_list(request):

    restaurant = get_owner_restaurant(request)

    if restaurant is None:
        return Response(
            {"error": "Owner login or restaurant profile required"},
            status=401
        )

    if request.method == 'GET':

        categories = MenuCategory.objects.filter(
            restaurant=restaurant
        )

        return Response(
            MenuCategorySerializer(categories, many=True).data
        )

    serializer = MenuCategorySerializer(data=request.data)

    if serializer.is_valid():
        serializer.save(restaurant=restaurant)

        return Response(
            serializer.data,
            status=201
        )

    return Response(serializer.errors, status=400)


# --------------------------------------------------
# MENU ITEM MANAGEMENT
# --------------------------------------------------

@api_view(['GET', 'POST'])
@parser_classes([
    MultiPartParser,
    FormParser,
    JSONParser,
])
def menu_item_list(request):

    restaurant = get_owner_restaurant(request)

    if restaurant is None:
        return Response(
            {"error": "Owner login or restaurant profile required"},
            status=401
        )

    if request.method == 'GET':

        items = MenuItem.objects.filter(
            restaurant=restaurant
        )

        return Response(
            MenuItemSerializer(items, many=True).data
        )

    try:
        serializer = MenuItemSerializer(data=request.data)

        if serializer.is_valid():

            category = serializer.validated_data.get('category')

            if (
                category
                and category.restaurant_id != restaurant.id
            ):
                return Response(
                    {"error": "Invalid category"},
                    status=400
                )

            serializer.save(restaurant=restaurant)

            return Response(
                serializer.data,
                status=201
            )

        return Response(serializer.errors, status=400)

    except Exception:
        logger.exception("SMARTDINE MENU ITEM UPLOAD FAILED")

        return Response(
            {"error": "Menu item upload failed. Check backend logs."},
            status=500
        )


# --------------------------------------------------
# UPDATE OR DELETE MENU ITEM
# --------------------------------------------------

@api_view(['PATCH', 'DELETE'])
@parser_classes([
    MultiPartParser,
    FormParser,
    JSONParser,
])
def menu_item_detail(request, item_id):

    restaurant = get_owner_restaurant(request)

    if restaurant is None:
        return Response(
            {"error": "Owner login or restaurant profile required"},
            status=401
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

        if (
            category
            and category.restaurant_id != restaurant.id
        ):
            return Response(
                {"error": "Invalid category"},
                status=400
            )

        serializer.save()

        return Response(serializer.data)

    return Response(serializer.errors, status=400)


# --------------------------------------------------
# PUBLIC RESTAURANT MENU
# --------------------------------------------------

@api_view(['GET'])
def public_menu(request, restaurant_id):

    try:
        restaurant = Restaurant.objects.get(id=restaurant_id)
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
            "address": restaurant.address,
        },
        "categories": MenuCategorySerializer(
            categories,
            many=True
        ).data,
        "items": MenuItemSerializer(
            items,
            many=True
        ).data,
    })


# --------------------------------------------------
# CUSTOMER ORDER TRACKING
# --------------------------------------------------

@require_GET
def track_order(request):

    order_id = request.GET.get('order_id', '').strip()
    customer_name = request.GET.get('customer_name', '').strip()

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

    except (
        Order.DoesNotExist,
        ValueError,
        TypeError,
    ):
        return JsonResponse(
            {"error": "Order not found. Please check your details."},
            status=404
        )

    return JsonResponse({
        "order_id": order.id,
        "customer_name": order.customer_name,
        "status": order.status,
        "payment_status": order.payment_status,
    })


# --------------------------------------------------
# RESTAURANT ANALYTICS
# --------------------------------------------------

@api_view(['GET'])
def restaurant_analytics(request):

    restaurant = get_owner_restaurant(request)

    if restaurant is None:
        return Response(
            {"error": "Owner login or restaurant profile required"},
            status=401
        )

    orders = Order.objects.filter(restaurant=restaurant)

    total_orders = orders.count()

    paid_revenue = orders.filter(
        payment_status='Paid'
    ).aggregate(
        total=Sum('total_amount')
    )['total'] or Decimal('0.00')

    pending_orders = orders.filter(status='Pending').count()
    completed_orders = orders.filter(status='Completed').count()

    popular_items = (
        OrderItem.objects
        .filter(order__restaurant=restaurant)
        .values('item_name')
        .annotate(total_quantity=Sum('quantity'))
        .order_by('-total_quantity')[:5]
    )

    return Response({
        "total_orders": total_orders,
        "total_revenue": str(paid_revenue),
        "pending_orders": pending_orders,
        "completed_orders": completed_orders,
        "popular_items": list(popular_items),
    })


# --------------------------------------------------
# DATE-WISE REVENUE REPORT
# --------------------------------------------------

@api_view(['GET'])
def revenue_report(request):

    restaurant = get_owner_restaurant(request)

    if restaurant is None:
        return Response(
            {"error": "Owner login or restaurant profile required"},
            status=401
        )

    start_date_text = request.query_params.get('start_date')
    end_date_text = request.query_params.get('end_date')

    if not start_date_text or not end_date_text:
        return Response(
            {"error": "Start date and end date are required"},
            status=400
        )

    start_date = parse_date(start_date_text)
    end_date = parse_date(end_date_text)

    if start_date is None or end_date is None:
        return Response(
            {"error": "Invalid date format. Use YYYY-MM-DD"},
            status=400
        )

    if start_date > end_date:
        return Response(
            {"error": "Start date cannot be after end date"},
            status=400
        )

    orders = Order.objects.filter(
        restaurant=restaurant,
        created_at__date__range=(start_date, end_date)
    )

    total_orders = orders.count()

    paid_orders = orders.filter(payment_status='Paid')
    paid_orders_count = paid_orders.count()

    paid_revenue = paid_orders.aggregate(
        total=Sum('total_amount')
    )['total'] or Decimal('0.00')

    daily_report = (
        paid_orders
        .annotate(
            report_date=TruncDate(
                'created_at',
                tzinfo=timezone.get_current_timezone()
            )
        )
        .values('report_date')
        .annotate(
            revenue=Sum('total_amount'),
            paid_orders=Count('id')
        )
        .order_by('report_date')
    )

    daily_data = [
        {
            "date": row['report_date'].isoformat(),
            "revenue": str(row['revenue']),
            "paid_orders": row['paid_orders'],
        }
        for row in daily_report
    ]

    return Response({
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "total_orders": total_orders,
        "paid_orders": paid_orders_count,
        "total_revenue": str(paid_revenue),
        "daily_report": daily_data,
    })

# --------------------------------------------------
# CUSTOMER REVIEWS AND RATINGS
# --------------------------------------------------

@api_view(['POST'])
def submit_review(request):

    order_id = request.data.get('order_id')
    customer_name = str(
        request.data.get('customer_name', '')
    ).strip()

    rating = request.data.get('rating')
    comment = str(
        request.data.get('comment', '')
    ).strip()

    if not order_id or not customer_name:
        return Response(
            {"error": "Order ID and customer name are required"},
            status=400
        )

    try:
        rating = int(rating)
    except (ValueError, TypeError):
        return Response(
            {"error": "Rating must be between 1 and 5"},
            status=400
        )

    if rating not in [1, 2, 3, 4, 5]:
        return Response(
            {"error": "Rating must be between 1 and 5"},
            status=400
        )

    if len(comment) > 1000:
        return Response(
            {"error": "Comment cannot exceed 1000 characters"},
            status=400
        )

    try:
        order = Order.objects.get(
            id=order_id,
            customer_name__iexact=customer_name
        )
    except (Order.DoesNotExist, ValueError, TypeError):
        return Response(
            {"error": "Order not found"},
            status=404
        )

    if order.status != 'Completed':
        return Response(
            {"error": "You can review only completed orders"},
            status=400
        )

    if order.restaurant is None:
        return Response(
            {"error": "Restaurant not found"},
            status=404
        )

    if Review.objects.filter(order=order).exists():
        return Response(
            {"error": "You have already reviewed this order"},
            status=400
        )

    review = Review.objects.create(
        order=order,
        restaurant=order.restaurant,
        customer_name=order.customer_name,
        rating=rating,
        comment=comment
    )

    return Response({
        "message": "Review submitted successfully",
        "rating": review.rating,
        "comment": review.comment,
    }, status=201)




        }

        return Response(data)

    except Exception as e:
        logger.exception("RESTAURANT REVIEWS API ERROR")
        return Response(
            {"debug_error": str(e)},
            status=500
        )
@api_view(['GET'])
def restaurant_reviews(request, restaurant_id):

    reviews = Review.objects.filter(
        restaurant_id=restaurant_id
    ).order_by('-created_at')

    average_rating = reviews.aggregate(
        average=Avg('rating')
    )['average']

    return Response({
        "average_rating": round(float(average_rating), 1)
        if average_rating is not None else 0,

        "total_reviews": reviews.count(),

        "reviews": [
            {
                "customer_name": review.customer_name,
                "rating": review.rating,
                "comment": review.comment,
                "created_at": review.created_at,
            }
            for review in reviews
        ]
    })