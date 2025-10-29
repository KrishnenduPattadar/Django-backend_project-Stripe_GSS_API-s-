from django.urls import path
from .views import GSSRatesTestView, GSSRatesByCustomerView, GSSRatesByAddressView, CreateOrderView, CreateStripeCheckoutAPIView, stripe_webhook, InstantQuoteView

from customer_app.views import ResendOTPView, CustomerOTPView, STLFileUploadView, STLFileDeleteAPIView, \
    STLFileListAPIView, STLQuoteUpdateAPIView, MaterialWithPricingAPIView, CartSummaryAPIView, \
    CustomerProfileAPIView, CustomerProfileUpdateAPIView, CustomerAddressListCreateAPIView, CustomerAddressDetailAPIView

urlpatterns = [

    path("send-otp-verify/", CustomerOTPView.as_view(), name="customer-otp"),
    path("resend-otp/", ResendOTPView.as_view(), name="resend-otp"),

    path("upload-stl/", STLFileUploadView.as_view(), name="stl-file-upload"),
    path("stlfiles/", STLFileListAPIView.as_view(), name="stlfile-list"),
    path("stlfiles/<uuid:stl_file_id>/", STLQuoteUpdateAPIView.as_view(), name="update-stl-quote"),
    path("upload-stl/<uuid:pk>/", STLFileDeleteAPIView.as_view(), name="delete-stl"),

    path("materials-with-pricing/", MaterialWithPricingAPIView.as_view(), name="materials-with-pricing"),

    path('cart/summary/', CartSummaryAPIView.as_view(), name='cart-summary'),

    path('customer/profile/', CustomerProfileAPIView.as_view(), name='customer-profile'),
    path('customer/profile/update/', CustomerProfileUpdateAPIView.as_view(), name='customer-profile-update'),

    path("addresses/", CustomerAddressListCreateAPIView.as_view(), name="customer-address-list-create"),
    path("addresses/<uuid:address_id>/", CustomerAddressDetailAPIView.as_view(), name="customer-address-detail"),


    # GSS Curier rate test endpoint Krish
    path("gss/rates/", GSSRatesTestView.as_view(), name="gss-rates-test"),
    path("gss/rates/by-customer/", GSSRatesByCustomerView.as_view(), name="gss-rates-by-customer"),
    path("gss/rates/by-address/", GSSRatesByAddressView.as_view(), name="gss-rates-by-address"),
    path("instant-quote/", InstantQuoteView.as_view(), name="instant-quote"),
    #krish create order endpoint 
    path("create-order/", CreateOrderView.as_view(), name="create-order"),
    # krish stripe payment intent endpoint
    path("payment/checkout/<uuid:order_id>/", CreateStripeCheckoutAPIView.as_view(), name="create-stripe-checkout"),
    # krish stripe webhook endpoint
    path("webhook/stripe/", stripe_webhook, name="stripe-webhook"),

]
