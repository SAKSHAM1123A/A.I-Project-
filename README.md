# Smart Traffic Web App

This project now runs as a browser-based web application instead of only inside the notebook.

## What it includes

- A Python backend that trains the traffic, bus, and metro models from the CSV files
- A browser UI served by the backend
- A SQLite database on the server that stores every prediction request and result
- Frontend to backend integration through JSON API endpoints

## Run in VS Code

1. Open the folder in VS Code.
2. Open a terminal in the project folder.
3. Activate the virtual environment:

```powershell
.\.venv\Scripts\Activate
```

4. Install dependencies if needed:

```powershell
pip install -r requirements.txt
```

5. Start the web app:

```powershell
python server.py
```

6. Open this address in your browser:

```text
http://127.0.0.1:8000
```

## Files

- `server.py`: local web server and API routes
- `smart_traffic/model_service.py`: notebook logic converted into reusable backend code
- `smart_traffic/database.py`: SQLite storage layer
- `web/`: browser UI
- `server_data/predictions.sqlite3`: created automatically on first run and stores prediction history
