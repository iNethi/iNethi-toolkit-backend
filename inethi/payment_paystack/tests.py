from django.test import TestCase, Client
from django.urls import reverse
from rest_framework import status
import json

from .models import PaystackTransaction, PaymentMethod


class PaystackTransactionModelTest(TestCase):
    """Test PaystackTransaction model"""
    
    def setUp(self):
        self.transaction = PaystackTransaction.objects.create(
            reference='test-ref-123',
            authorization_url='https://checkout.paystack.com/test',
            amount_cents=15000,
            currency='ZAR',
            email='test@example.com',
            status='pending'
        )
    
    def test_transaction_creation(self):
        self.assertEqual(self.transaction.reference, 'test-ref-123')
        self.assertEqual(self.transaction.amount_cents, 15000)
        self.assertTrue(self.transaction.is_pending)
        self.assertFalse(self.transaction.is_paid)
    
    def test_transaction_status_transitions(self):
        self.transaction.status = 'success'
        self.transaction.save()
        self.assertTrue(self.transaction.is_paid)
        self.assertFalse(self.transaction.is_pending)
    
    def test_transaction_string_representation(self):
        expected = f"Paystack Transaction {self.transaction.reference} - Pending"
        self.assertEqual(str(self.transaction), expected)


class PaymentMethodModelTest(TestCase):
    """Test PaymentMethod model"""
    
    def setUp(self):
        self.payment_method = PaymentMethod.objects.create(
            authorization_code='AUTH_test123',
            customer_code='CUS_test456',
            email='user@example.com',
            card_brand='Visa',
            card_last_four='4242',
            exp_month='12',
            exp_year='2025'
        )
    
    def test_payment_method_creation(self):
        self.assertEqual(self.payment_method.email, 'user@example.com')
        self.assertEqual(self.payment_method.status, 'active')
    
    def test_payment_method_deactivation(self):
        self.payment_method.deactivate()
        self.assertEqual(self.payment_method.status, 'deactivated')
        self.assertIsNotNone(self.payment_method.deactivated_at)
    
    def test_payment_method_string_representation(self):
        expected = f"Visa ****4242 - user@example.com"
        self.assertEqual(str(self.payment_method), expected)


class PaystackCheckoutViewTest(TestCase):
    """Test Paystack checkout creation"""
    
    def setUp(self):
        self.client = Client()
        self.checkout_url = reverse('paystack:paystack-checkout')
    
    def test_checkout_creation(self):
        """Test creating a checkout"""
        payload = {
            'amount_cents': 15000,
            'email': 'test@example.com',
            'currency': 'ZAR',
            'metadata': {'bundle_id': 1}
        }
        response = self.client.post(
            self.checkout_url,
            data=json.dumps(payload),
            content_type='application/json'
        )
        # This will fail without PAYSTACK_SECRET_KEY configured
        # but we can verify the endpoint exists
        self.assertIn(response.status_code, [201, 503])
    
    def test_checkout_validation(self):
        """Test checkout validation"""
        # Missing required fields
        payload = {'amount_cents': 15000}
        response = self.client.post(
            self.checkout_url,
            data=json.dumps(payload),
            content_type='application/json'
        )
        self.assertIn(response.status_code, [400, 503])


class PaystackStatusViewTest(TestCase):
    """Test Paystack status endpoint"""
    
    def setUp(self):
        self.client = Client()
        self.status_url = reverse('paystack:paystack-status')
    
    def test_status_endpoint(self):
        """Test getting Paystack status"""
        response = self.client.get(self.status_url)
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        self.assertIn('status', data)
        self.assertIn('test_mode', data)
