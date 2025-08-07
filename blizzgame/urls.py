from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path, include
from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('signup/', views.signup, name='signup'),
    path('signin/', views.signin, name='signin'),
    path('logout/', views.logout, name='logout'),
    	path('settings/', views.user_settings, name='settings'),
    path('rules/', views.transaction_rules, name='transaction_rules'),
    path('loading/', views.loading_page, name='loading_page'),
    path('create/', views.create_post, name='create_post'),
    path('product/<str:post_id>/', views.product_detail, name='product_detail'),
    path('product/<str:post_id>/delete/', views.delete_post, name='delete_post'),
    path('profile/<str:username>/', views.profile, name='profile'),
    
    # Transaction and chat URLs
    path('buy/<str:post_id>/', views.initiate_transaction, name='initiate_transaction'),
    path('transactions/', views.transaction_list, name='transaction_list'),
    path('transaction/<str:transaction_id>/', views.transaction_detail, name='transaction_detail'),
    path('transaction/<str:transaction_id>/complete/', views.complete_transaction, name='complete_transaction'),
    path('transaction/<str:transaction_id>/dispute/', views.dispute_transaction, name='dispute_transaction'),
    
    # Chat URLs
    path('chats/', views.chat_list, name='chat_list'),
    path('chats/active/', views.active_chats, name='active_chats'),
    path('chat/<str:chat_id>/', views.chat_detail, name='chat_detail'),
    path('chat/<str:chat_id>/send/', views.send_message, name='send_message'),
    path('chat/<str:chat_id>/messages/', views.get_messages, name='get_messages'),
    
    # Notification URLs
    path('notifications/', views.notifications_list, name='notifications_list'),
    path('notifications/<str:notification_id>/read/', views.mark_notification_read, name='mark_notification_read'),
    path('notifications/unread/count/', views.get_unread_notifications_count, name='get_unread_notifications_count'),
    
    # CinetPay URLs
    path('cinetpay/payment/<str:transaction_id>/', views.initiate_cinetpay_payment, name='initiate_cinetpay_payment'),
    path('cinetpay/simulate/<str:transaction_id>/', views.simulate_cinetpay_payment, name='simulate_cinetpay_payment'),
    path('cinetpay/notify/', views.cinetpay_notification, name='cinetpay_notification'),
    path('cinetpay/success/<str:transaction_id>/', views.cinetpay_payment_success, name='cinetpay_payment_success'),
    path('cinetpay/failed/<str:transaction_id>/', views.cinetpay_payment_failed, name='cinetpay_payment_failed'),
    
    # Seller Payment URLs
    path('seller/payment-setup/', views.seller_payment_setup, name='seller_payment_setup'),
    path('seller/reset-payment/', views.reset_payment_info, name='reset_payment_info'),
    path('transaction/<str:transaction_id>/request-payout/', views.request_payout, name='request_payout'),
    path('transaction/<str:transaction_id>/confirm-reception/', views.confirm_reception, name='confirm_reception'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT) 
