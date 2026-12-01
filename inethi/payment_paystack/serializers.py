from rest_framework import serializers
from .models import PaystackTransaction, PaymentMethod


class PaystackTransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaystackTransaction
        fields = (
            'id', 'reference', 'authorization_url', 'amount_cents', 'currency',
            'email', 'status', 'gateway_response', 'created_at', 'verified_at'
        )
        read_only_fields = (
            'id', 'reference', 'authorization_url', 'status', 'created_at', 'verified_at'
        )


class PaymentMethodSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentMethod
        fields = (
            'id', 'email', 'card_brand', 'card_last_four', 'exp_month', 'exp_year',
            'status', 'created_at'
        )
        read_only_fields = (
            'id', 'card_brand', 'card_last_four', 'exp_month', 'exp_year',
            'status', 'created_at'
        )


class CreateCheckoutSerializer(serializers.Serializer):
    """Serializer for creating a Paystack checkout"""
    amount_cents = serializers.IntegerField(min_value=100)
    email = serializers.EmailField()
    currency = serializers.CharField(default='ZAR', max_length=3)
    metadata = serializers.JSONField(default=dict)
    
    def validate_amount_cents(self, value):
        if value < 50:
            raise serializers.ValidationError("Minimum amount is 50 cents")
        return value


class VerifyTransactionSerializer(serializers.Serializer):
    """Serializer for verifying a Paystack transaction"""
    reference = serializers.CharField(max_length=255)


class RecurringChargeSerializer(serializers.Serializer):
    """Serializer for charging a saved card"""
    authorization_code = serializers.CharField(max_length=255)
    email = serializers.EmailField()
    amount_cents = serializers.IntegerField(min_value=100)
    metadata = serializers.JSONField(default=dict)
