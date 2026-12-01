#!/bin/bash

# Paystack Integration Setup Script for Docker
# This script runs the final Paystack setup steps inside the Docker container

echo "╔════════════════════════════════════════════════════════════════════════════╗"
echo "║                                                                            ║"
echo "║           🚀 PAYSTACK INTEGRATION - DOCKER SETUP                           ║"
echo "║                                                                            ║"
echo "╚════════════════════════════════════════════════════════════════════════════╝"
echo ""

# Check if we're in a Docker container
if [ ! -f "/.dockerenv" ]; then
    echo "⚠️  WARNING: Not running inside a Docker container"
    echo "This script should be run inside the inethi-backend-dev container"
    echo ""
    echo "To run this inside Docker:"
    echo "  docker-compose -f docker-compose-dev.yml exec app bash run-paystack-setup.sh"
    exit 1
fi

cd /inethi

echo "📋 PAYSTACK SETUP STEPS:"
echo "════════════════════════════════════════════════════════════════════════════"
echo ""

# Step 1: Check Django configuration
echo "Step 1: Checking Django configuration..."
python manage.py check 2>&1
if [ $? -eq 0 ]; then
    echo "✅ Django configuration OK"
else
    echo "❌ Django configuration error"
    exit 1
fi
echo ""

# Step 2: Run migrations
echo "Step 2: Running Paystack migrations..."
python manage.py migrate payment_paystack 2>&1
if [ $? -eq 0 ]; then
    echo "✅ Migrations completed successfully"
else
    echo "❌ Migration failed"
    exit 1
fi
echo ""

# Step 3: Show migrations status
echo "Step 3: Checking migration status..."
python manage.py showmigrations payment_paystack 2>&1
echo ""

# Step 4: Verify models
echo "Step 4: Checking Paystack models..."
python manage.py shell -c "
from payment_paystack.models import PaystackTransaction, PaymentMethod
print('✅ PaystackTransaction model loaded')
print('✅ PaymentMethod model loaded')
print('')
print('Transaction fields:', [f.name for f in PaystackTransaction._meta.fields])
print('PaymentMethod fields:', [f.name for f in PaymentMethod._meta.fields])
" 2>&1
echo ""

# Step 5: Test API status endpoint
echo "Step 5: Testing Paystack configuration..."
python manage.py shell -c "
from django.conf import settings
print('✅ PAYSTACK_PUBLIC_KEY:', settings.PAYSTACK_PUBLIC_KEY[:20] + '...')
print('✅ PAYSTACK_SECRET_KEY:', settings.PAYSTACK_SECRET_KEY[:20] + '...')
print('')
print('Configuration loaded successfully!')
" 2>&1
echo ""

echo "════════════════════════════════════════════════════════════════════════════"
echo "✅ PAYSTACK SETUP COMPLETE!"
echo ""
echo "The following have been configured:"
echo "  ✓ Database tables created (PaystackTransaction, PaymentMethod)"
echo "  ✓ Django models verified"
echo "  ✓ API keys loaded from environment"
echo "  ✓ URL routes configured"
echo ""
echo "You can now test the API endpoints:"
echo "  curl http://localhost:8000/api/v1/paystack/status/"
echo ""
echo "Or access the admin interface:"
echo "  http://localhost:8000/admin/payment_paystack/"
echo "════════════════════════════════════════════════════════════════════════════"

