# Student Pocket Money Manager

A responsive student finance web app built with **Python, Flask, SQLite, HTML, CSS and JavaScript**.

## Features
- User registration and login with hashed passwords
- Private dashboard for each signed-in user
- Add income and expenses
- View and delete transaction history
- Set or update a monthly budget
- Category-wise financial report
- Update username, email and password
- Responsive layout for desktop, tablet and mobile

## Project structure
```text
STUDENT-POCKET-MONEY-MANAGER/
├── app.py
├── requirements.txt
├── pocket_money.db       # created automatically on first run; not committed
├── templates/
│   ├── base.html
│   ├── login.html
│   ├── signup.html
│   ├── dashboard.html
│   ├── transactions.html
│   ├── budget.html
│   ├── reports.html
│   ├── settings.html
│   └── 404.html
└── static/
    ├── css/style.css
    └── js/app.js
```

## Run locally (Windows / VS Code)
1. Install Python 3.
2. Extract the project ZIP and open the `STUDENT-POCKET-MONEY-MANAGER` folder in VS Code.
3. Open **Terminal → New Terminal**.
4. Create and activate a virtual environment:
   ```powershell
   py -m venv venv
   .\venv\Scripts\Activate.ps1
   ```
   If PowerShell blocks activation, use Command Prompt:
   ```bat
   venv\Scripts\activate.bat
   ```
5. Install dependencies:
   ```bash
   python -m pip install -r requirements.txt
   ```
6. Start the website:
   ```bash
   python app.py
   ```
7. Open **http://127.0.0.1:5000** in your browser.
8. Select **Create account**, register, then log in. The dashboard opens after successful login.

The database and its tables are created automatically. Do not open `login.html` directly; Flask serves the page and connects it to the backend routes.

## Login ↔ Signup ↔ Dashboard connection
- `/` redirects visitors to `/login` and signed-in users to `/dashboard`.
- The Login form submits username and password to `POST /login`.
- The Signup link opens `/signup`; the registration form submits to `POST /signup`.
- A successful signup saves a password hash in SQLite and redirects to `/login`.
- A successful login verifies the hash, stores the user's ID and username in the Flask session, and redirects to `/dashboard`.
- `login_required` protects all private pages. A visitor who is not logged in is redirected to `/login`.
- Logout clears the session and returns to the login page.

## Publish to GitHub
1. Create a new empty repository on GitHub.
2. Keep `.gitignore` in the project root. It prevents virtual environments, local databases and secrets from being uploaded.
3. In the VS Code terminal, run:
   ```bash
   git init
   git add .
   git commit -m "Initial Student Pocket Money Manager"
   git branch -M main
   git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
   git push -u origin main
   ```
   Replace the remote URL with your repository URL.

## Deployment / security notes
- For public hosting, set a strong random `SECRET_KEY` environment variable. Never publish real credentials or a production database.
- Use a production WSGI server (for example, Gunicorn) and HTTPS when deploying. Do not enable Flask debug mode on a public server.
- This project uses SQLite for a student demonstration. For a multi-user public production service, consider a managed database and backups.
