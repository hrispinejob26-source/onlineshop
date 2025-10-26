# OnlineShop - Django E-commerce Platform

## Overview
This is a full-featured Django-based e-commerce platform imported from GitHub and configured to run on Replit. The application supports product listings, shopping cart, checkout, order management, and integrates with Stripe and M-Pesa for payments.

## Project Architecture

### Technology Stack
- **Backend Framework**: Django 5.2.7
- **Database**: PostgreSQL (via Replit Database)
- **API**: Django REST Framework with JWT authentication
- **Payment Processors**: Stripe, M-Pesa
- **Task Queue**: Celery with Redis
- **Image Processing**: Pillow
- **Production Server**: Gunicorn

### Project Structure
```
online_shop/
├── apps/
│   ├── core/           # Core functionality (notifications, base models)
│   ├── orders/         # Order management, cart, checkout
│   ├── products/       # Product catalog, inventory, recommendations
│   └── users/          # User authentication, profiles, seller profiles
├── ecom_project/       # Django project settings
├── templates/          # HTML templates
├── static/             # CSS, JavaScript, images
├── media/              # User-uploaded content
└── manage.py           # Django management script
```

### Key Features
- User authentication with JWT tokens
- Product catalog with categories and filtering
- Shopping cart and wishlist
- Checkout with multiple payment options
- Seller dashboard for managing products
- Order tracking and management
- Notifications system
- Product recommendations
- Inventory management
- Coupon/discount system

## Recent Changes (October 26, 2025)
- ✅ Imported project from GitHub
- ✅ Installed Python 3.11 and all dependencies
- ✅ Configured Django settings for Replit environment
- ✅ Set ALLOWED_HOSTS to allow all hosts (required for Replit proxy)
- ✅ Added CSRF_TRUSTED_ORIGINS for Replit domain
- ✅ Configured PostgreSQL database connection
- ✅ Ran all database migrations successfully
- ✅ Set up development server workflow on port 5000
- ✅ Configured Gunicorn for production deployment
- ✅ Created .gitignore for Python project

## Environment Configuration

### Required Secrets (via Replit Secrets)
The application requires the following environment variables:

**Essential:**
- `DATABASE_URL` - PostgreSQL connection string (automatically set by Replit)
- `SECRET_KEY` - Django secret key (has default for development)

**Payment Integration (Optional but recommended for full functionality):**
- `STRIPE_PUBLISHABLE_KEY` - Stripe public key
- `STRIPE_SECRET_KEY` - Stripe secret key
- `STRIPE_WEBHOOK_SECRET` - Stripe webhook secret

**M-Pesa Integration (Optional):**
- `MPESA_CONSUMER_KEY` - M-Pesa consumer key
- `MPESA_CONSUMER_SECRET` - M-Pesa consumer secret
- `MPESA_BUSINESS_SHORTCODE` - M-Pesa business shortcode
- `MPESA_PASSKEY` - M-Pesa passkey
- `MPESA_API_URL` - M-Pesa API URL (defaults to sandbox)

**Other:**
- `DEBUG` - Set to True for development, False for production (defaults to True)
- `FRONTEND_URL` - Base URL of the application (auto-detected from REPLIT_DOMAINS)

## Development

### Running the Application
The application is configured to run automatically via the workflow. The development server runs on port 5000 and serves the frontend.

To manually start the server:
```bash
python manage.py runserver 0.0.0.0:5000
```

### Database Management
The PostgreSQL database is managed through Replit's Database tool. 

To run migrations after making model changes:
```bash
python manage.py migrate
```

To create a superuser for admin access:
```bash
python manage.py createsuperuser
```

### Accessing Admin Panel
Visit `/admin` on the running application and log in with superuser credentials.

## Deployment
The application is configured for deployment using Replit's autoscale deployment with Gunicorn as the production WSGI server.

**Deployment Command:**
```bash
gunicorn --bind=0.0.0.0:5000 --reuse-port ecom_project.wsgi:application
```

### Before Publishing
1. Set `DEBUG=False` in Secrets
2. Add production Stripe keys (if not already set)
3. Configure proper SECRET_KEY in Secrets
4. Review ALLOWED_HOSTS if needed for custom domains

## Known Configuration Details

### Static Files
- Static files are served from `/static/` directory
- Media uploads are stored in `/media/` directory
- In production, consider using a CDN or object storage for media files

### Email Configuration
Currently configured to use console email backend for development. For production, configure a proper email service (SendGrid, Mailgun, etc.) in settings.py.

### Celery/Redis
The project includes Celery and Redis for background tasks. These are not currently configured to run automatically. If needed, set up additional workflows for Celery workers.

## User Preferences
None specified yet.

## Next Steps
1. Add Stripe API keys via Secrets for payment processing
2. Create a superuser account for admin access
3. Add initial product data through the admin panel
4. Test the complete checkout flow
5. Configure email backend for production use
