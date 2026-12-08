💰 ELF Finance Tracker

ELF Finance Tracker is a desktop-based personal finance management application designed to help users manage their finances in one place. It provides tools to track bank accounts, monitor income and expenses, manage financial categories, keep track of loans and liabilities, and automate recurring transactions.

Built using Python, PyQt6, and SQLite, the application provides a clean graphical interface with a local database for storing and managing financial records.

✨ Features
1. Dashboard
Get an overview of your financial activities.
View important account and transaction information.
Quickly add new transactions.
2. Account Management
Add and manage multiple bank accounts.
Store account details such as bank name, account number, account type, and balance.
Automatically calculate updated account balances based on transactions.
3. Transaction Management
Record income, expenses, and transfers.
Add transaction descriptions, dates, and categories.
Search and filter transactions.
Delete transactions when required.
4. Category Management
Create custom financial categories.
Organize income and expenses.
Manage categories according to your requirements.
5. Loan & Liability Tracking
Record loans and liabilities.
Calculate monthly instalments (EMI).
Generate loan repayment schedules.
Track principal and interest payments.
Monitor outstanding balances and upcoming payments.
Record partial or full loan payments.
6. Recurring Transactions (Autopay)
Schedule recurring income, expenses, and transfers.
Supports daily, weekly, monthly, quarterly, and yearly frequencies.
Automatically records transactions when they become due.
Pause, resume, or delete recurring payment schedules.
View upcoming payments and estimated monthly amounts.

Note: Autopay automatically records transactions within the application. It does not initiate actual bank transfers.

🛠️ Technologies Used
Technology	Purpose
Python	Core programming language
PyQt6	Desktop graphical user interface
SQLite	Local database management
SQL	Database queries and operations
Python datetime	Date and payment schedule calculations
📁 Project Structure
text
ELF_finance_tracker/
│
├── app.py             # Main desktop application and UI
├── backend.py         # Database operations and financial logic
├── schema.py          # Database schema and initialization
├── liabilities.py     # Loan and liability management
├── recurring.py       # Recurring transaction management
├── database.db        # SQLite database
│
├── ver0.1/            # Earlier project version
└── README.md          # Project documentation

⚙️ Installation & Setup
Prerequisites
Python 3.9 or above
pip (Python package manager)
Step 1: Clone the Repository
bash
git clone https://github.com/noeluvathingal/ELF_finance_tracker.git

Step 2: Navigate to the Project Directory
bash
cd ELF_finance_tracker

Step 3: Create a Virtual Environment (Recommended)
bash
python -m venv venv


Activate the environment:

Windows:

bash
venv\Scripts\activate


Linux / macOS:

bash
source venv/bin/activate

Step 4: Install Dependencies
bash
pip install PyQt6

Step 5: Run the Application
bash
python app.py


The ELF Finance Tracker desktop application should now launch.

🗄️ Database

The application uses SQLite for local data storage.

The database manages:

Bank accounts
Financial categories
Income and expense transactions
Recurring transactions
Loans and liabilities
Loan repayment records

The database is initialized automatically when the application starts.

Important: Keep a backup of database.db to avoid losing your financial records. Do not upload real or sensitive financial information to public repositories.

🤖 AI Assistance & Acknowledgements

AI tools were used as a supporting resource during the development of this project.

AI assistance helped with areas such as:

Understanding programming concepts and implementation approaches.
Exploring solutions to coding problems and debugging issues.
Improving code structure and readability.
Assisting with technical explanations and project documentation.

The AI-generated suggestions were reviewed and adapted as part of the development process. The project reflects my own implementation, learning, testing, and development efforts, with AI serving as an additional assistance tool.

🚀 Future Improvements

Some possible improvements for future versions include:

Financial reports and interactive visualizations.
Monthly and yearly expense analytics.
Data export to CSV and Excel.
Improved budgeting and savings goals.
Enhanced database backup and restore functionality.
More advanced financial insights.
👨‍💻 Author

Noel Uvathingal

GitHub: @noeluvathingal

📄 License

This project is available for educational and personal use. Please check the repository for applicable licensing information.

⭐ If you find this project interesting, consider giving the repository a star!