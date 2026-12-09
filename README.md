# Vault Expense Tracker — Full Stack

A full-stack expense tracker built with React + TypeScript + Vite, Java 21 + Spring Boot, Spring Data JPA, Spring Security JWT, and MySQL.

## Requirements
- Node.js 20+
- Java 21
- Maven 3.9+
- MySQL 8+

## 1. Database
Create a MySQL database (or let Docker Compose create it):
```sql
CREATE DATABASE vault_expense;
```

## 2. Backend
```bash
cd backend
# Set DB credentials if needed:
# Windows PowerShell:
$env:DB_USERNAME="root"; $env:DB_PASSWORD="your_password"; $env:JWT_SECRET="change-this-to-a-long-secret-key-at-least-32-characters"
# macOS/Linux:
export DB_USERNAME=root DB_PASSWORD=your_password
export JWT_SECRET="change-this-to-a-long-secret-key-at-least-32-characters"
mvn spring-boot:run
```
Backend: http://localhost:8080
Swagger/OpenAPI: http://localhost:8080/swagger-ui.html

## 3. Frontend
```bash
cd frontend
npm install
npm run dev
```
Frontend: http://localhost:5173

## Demo flow
1. Register a user.
2. Sign in.
3. Add income and expense transactions.
4. Create monthly category budgets.
5. Use the dashboard, reports, search, filters and CSV export.

## API overview
- `POST /api/auth/register`, `POST /api/auth/login`
- `GET /api/dashboard/summary?month=YYYY-MM`
- `GET|POST /api/transactions`
- `PUT|DELETE /api/transactions/{id}`
- `GET|POST /api/budgets?month=YYYY-MM`
- `PUT|DELETE /api/budgets/{id}`
- `GET /api/reports/categories?month=YYYY-MM`

All `/api/**` endpoints except `/api/auth/**` require `Authorization: Bearer <token>`.
Each user's data is isolated by the authenticated user ID.

## Notes
- Change `JWT_SECRET` before deployment. Do not use the sample secret in production.
- CORS currently allows the Vite development origin `http://localhost:5173`.
- For production, serve the frontend over HTTPS and configure a production origin.
