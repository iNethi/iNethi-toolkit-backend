import logging
from typing import Dict, Optional
from .models import PaystackTransaction, PaymentMethod

logger = logging.getLogger(__name__)


def get_transaction_by_reference(reference: str) -> Optional[PaystackTransaction]:
    """Get a transaction by reference"""
    try:
        return PaystackTransaction.objects.get(reference=reference)
    except PaystackTransaction.DoesNotExist:
        return None


def create_payment_method_from_transaction(transaction: PaystackTransaction) -> Optional[PaymentMethod]:
    """Create a payment method from a successful transaction"""
    if transaction.status != 'success' or not transaction.authorization_code:
        return None
    
    try:
        payment_method, created = PaymentMethod.objects.get_or_create(
            authorization_code=transaction.authorization_code,
            defaults={
                'customer_code': '',
                'email': transaction.email,
                'card_brand': transaction.card_brand,
                'card_last_four': transaction.last_four,
                'signature': '',
                'status': 'active'
            }
        )
        if created:
            logger.info(f"Created payment method from transaction {transaction.reference}")
        return payment_method
    except Exception as e:
        logger.error(f"Failed to create payment method: {str(e)}")
        return None


def get_active_payment_methods(email: str) -> list:
    """Get all active payment methods for an email"""
    return list(PaymentMethod.objects.filter(email=email, status='active'))


def mark_transaction_refunded(reference: str, reason: str = '') -> bool:
    """Mark a transaction as refunded"""
    try:
        transaction = PaystackTransaction.objects.get(reference=reference)
        transaction.status = 'reversed'
        transaction.save()
        logger.info(f"Marked transaction {reference} as refunded. Reason: {reason}")
        return True
    except PaystackTransaction.DoesNotExist:
        logger.warning(f"Transaction not found: {reference}")
        return False


def get_transaction_statistics(email: str) -> Dict:
    """Get transaction statistics for an email"""
    transactions = PaystackTransaction.objects.filter(email=email)
    
    return {
        'total_transactions': transactions.count(),
        'successful': transactions.filter(status='success').count(),
        'failed': transactions.filter(status='failed').count(),
        'pending': transactions.filter(status='pending').count(),
        'total_amount_cents': sum(
            int(t.amount_cents or 0) for t in 
            transactions.filter(status='success')
        ),
        'average_amount_cents': (
            sum(int(t.amount_cents or 0) for t in transactions.filter(status='success')) // 
            max(transactions.filter(status='success').count(), 1)
        )
    }
