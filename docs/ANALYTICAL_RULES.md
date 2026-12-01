# Analytical Rules (v1)

Source dataset for demo: UCI Online Retail II (real public data, not client data). Confirm license and currency on the UCI dataset page before publishing.

## 1. Row classification (applied in this order)
1. Adjustment invoice: Invoice does not match 6 digits or C + 6 digits (e.g. prefix A).
2. Non-product code (exact StockCode, case-insensitive):
   - Shipping: POST, DOT, C2
   - Discount: D
   - Fee: AMAZONFEE, BANK CHARGES, CRUK
   - Manual/adjustment: M, B, ADJUST, ADJUST2, S
   - Test: any code starting with TEST (TEST001, TEST002)
3. Cancellation: Invoice starts with C.
4. Stock adjustment: not a cancellation, Quantity <= 0.
5. Sale: Quantity > 0 and Price > 0.
6. Needs review: anything else (e.g. positive quantity with Price 0, or C invoice with positive quantity). Kept, flagged, zero revenue.
Gift vouchers (gift_*) and DCGS* codes are products.

## 2. Metrics
- Line amount = Quantity x Price.
- Gross sales = sum of Sale rows.
- Refunds = absolute sum of Cancellation product rows, counted in the week the cancellation is dated (not the original sale week).
- Discounts = absolute sum of Discount rows.
- Net sales = Gross - Refunds - Discounts.
- Shipping charged, fees, manual adjustments: reported separately, never in product sales.
- Orders = distinct invoices with at least one Sale row. AOV = Gross / Orders.
- Units sold = sum of Quantity on Sale rows. Returned units shown separately.
- Customers = distinct known Customer IDs. Missing IDs are kept and the share is shown.
- Top products = by StockCode, net product sales. Display name = most frequent description on Sale rows.
- Weeks run Monday-Sunday by InvoiceDate.
- No profit anywhere: no cost data.

## 3. Data-quality policy
- Original upload is never modified. A cleaned copy is produced separately with an audit log.
- Exact duplicate rows: flagged, never auto-removed. User chooses; app shows revenue with and without.
- Suspicious values (very large quantity or amount, e.g. above the 99.9th percentile of Sale rows): flagged, never removed. Exact threshold tuned in Phase 2.
- Missing values are never invented.

## 4. Column-name aliases (case/space/underscore insensitive)
- invoice: Invoice, InvoiceNo, Invoice No, Order ID, Order Number
- product_id: StockCode, SKU, Product ID, Item Code
- description: Description, Product Name, Item, Title
- quantity: Quantity, Qty, Units
- date: InvoiceDate, Date, Order Date, Created At
- price: Price, UnitPrice, Unit Price, Item Price
- customer: Customer ID, CustomerID, Customer
- country: Country, Region, Ship Country
- optional: Category, Discount, Refund, Total/Amount (if supplied, validate against Quantity x Price, never trust blindly)
Ambiguous or missing required columns: ask the user to confirm the mapping in the UI.

