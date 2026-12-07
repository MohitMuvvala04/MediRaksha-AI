# MediRaksha AI 💊
### AI-Powered Healthcare Medicine Supply & Inventory Intelligence Platform

MediRaksha AI is an intelligent healthcare inventory management platform designed to improve medicine availability, reduce expiry-related wastage, and support efficient medicine distribution across healthcare facilities.

The platform uses predictive analytics and intelligent decision-support engines to identify potential stockouts, forecast medicine expiry risks, recommend inventory redistribution, and generate procurement recommendations.

---

## 🌟 Key Features

### 1. Stockout Prediction Engine
- Monitors medicine inventory across healthcare facilities.
- Calculates average daily medicine consumption.
- Estimates available stock days.
- Predicts potential stockout dates.
- Classifies inventory risks as SAFE, WARNING, and CRITICAL.

### 2. Expiry Intelligence Engine
- Analyses batch-level medicine inventory.
- Identifies medicines approaching expiry.
- Highlights expiry risks.
- Estimates potential medicine wastage.

### 3. Intelligent Redistribution Engine
- Identifies facilities with surplus inventory.
- Matches donor facilities with facilities experiencing shortages.
- Recommends medicine transfer quantities.
- Considers transportation distance, estimated travel time, and remaining shelf life.
- Supports transfer proposal management.

### 4. Procurement Recommendation Engine
- Identifies potential medicine procurement requirements.
- Uses inventory and demand information to support purchasing decisions.

### 5. Demand Forecasting
- Analyses historical medicine consumption.
- Generates demand forecasts to support inventory planning.

### 6. Role-Based Access Control
Supports different user roles:
- District Administrator
- District Pharmacist
- Facility Pharmacist
- Procurement Officer

### 7. Dashboard & Analytics
- Healthcare facility statistics.
- Medicine inventory overview.
- Stockout risk summaries.
- Expiry intelligence.
- Redistribution and procurement insights.

---

## 🛠️ Technology Stack

| Component | Technologies |
|---|---|
| Frontend | React.js, Vite |
| Backend | Python, FastAPI |
| Database | PostgreSQL |
| Database Hosting | Neon |
| Authentication | JWT |
| Password Security | Argon2 |
| Frontend Deployment | Vercel |
| Backend Deployment | Render |
| Version Control | Git, GitHub |

---

## 🏗️ System Architecture

```text
                 Healthcare Users
                        |
                        v
              React.js Frontend
                  (Vercel)
                        |
                   HTTPS API
                        |
                        v
                FastAPI Backend
                   (Render)
                        |
          +-------------+-------------+
          |             |             |
          v             v             v
      Stockout       Expiry       Redistribution
       Engine        Engine          Engine
          |             |             |
          +-------------+-------------+
                        |
                        v
                 PostgreSQL
                    (Neon)
                        |
                        v
              Healthcare Inventory
                 & Analytics Data
```

---

## 🚀 Live Deployment

| Component | Deployment |
|---|---|
| Frontend | https://frontend-kohl-five-18.vercel.app |
| Backend | https://mediraksha-backend-new.onrender.com |
| API Health Check | https://mediraksha-backend-new.onrender.com/api/health |

---

## ⚙️ Local Installation

### Prerequisites

- Python 3.10+
- Node.js and npm
- Git
- PostgreSQL database

### 1. Clone the Repository

```bash
git clone https://github.com/MohitMuvvala04/MediRaksha-AI.git
cd MediRaksha-AI
```

### 2. Backend Setup

```bash
cd backend
python -m venv venv
```

Activate the virtual environment on Windows:

```powershell
.\venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create a `.env` file using the following configuration as a reference:

```env
DATABASE_URL=your_postgresql_connection_string
JWT_SECRET_KEY=your_secure_secret_key
```

Configure any additional environment variables required by the application.

### 3. Database Setup

Initialize the database tables:

```bash
python create_tables.py
```

If you are setting up a fresh database, use the project's data migration and user-seeding scripts as appropriate.

### 4. Start the Backend

```bash
uvicorn app.main:app --reload
```

Backend development server:

```text
http://127.0.0.1:8000
```

### 5. Frontend Setup

Open another terminal:

```bash
cd frontend
npm install
```

Create a `.env` file:

```env
VITE_API_URL=http://127.0.0.1:8000
```

Start the frontend:

```bash
npm run dev
```

Open the local frontend URL displayed in your terminal.

---

## 🔐 Security

- JWT-based authentication.
- Role-based access control.
- Argon2 password hashing.
- Environment-based configuration.
- HTTPS communication in production.
- Secrets and database credentials are not stored in the public repository.

---

## 📊 Project Data

The development environment includes simulated healthcare inventory data representing facilities and medicine supply operations in the Vijayawada / NTR District region.

The simulated dataset includes:
- Healthcare facility reference data.
- Medicine reference data.
- Historical consumption records.
- Batch-level inventory and expiry information.
- Stockout predictions.
- Expiry intelligence.
- Redistribution proposals.
- Procurement recommendations.
- Demand forecasts.

**Note:** The simulated dataset is intended for demonstration and evaluation. It should not be interpreted as live government or hospital inventory data.

---

## 🎯 Project Objective

MediRaksha AI aims to support healthcare supply-chain efficiency through predictive inventory intelligence and data-driven decision-making.

Its primary objectives are:

- Reduce medicine stockout risks.
- Minimize expiry-related wastage.
- Improve medicine redistribution.
- Support informed procurement planning.
- Improve visibility into healthcare inventory operations.

---

## 👨‍💻 Developer

**Mohit Muvvala**

- GitHub: https://github.com/MohitMuvvala04
- LinkedIn: https://www.linkedin.com/in/mohith-muvvala/

---

## 📄 License

This project is developed for educational, demonstration, and evaluation purposes.
