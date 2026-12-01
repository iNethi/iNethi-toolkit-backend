from django.contrib import admin
from .models import PaystackTransaction, PaymentMethod


@admin.register(PaystackTransaction)
class PaystackTransactionAdmin(admin.ModelAdmin):
    list_display = (
        'reference', 'email', 'amount_cents', 'currency', 'status', 'created_at'
    )
    list_filter = ('status', 'currency', 'created_at')
    search_fields = ('reference', 'email', 'metadata')
    readonly_fields = (
        'reference', 'created_at', 'updated_at', 'verified_at'
    )
    fieldsets = (
        ('Transaction Info', {
            'fields': ('reference', 'amount_cents', 'currency', 'email', 'status')
        }),
        ('Payment Details', {
            'fields': (
                'authorization_url', 'customer_code', 'authorization_code',
                'card_brand', 'last_four'
            )
        }),
        ('Gateway Response', {
            'fields': ('gateway_response',),
            'classes': ('collapse',)
        }),
        ('Metadata', {
            'fields': ('metadata',),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at', 'verified_at'),
            'classes': ('collapse',)
        }),
    )
    
    def has_add_permission(self, request):
        return False
    
    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PaymentMethod)
class PaymentMethodAdmin(admin.ModelAdmin):
    list_display = (
        'card_brand', 'card_last_four', 'email', 'status', 'created_at'
    )
    list_filter = ('status', 'card_brand', 'created_at')
    search_fields = ('email', 'authorization_code', 'customer_code')
    readonly_fields = (
        'authorization_code', 'customer_code', 'created_at', 'updated_at'
    )
    fieldsets = (
        ('Method Info', {
            'fields': ('email', 'status', 'created_at', 'updated_at')
        }),
        ('Card Details', {
            'fields': (
                'card_brand', 'card_last_four', 'exp_month', 'exp_year', 'bank'
            )
        }),
        ('Paystack Info', {
            'fields': ('authorization_code', 'customer_code', 'signature'),
            'classes': ('collapse',)
        }),
        ('Deactivation', {
            'fields': ('deactivated_at',),
            'classes': ('collapse',)
        }),
    )
    
    actions = ['deactivate_payment_method']
    
    def deactivate_payment_method(self, request, queryset):
        for method in queryset:
            method.deactivate()
        self.message_user(request, f"{queryset.count()} payment method(s) deactivated.")
    
    deactivate_payment_method.short_description = "Deactivate selected payment methods"
