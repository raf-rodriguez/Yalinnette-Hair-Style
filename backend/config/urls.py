from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from apps.accounts import admin_views as acc_admin
from apps.accounts import views as acc
from apps.audit.views import AuditLogListView
from apps.cart import views as cart
from apps.catalog import views as cat
from apps.commerce import views as commerce
from apps.expenses import views as exp
from apps.inventory import views as inv
from apps.orders import views as orders
from apps.payments import views as pay
from apps.payments.webhooks import stripe_webhook
from apps.product_requests import views as req
from apps.reports import views as rep
from apps.security import views as sec


def health(request):
    return JsonResponse({"status": "ok"})


api = [
    path("health/", health),
    # ── Authentication ──
    path("auth/csrf/", acc.CsrfView.as_view()),
    path("auth/register/", acc.RegisterView.as_view()),
    path("auth/verify-email/", acc.VerifyEmailView.as_view()),
    path("auth/resend-verification/", acc.ResendVerificationView.as_view()),
    path("auth/login/", acc.LoginView.as_view()),
    path("auth/mfa/verify/", acc.MfaVerifyView.as_view()),
    path("auth/mfa/webauthn/begin/", acc.MfaWebAuthnBeginView.as_view()),
    path("auth/mfa/webauthn/complete/", acc.MfaWebAuthnCompleteView.as_view()),
    path("auth/passkey/begin/", acc.PasskeyBeginView.as_view()),
    path("auth/passkey/complete/", acc.PasskeyCompleteView.as_view()),
    path("auth/logout/", acc.LogoutView.as_view()),
    path("auth/me/", acc.MeView.as_view()),
    path("auth/password/forgot/", acc.ForgotPasswordView.as_view()),
    path("auth/password/reset/", acc.ResetPasswordView.as_view()),
    path("auth/password/change/", acc.ChangePasswordView.as_view()),
    path("auth/reauth/", acc.ReauthView.as_view()),
    path("auth/invite/accept/", acc.AcceptInviteView.as_view()),
    # ── Self-service account ──
    path("account/profile/", acc.ProfileView.as_view()),
    path("account/avatar/", acc.AvatarView.as_view()),
    path("account/email/change/", acc.EmailChangeRequestView.as_view()),
    path("account/email/confirm/", acc.EmailChangeConfirmView.as_view()),
    path("account/addresses/", acc.AddressListCreateView.as_view()),
    path("account/addresses/<int:pk>/", acc.AddressDetailView.as_view()),
    path("account/sessions/", acc.SessionListView.as_view()),
    path("account/sessions/revoke-others/", acc.SessionRevokeOthersView.as_view()),
    path("account/sessions/<uuid:public_id>/", acc.SessionRevokeView.as_view()),
    path("account/security-history/", acc.SecurityHistoryView.as_view()),
    # ── MFA / WebAuthn ──
    path("security/mfa/", sec.MfaStatusView.as_view()),
    path("security/totp/setup/", sec.TotpSetupView.as_view()),
    path("security/totp/confirm/", sec.TotpConfirmView.as_view()),
    path("security/totp/disable/", sec.TotpDisableView.as_view()),
    path("security/recovery-codes/", sec.RecoveryCodesView.as_view()),
    path("security/webauthn/register/begin/", sec.WebAuthnRegisterBeginView.as_view()),
    path("security/webauthn/register/complete/", sec.WebAuthnRegisterCompleteView.as_view()),
    path("security/webauthn/credentials/<uuid:public_id>/", sec.WebAuthnCredentialView.as_view()),
    # ── Storefront (public catalogue) ──
    path("store/info/", commerce.PublicStoreInfoView.as_view()),
    path("catalog/home/", cat.StorefrontHomeView.as_view()),
    path("catalog/categories/", cat.PublicCategoryListView.as_view()),
    path("catalog/products/", cat.PublicProductListView.as_view()),
    path("catalog/products/<slug:slug>/", cat.PublicProductDetailView.as_view()),
    # ── Customer commerce ──
    path("cart/", cart.CartView.as_view()),
    path("cart/items/", cart.CartItemsView.as_view()),
    path("cart/items/<int:pk>/", cart.CartItemDetailView.as_view()),
    path("checkout/", orders.CheckoutView.as_view()),
    path("orders/", orders.CustomerOrderListView.as_view()),
    path("orders/<uuid:public_id>/", orders.CustomerOrderDetailView.as_view()),
    path("orders/<uuid:public_id>/cancel/", orders.CustomerOrderCancelView.as_view()),
    path("orders/<uuid:public_id>/receipt/", orders.CustomerReceiptView.as_view()),
    path("product-requests/", req.CustomerRequestView.as_view()),
    path("product-requests/<int:pk>/cancel/", req.CustomerRequestCancelView.as_view()),
    path("payments/config/", pay.PaymentConfigView.as_view()),
    path("payments/methods/", pay.PaymentMethodListView.as_view()),
    path("payments/methods/setup-intent/", pay.SetupIntentView.as_view()),
    path("payments/methods/<str:pm_id>/default/", pay.PaymentMethodDefaultView.as_view()),
    path("payments/methods/<str:pm_id>/", pay.PaymentMethodDeleteView.as_view()),
    path("payments/stripe/webhook/", stripe_webhook),
    # ── Administration portal ──
    path("admin/dashboard/", rep.DashboardView.as_view()),
    path("admin/categories/", cat.AdminCategoryListCreateView.as_view()),
    path("admin/categories/<int:pk>/", cat.AdminCategoryDetailView.as_view()),
    path("admin/categories/<int:pk>/reassign/", cat.AdminCategoryReassignView.as_view()),
    path("admin/products/", cat.AdminProductListCreateView.as_view()),
    path("admin/products/<uuid:public_id>/", cat.AdminProductDetailView.as_view()),
    path("admin/products/<uuid:public_id>/images/", cat.AdminProductImagesView.as_view()),
    path("admin/products/<uuid:public_id>/images/<int:image_id>/", cat.AdminProductImageDeleteView.as_view()),
    path("admin/products/<uuid:public_id>/<str:action>/", cat.AdminProductStatusView.as_view()),
    path("admin/inventory/", inv.InventoryListView.as_view()),
    path("admin/inventory/export/", rep.InventoryExportView.as_view()),
    path("admin/inventory/movements/", inv.MovementListCreateView.as_view()),
    path("admin/orders/", orders.AdminOrderListView.as_view()),
    path("admin/orders/<uuid:public_id>/", orders.AdminOrderDetailView.as_view()),
    path("admin/orders/<uuid:public_id>/fulfillment/", orders.AdminOrderFulfillmentView.as_view()),
    path("admin/orders/<uuid:public_id>/cancel/", orders.AdminOrderCancelView.as_view()),
    path("admin/orders/<uuid:public_id>/refund/", orders.AdminOrderRefundView.as_view()),
    path("admin/orders/<uuid:public_id>/receipt/", orders.AdminReceiptView.as_view()),
    path("admin/requests/", req.AdminRequestListView.as_view()),
    path("admin/requests/summary/", req.AdminRequestSummaryView.as_view()),
    path("admin/requests/<int:pk>/status/", req.AdminRequestStatusView.as_view()),
    path("admin/requests/notify/<uuid:product_id>/", req.AdminRequestNotifyView.as_view()),
    path("admin/expenses/", exp.ExpenseListCreateView.as_view()),
    path("admin/expenses/categories/", exp.ExpenseCategoriesView.as_view()),
    path("admin/expenses/<uuid:public_id>/", exp.ExpenseDetailView.as_view()),
    path("admin/expenses/<uuid:public_id>/correct/", exp.ExpenseCorrectView.as_view()),
    path("admin/expenses/<uuid:public_id>/attachment/", exp.ExpenseAttachmentView.as_view()),
    path("admin/reports/", rep.ReportListView.as_view()),
    path("admin/reports/<str:key>/", rep.ReportView.as_view()),
    path("admin/reports/<str:key>/export/", rep.ReportExportView.as_view()),
    path("admin/customers/", acc_admin.CustomerDirectoryView.as_view()),
    path("admin/customers/<uuid:public_id>/", acc_admin.CustomerDetailView.as_view()),
    path("admin/customers/<uuid:public_id>/<str:action>/", acc_admin.CustomerActionView.as_view()),
    path("admin/users/", acc_admin.AdminUserListCreateView.as_view()),
    path("admin/users/<uuid:public_id>/", acc_admin.AdminUserDetailView.as_view()),
    path("admin/settings/", commerce.StoreSettingsView.as_view()),
    path("admin/audit/", AuditLogListView.as_view()),
    # ── OpenAPI (staff only) ──
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path("docs/", SpectacularSwaggerView.as_view(url_name="schema")),
]

urlpatterns = [path("api/", include(api)), path(settings.DJANGO_ADMIN_PATH, admin.site.urls)]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
