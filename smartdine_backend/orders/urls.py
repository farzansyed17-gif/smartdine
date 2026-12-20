
from django.urls import path
from . import views
from . import auth_views

urlpatterns = [

    # Order Management
    path('orders/', views.order_list, name='order_list'),
    path('analytics/', views.restaurant_analytics, name='restaurant_analytics'),
    path('revenue-report/', views.revenue_report, name='revenue_report'),

    path(
        'orders/<int:order_id>/',
        views.update_order,
        name='update_order'
    ),

    # Customer Order Tracking
    path(
        'track-order/',
        views.track_order,
        name='track_order'
    ),

    # Customer Reviews and Ratings
    path(
        'reviews/submit/',
        views.submit_review,
        name='submit_review'
    ),

    path(
        'reviews/<int:restaurant_id>/',
        views.restaurant_reviews,
        name='restaurant_reviews'
    ),

    # Restaurant Profile
    path(
        'restaurant/profile/',
        views.restaurant_profile,
        name='restaurant_profile'
    ),

    # Public Restaurant Menu
    path(
        'public-menu/<int:restaurant_id>/',
        views.public_menu,
        name='public_menu'
    ),

    # Menu Category Management
    path(
        'categories/',
        views.category_list,
        name='category_list'
    ),

    # Menu Item Management
    path(
        'menu-items/',
        views.menu_item_list,
        name='menu_item_list'
    ),

    # Update or Delete Menu Item
    path(
        'menu-items/<int:item_id>/',
        views.menu_item_detail,
        name='menu_item_detail'
    ),

    # Owner Authentication
    path('csrf/', auth_views.csrf, name='csrf'),
    path('register/', auth_views.owner_register, name='owner_register'),
    path('login/', auth_views.owner_login, name='owner_login'),
    path('logout/', auth_views.owner_logout, name='owner_logout'),
    path('check-owner/', auth_views.check_owner, name='check_owner'),

]
