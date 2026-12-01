from django.db import models
from django.utils import timezone


class PaystackTransaction(models.Model):
    """Model to track Paystack transactions"""
    
    TRANSACTION_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('success', 'Success'),
        ('failed', 'Failed'),
        ('abandoned', 'Abandoned'),
        ('reversed', 'Reversed'),
    ]
    
    reference = models.CharField(
        max_length=255, 
        unique=True, 
        db_index=True,
        help_text="Unique Paystack reference for this transaction"
    )
    authorization_url = models.URLField(
        help_text="URL to redirect user to for payment"
    )
    amount_cents = models.IntegerField(
        help_text="Amount in cents (e.g., 15000 for ZAR 150.00)"
    )
    currency = models.CharField(
        max_length=3, 
        default='ZAR',
        help_text="Currency code (e.g., ZAR)"
    )
    email = models.EmailField(
        help_text="Customer email address"
    )
    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional transaction metadata"
    )
    status = models.CharField(
        max_length=20,
        choices=TRANSACTION_STATUS_CHOICES,
        default='pending',
        db_index=True
    )
    gateway_response = models.TextField(
        blank=True,
        help_text="Response from Paystack gateway"
    )
    customer_code = models.CharField(
        max_length=255,
        blank=True,
        help_text="Paystack customer code for recurring payments"
    )
    authorization_code = models.CharField(
        max_length=255,
        blank=True,
        help_text="Authorization code for recurring charges"
    )
    card_brand = models.CharField(
        max_length=50,
        blank=True,
        help_text="Card brand (e.g., Visa, Mastercard)"
    )
    last_four = models.CharField(
        max_length=4,
        blank=True,
        help_text="Last 4 digits of card"
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    verified_at = models.DateTimeField(
        null=True, 
        blank=True,
        help_text="When the transaction was verified with Paystack"
    )
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['reference', 'status']),
            models.Index(fields=['email', 'created_at']),
        ]
    
    def __str__(self):
        return f"Paystack Transaction {self.reference} - {self.get_status_display()}"
    
    @property
    def is_paid(self):
        return self.status == 'success'
    
    @property
    def is_pending(self):
        return self.status == 'pending'
    
    @property
    def is_failed(self):
        return self.status in ['failed', 'abandoned', 'reversed']


class PaymentMethod(models.Model):
    """Store saved payment methods for recurring charges"""
    
    PAYMENT_METHOD_STATUS = [
        ('active', 'Active'),
        ('inactive', 'Inactive'),
        ('deactivated', 'Deactivated'),
    ]
    
    authorization_code = models.CharField(
        max_length=255,
        unique=True,
        help_text="Paystack authorization code"
    )
    customer_code = models.CharField(
        max_length=255,
        help_text="Paystack customer code"
    )
    email = models.EmailField()
    card_brand = models.CharField(max_length=50)
    card_last_four = models.CharField(max_length=4)
    exp_month = models.CharField(max_length=2, blank=True)
    exp_year = models.CharField(max_length=4, blank=True)
    bank = models.CharField(max_length=100, blank=True)
    signature = models.CharField(max_length=255, blank=True)
    status = models.CharField(
        max_length=20,
        choices=PAYMENT_METHOD_STATUS,
        default='active',
        db_index=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    deactivated_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name_plural = "Payment Methods"
    
    def __str__(self):
        return f"{self.card_brand} ****{self.card_last_four} - {self.email}"
    
    def deactivate(self):
        self.status = 'deactivated'
        self.deactivated_at = timezone.now()
        self.save()
