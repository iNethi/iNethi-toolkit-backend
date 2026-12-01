# Generated migration file for payment_paystack models

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    initial = True

    dependencies = [
    ]

    operations = [
        migrations.CreateModel(
            name='PaymentMethod',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('authorization_code', models.CharField(help_text='Paystack authorization code', max_length=255, unique=True)),
                ('customer_code', models.CharField(help_text='Paystack customer code', max_length=255)),
                ('email', models.EmailField(max_length=254)),
                ('card_brand', models.CharField(max_length=50)),
                ('card_last_four', models.CharField(max_length=4)),
                ('exp_month', models.CharField(blank=True, max_length=2)),
                ('exp_year', models.CharField(blank=True, max_length=4)),
                ('bank', models.CharField(blank=True, max_length=100)),
                ('signature', models.CharField(blank=True, max_length=255)),
                ('status', models.CharField(choices=[('active', 'Active'), ('inactive', 'Inactive'), ('deactivated', 'Deactivated')], db_index=True, default='active', max_length=20)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('deactivated_at', models.DateTimeField(blank=True, null=True)),
            ],
            options={
                'verbose_name_plural': 'Payment Methods',
                'ordering': ['-created_at'],
            },
        ),
        migrations.CreateModel(
            name='PaystackTransaction',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('reference', models.CharField(db_index=True, help_text='Unique Paystack reference for this transaction', max_length=255, unique=True)),
                ('authorization_url', models.URLField(help_text='URL to redirect user to for payment')),
                ('amount_cents', models.IntegerField(help_text='Amount in cents (e.g., 15000 for ZAR 150.00)')),
                ('currency', models.CharField(default='ZAR', help_text='Currency code (e.g., ZAR)', max_length=3)),
                ('email', models.EmailField(help_text='Customer email address', max_length=254)),
                ('metadata', models.JSONField(blank=True, default=dict, help_text='Additional transaction metadata')),
                ('status', models.CharField(choices=[('pending', 'Pending'), ('success', 'Success'), ('failed', 'Failed'), ('abandoned', 'Abandoned'), ('reversed', 'Reversed')], db_index=True, default='pending', max_length=20)),
                ('gateway_response', models.TextField(blank=True, help_text='Response from Paystack gateway')),
                ('customer_code', models.CharField(blank=True, help_text='Paystack customer code for recurring payments', max_length=255)),
                ('authorization_code', models.CharField(blank=True, help_text='Authorization code for recurring charges', max_length=255)),
                ('card_brand', models.CharField(blank=True, help_text='Card brand (e.g., Visa, Mastercard)', max_length=50)),
                ('last_four', models.CharField(blank=True, help_text='Last 4 digits of card', max_length=4)),
                ('created_at', models.DateTimeField(auto_now_add=True, db_index=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('verified_at', models.DateTimeField(blank=True, help_text='When the transaction was verified with Paystack', null=True)),
            ],
            options={
                'ordering': ['-created_at'],
            },
        ),
        migrations.AddIndex(
            model_name='paystacktransaction',
            index=models.Index(fields=['reference', 'status'], name='payment_pay_referen_idx'),
        ),
        migrations.AddIndex(
            model_name='paystacktransaction',
            index=models.Index(fields=['email', 'created_at'], name='payment_pay_email_cre_idx'),
        ),
    ]
