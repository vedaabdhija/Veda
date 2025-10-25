Will it Rain on My Parade?
This is a web application for the NASA Space Apps Challenge. It provides long-range, probabilistic weather forecasts using a Python Flask backend and a pure HTML/CSS/JS frontend.

Project Structure
/backend: Contains the Flask server (app.py) and its dependencies (requirements.txt).

/frontend: Contains the user-facing application (index.html).

README.md: This file.

How to Run the Project
You need to run the backend server first, and then open the frontend file in your browser.

Prerequisites
Python 3.6+

pip (Python package installer)

Step 1: Run the Backend Server
Navigate to the backend directory:
Open your terminal or command prompt and change into the backend folder.

cd path/to/your/project/backend

(Recommended) Create and activate a virtual environment:
This keeps your project's dependencies isolated.

# For macOS/Linux
python3 -m venv venv
source venv/bin/activate

# For Windows
python -m venv venv
venv\Scripts\activate

Install the required packages:
Use pip to install Flask and Flask-Cors from the requirements.txt file.

pip install -r requirements.txt

Start the Flask server:
Run the app.py script.

python app.py

You should see output indicating that the server is running, something like:
* Running on http://127.0.0.1:5000

Leave this terminal window open! This is your server. If you close it, the backend will stop.

Step 2: Run the Frontend Application
Open the HTML file:
Navigate to the frontend folder on your computer.

Double-click the index.html file. This will open it in your default web browser.

Step 3: Use the Application
You can now use the application in your browser. When you click "Predict Weather", the frontend will send a request to your locally running backend server and display the results.