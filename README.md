🚦 **Smart Traffic Intelligence Hub**

Multimodal Mobility Prediction Web Application

📌 **Overview**


The Smart Traffic Intelligence Hub is a full-stack, browser-based web application designed to predict urban mobility demand across multiple transport systems.
It transforms a machine learning prototype into a production-style software system capable of forecasting:

🚗 Road traffic volume

🚌 Bus passenger demand

🚇 Metro ridership

By integrating machine learning, backend APIs, and a responsive frontend, the platform provides a centralized dashboard for mobility analysis and planning.

🎯 **Key Features**

⚙️ End-to-End ML Pipeline – Automatically loads datasets, trains models, and serves predictions

📊 Multimodal Predictions – Traffic, Bus, and Metro forecasting in one dashboard

🌐 Browser-Based UI – Clean, responsive interface with real-time updates

🗄️ Persistent Storage – SQLite database logs every prediction

🔁 Model Caching – Optimized startup using serialized models

📜 Prediction History – View past predictions dynamically

🏗️ System Architecture
3-Tier Architecture

**1. Presentation Layer (Frontend)**

index.html – Structure

styles.css – UI/UX styling

app.js – State management, API calls, rendering


**2. Application Layer (Backend)**

server.py – Python HTTP server

Handles routing, validation, and ML inference

**3. Data & Model Layer**

model_service.py – Data loading, preprocessing, training, inference
database.py – SQLite operations

🧠 **Tech Stack**
Domain	Technologies

Backend	Python (http.server)

Machine Learning	scikit-learn, Pandas, NumPy

Frontend	HTML5, CSS3, Vanilla JS

Database	SQLite3

📊**Machine Learning Models**

All models use:

RandomForestRegressor

n_estimators = 30

random_state = 42

🚗 **Traffic Prediction**

**Inputs:**

Hour, Weekday, Month

Temperature, Rain, Event

Road Type

**Output:**

Traffic Volume (Vehicles/Hour)

🚌 Bus Demand Prediction

**Inputs:**

Hour, Weekday, Month

Rain Indicator

Capacity, Vehicles

Route ID

**Output:**

Passenger Count

🚇 Metro Ridership Prediction

Inputs:

Weekday, Month
Distance, Fare
Ticket Type

Output:

Passenger Volume

🔄 **Application Workflow****

Server initializes and loads/caches models

Frontend fetches metadata

User submits prediction form

Request sent via API

Backend processes input & runs model

Result stored in SQLite

UI updates with prediction + history

🔌 **API Endpoints**

GET Endpoints

Endpoint	Description

/	Main UI

/static/<file>	Static assets

/api/metadata	Dropdown data

/api/history?limit=20	Prediction history

/health	Server status

POST Endpoints

🚗 **Traffic**

POST /api/predict/traffic
{
  "hour": 18,
  "weekday": 4,
  "month": 11,
  "temperature": 28,
  "is_raining": 0,
  "is_event": 1,
  "road_type": "Arterial"
}
🚌 Bus
POST /api/predict/bus
{
  "hour": 9,
  "weekday": 0,
  "month": 11,
  "is_raining": 0,
  "capacity": 45,
  "vehicles": 6,
  "route": "DTC_534"
}
🚇 Metro
POST /api/predict/metro
{
  "weekday": 0,
  "month": 11,
  "distance_km": 12.5,
  "fare": 40,
  "ticket_type": "Single"
}
🗄️ Database
Engine: SQLite
Location: server_data/predictions.sqlite3

Schema Fields:

id
created_at
mode
summary
input_json
prediction_value
unit
🖥️ UI Highlights
⚡ Real-time server health indicator
🧭 Tab-based navigation (Traffic / Bus / Metro)
📈 Instant prediction display
📜 Dynamic history panel

**📁 Project Structure**
A.I project/
│-- server.py
│-- requirements.txt
│-- README.md
│-- FINAL_PROJECT_DOCUMENTATION.md
│-- datasets (.csv)
│-- smart_traffic/
│   ├── model_service.py
│   ├── database.py
│-- static/
│   ├── index.html
│   ├── styles.css
│   ├── app.js
│-- server_data/
│   ├── predictions.sqlite3
│-- smart_traffic_cache.pkl
⚙️ Installation & Setup
# Activate virtual environment
.\.venv\Scripts\Activate

# Install dependencies
python -m pip install -r requirements.txt

# Run server
python server.py --port 8000

🌐 Open in browser:

http://127.0.0.1:8000
⚠️ Limitations
⏳ Initial startup delay (model training)
🔐 No authentication system
🧪 No automated testing yet
⚙️ Some features are internally managed (not user-controlled)
🚀 Future Improvements
☁️ Cloud deployment (FastAPI / Docker)
📊 Data visualization dashboards
📂 Upload new datasets dynamically
🔁 CI/CD + automated testing
🧾 Conclusion

This project successfully bridges the gap between machine learning experimentation and real-world application development.

It demonstrates how to build a scalable, end-to-end predictive system combining:

Data processing
ML modeling
Backend APIs
Persistent storage
Interactive UI
