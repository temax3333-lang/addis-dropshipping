# Google Sheets Schema Documentation

This document defines the exact column structure for the Google Sheets used in the Delala car brokerage pipeline.

## Sheet 1: Inventory

Stores all scraped and approved car listings. The `status` column tracks the lifecycle of each listing.

### Column Definitions

| Column Name | Type | Required | Description | Example Value |
|-------------|------|----------|-------------|---------------|
| `listing_id` | String | Yes | Unique Listing ID (format: #ADxxxx) | #AD0001 |
| `source` | String | Yes | Source platform | telegram, jiji |
| `make` | String | Yes | Car manufacturer | Toyota, BYD, VW |
| `model` | String | Yes | Car model | Vitz, Seagull, ID.4 |
| `year` | Number | Yes | Model year | 2020, 2023 |
| `price_etb` | Number | Yes | Price in Ethiopian Birr | 2650000 |
| `mileage_km` | Number | No | Odometer reading in km | 45000 |
| `fuel_type` | String | No | Fuel type | Petrol, Electric, Hybrid |
| `transmission` | String | No | Transmission type | Automatic, Manual |
| `condition` | String | No | Vehicle condition | New, Used, Refurbished |
| `location` | String | Yes | Location in Addis Ababa | Bole, Kazanchis, Megenagna |
| `seller_phone_raw` | String | Yes | Original seller phone (never exposed publicly) | +251911123456 |
| `seller_phone_masked` | String | Yes | Masked version for internal reference | +251***56 |
| `image_urls` | String | Yes | Comma-separated image URLs | https://...,https://... |
| `description` | Text | Yes | Car description (Amharic/English) | Clean Toyota Vitz... |
| `status` | String | Yes | Listing status | pending, approved, rejected, sold |
| `created_at` | DateTime | Yes | Timestamp when listing was scraped | 2024-01-15 10:30:00 |
| `updated_at` | DateTime | Yes | Timestamp of last modification | 2024-01-15 14:45:00 |

### Status Values

- `pending`: Listing scraped, awaiting approval
- `approved`: Approved by owner, ready for social publishing
- `rejected`: Discarded by owner
- `sold`: Car sold via pipeline

### Sheet Layout Example

| listing_id | source | make | model | year | price_etb | mileage_km | fuel_type | transmission | condition | location | seller_phone_raw | seller_phone_masked | image_urls | description | status | created_at | updated_at |
|------------|--------|-------|-------|------|-----------|------------|-----------|--------------|-----------|----------|------------------|---------------------|------------|-------------|--------|------------|------------|
| #AD0001 | telegram | Toyota | Vitz | 2020 | 2650000 | 45000 | Petrol | Automatic | Used | Bole | +251911123456 | +251***56 | https://i.imgur.com/abc.jpg,https://i.imgur.com/def.jpg | Clean Toyota Vitz, low mileage, AC working | approved | 2024-01-15 10:30:00 | 2024-01-15 14:45:00 |
| #AD0002 | jiji | BYD | Seagull | 2023 | 3200000 | 12000 | Electric | Automatic | New | Kazanchis | +251922987654 | +251***54 | https://jiji.com.et/img/xyz.jpg | Brand new BYD Seagull EV, 1 year warranty | pending | 2024-01-15 11:00:00 | 2024-01-15 11:00:00 |

---

## Sheet 2: Leads

Stores buyer leads captured via the Telegram Lead Bot. Each lead is tied to a Listing ID.

### Column Definitions

| Column Name | Type | Required | Description | Example Value |
|-------------|------|----------|-------------|---------------|
| `lead_id` | String | Yes | Unique lead ID (format: LDxxxx) | LD0001 |
| `listing_id` | String | Yes | Reference to Inventory listing_id | #AD0001 |
| `buyer_name` | String | Yes | Buyer's name | Abebe Kebede |
| `buyer_phone` | String | Yes | Buyer's phone number | +251911555666 |
| `financing_type` | String | Yes | How buyer plans to pay | Cash, Bank Loan |
| `timeline` | String | Yes | Purchase timeline | Within 1 week, Within 1 month |
| `notes` | Text | No | Additional buyer notes | Prefers red color |
| `status` | String | Yes | Lead status | new, contacted, closed, lost |
| `created_at` | DateTime | Yes | Timestamp when lead was captured | 2024-01-15 15:20:00 |

### Status Values

- `new`: Lead just captured, not yet contacted
- `contacted`: Owner has reached out to buyer
- `closed`: Sale completed
- `lost`: Buyer not interested or went elsewhere

### Sheet Layout Example

| lead_id | listing_id | buyer_name | buyer_phone | financing_type | timeline | notes | status | created_at |
|---------|------------|------------|-------------|----------------|----------|-------|--------|------------|
| LD0001 | #AD0001 | Abebe Kebede | +251911555666 | Cash | Within 1 week | Prefers red color | new | 2024-01-15 15:20:00 |
| LD0002 | #AD0001 | Almaz Bekele | +251922777888 | Bank Loan | Within 1 month | | contacted | 2024-01-15 16:45:00 |

---

## API Contract with Python Worker

### Reading from Inventory (by listing_id)

The Python worker and n8n will query the Inventory sheet by `listing_id` to check for duplicates and retrieve approved listings.

**Query Pattern:**
```python
# Filter by listing_id
listing_id = "#AD0001"
# Returns single row or None
```

### Appending to Inventory

When scraping, the Python worker appends new rows with `status = "pending"`.

**Row Order:** Must match column order exactly.

### Appending to Leads

The n8n Telegram Lead Bot appends new buyer leads with `status = "new"`.

**Row Order:** Must match column order exactly.

---

## Google Sheets API Permissions

### Required Scopes
- `https://www.googleapis.com/auth/spreadsheets`
- `https://www.googleapis.com/auth/drive`

### Service Account Setup
1. Create a Google Cloud project
2. Enable Google Sheets API and Google Drive API
3. Create a service account
4. Download the JSON key file
5. Share the Google Sheet with the service account email (Editor permission)
6. Store the JSON key file path in `GOOGLE_SERVICE_ACCOUNT_PATH` or base64 encode it for `GOOGLE_SERVICE_ACCOUNT_BASE64`

---

## Data Validation Rules

### Inventory Sheet
- `listing_id`: Must be unique, format `#AD` followed by 4 digits
- `price_etb`: Must be positive number, formatted as ETB
- `status`: Must be one of: pending, approved, rejected, sold
- `year`: Must be between 1990 and current year + 1

### Leads Sheet
- `listing_id`: Must reference an existing `listing_id` in Inventory with `status = approved`
- `financing_type`: Must be one of: Cash, Bank Loan
- `status`: Must be one of: new, contacted, closed, lost
