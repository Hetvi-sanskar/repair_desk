# Repair Desk

Repair service management app built on Frappe & ERPNext v16.

## Features

- **Core DocTypes**: `Device Category`, `Technician`, `Repair Desk Settings` (Single), `Repair Part` (Child Table), and `Repair Request` (Submittable).
- **Server & Client Validations**:
  - 10-digit Indian mobile number validation (`[6-9]\d{9}`).
  - Spare part `qty > 0`, `rate >= 0`, automatic row `amount` and `total_amount` calculation.
  - Defaults from `Repair Desk Settings` (`sla_hours`, `visit_charge`, `warranty_months`).
  - Automatic warranty check: recent `purchase_date` within `warranty_months` sets `In Warranty` with `visit_charge = 0`; older/empty dates set `Out of Warranty` with default `visit_charge`.
- **Workflow & Desk Productivity**:
  - **Add Part** dialog and **Assign Technician** button (suggests active technician with fewest pending requests for the selected `Device Category`).
  - Public **Book Repair** Web Form at `/book-repair`.
  - **Create Invoice** button on submitted Repair Requests to generate an ERPNext `Sales Invoice` (parts + `Visit Charge`).
  - **Job Card** Print Format with QR code (`repair_desk.qr.get_qr_code`).
- **Hourly SLA Alerts**:
  - `repair_desk.tasks.send_sla_alerts` runs hourly via `scheduler_events` to notify `Repair Desk Settings.alert_email` for overdue pending requests and marks `sla_alert_sent`.
- **Customer Feedback After Submit**:
  - `customer_rating` and `customer_feedback` (`allow_on_submit`) are editable only when `status == "Completed"` (enforced on both client and server via `validate` and `on_update_after_submit`).
- **Reports & Workspace**:
  - **Pending Repairs** Script Report with technician/status/late filters, Late indicator, and status bar chart.
  - **Technician Performance** Script Report showing `Assigned`, `Completed`, `Pending`, and `Late` counts per technician with chart.
  - **Repair Desk** Workspace with Number Cards (`Open Repair Requests`, `Completed Repairs`, `SLA Breached Repairs`), shortcuts, and module links.

## Installation

> Requires a Frappe v16 bench with `erpnext` installed.

```bash
cd ~/frappe/frappe-bench
bench get-app https://github.com/Hetvi-sanskar/repair_desk.git --branch feat/t20-final
bench --site <your-site> install-app repair_desk
bench --site <your-site> migrate
```

## Demo Flow

1. Open **Repair Desk Settings** and configure `SLA Hours` (e.g. `48`), `Visit Charge` (`200`), `Warranty Months` (`12`), and `Alert Email`.
2. Create **Device Category** records (e.g. `Mobile`, `AC`) and active **Technician** records linked to those skills.
3. Submit a booking from `/book-repair` (or create a **Repair Request** directly).
   - Recent `purchase_date` → `In Warranty`, `visit_charge = 0`.
   - Older `purchase_date` → `Out of Warranty`, `visit_charge = 200`.
4. Click **Assign Technician** and **Add Part**, then **Submit** the Repair Request.
5. Print using the **Job Card** print format to view the QR code.
6. Click **Create Invoice** to create the linked ERPNext `Sales Invoice`.
7. Update `Status` to `Completed` (allowed after submit), then add **Customer Rating** and **Customer Feedback**.
8. Open the **Repair Desk** workspace to view Number Cards, **Pending Repairs**, and **Technician Performance** reports.

## Running Tests

Always run tests on a dedicated test site (never on your primary site):

```bash
cd ~/frappe/frappe-bench
bench --site <test-site> set-config allow_tests true
bench --site <test-site> run-tests --doctype "Repair Request"
```

## License

MIT
