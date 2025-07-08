# IDVault - Blockchain Certificate Verification Platform

## Overview

IDVault is a secure, blockchain-powered certificate verification platform built with Flask that enables institutions to issue verifiable digital certificates and allows users to manage their digital credentials. The system provides a comprehensive solution for certificate issuance, verification, and management with multi-user role support.

## System Architecture

### Backend Architecture
- **Framework**: Flask with SQLAlchemy ORM
- **Database**: SQLite (development) with PostgreSQL support via environment configuration
- **Authentication**: Flask-Login with multi-role user management
- **Security**: Werkzeug password hashing, session management, and CSRF protection
- **Deployment**: WSGI-compatible with ProxyFix middleware for production deployment

### Frontend Architecture
- **Template Engine**: Jinja2 with modular template inheritance
- **CSS Framework**: Bootstrap 5 with dark theme support
- **JavaScript**: Vanilla JavaScript with QR code scanning capabilities
- **Icons**: Font Awesome for consistent iconography
- **Responsive Design**: Mobile-first approach with progressive enhancement

## Key Components

### User Management System
- **Multi-Role Authentication**: Support for three user types (Individual Users, Institutions, Admins)
- **Role-Based Access Control**: Decorators for role-specific route protection
- **Account Approval Workflow**: Institution accounts require admin approval before activation
- **User Status Management**: Account suspension and verification capabilities

### Certificate Management
- **Unique Code Generation**: 16-character alphanumeric codes in XXXX-XXXX-XXXX-XXXX format
- **Blockchain Integration**: SHA-256 hashing with simulated blockchain storage
- **QR Code Generation**: Base64-encoded QR codes for quick verification
- **Status Tracking**: Valid, Expired, and Revoked status management
- **Batch Operations**: Support for bulk certificate management

### Verification System
- **Public Verification Portal**: No-registration-required certificate lookup
- **QR Code Scanner**: Camera-based scanning with fallback to manual entry
- **Real-time Validation**: Instant certificate status verification
- **Audit Logging**: Complete verification attempt tracking

### Administrative Interface
- **System Dashboard**: Comprehensive analytics and metrics
- **User Management**: User account oversight and management
- **Institution Approval**: Review and approve institutional registrations
- **Audit Trail**: Complete system activity logging and monitoring

## Data Flow

### Certificate Issuance Flow
1. Institution creates certificate with holder information
2. System generates unique 16-character code
3. Certificate data is hashed using SHA-256
4. Hash is stored in simulated blockchain ledger
5. QR code is generated for the certificate
6. Certificate is saved to database with status tracking

### Verification Flow
1. User inputs certificate code or scans QR code
2. System validates code format and looks up certificate
3. Certificate status is evaluated (Valid/Expired/Revoked)
4. Verification attempt is logged for audit purposes
5. Results are displayed with complete certificate details

### User Registration Flow
1. User selects account type (Individual/Institution)
2. Registration form is submitted with role-specific fields
3. Password is hashed and account is created
4. Institution accounts are marked as pending approval
5. Email verification and admin approval processes are initiated

## External Dependencies

### Core Dependencies
- **Flask**: Web framework and routing
- **SQLAlchemy**: Database ORM and migrations
- **Flask-Login**: Session management and authentication
- **Werkzeug**: Security utilities and password hashing
- **QRCode**: QR code generation library

### Frontend Dependencies
- **Bootstrap 5**: CSS framework with dark theme
- **Font Awesome**: Icon library
- **Chart.js**: Analytics and dashboard charts (planned)
- **Camera API**: Browser camera access for QR scanning

### Development Dependencies
- **Python 3.8+**: Runtime environment
- **SQLite**: Development database
- **Environment Variables**: Configuration management

## Deployment Strategy

### Environment Configuration
- **Database URL**: Configurable via DATABASE_URL environment variable
- **Session Secret**: Configurable via SESSION_SECRET for production security
- **Debug Mode**: Controlled via Flask configuration
- **Proxy Support**: ProxyFix middleware for reverse proxy deployments

### Production Considerations
- **Database Migration**: Ready for PostgreSQL deployment
- **SSL/HTTPS**: Proxy-aware configuration for secure connections
- **Session Security**: Environment-based secret key management
- **Logging**: Configurable logging levels for production monitoring

### Scalability Features
- **Connection Pooling**: SQLAlchemy engine options for connection management
- **Caching Ready**: Structure supports Redis integration for session storage
- **API Ready**: Modular blueprint structure allows API endpoint addition
- **Microservice Ready**: Loosely coupled components for service separation

## Changelog

```
Changelog:
- July 08, 2025. Initial setup
```

## User Preferences

```
Preferred communication style: Simple, everyday language.
```