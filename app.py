from flask import Flask, render_template, request, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
import pandas as pd
import matplotlib.pyplot as plt
import base64
from io import BytesIO
import datetime
import os

# --- CONFIGURATION ---
app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///finance.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# --- DATABASE MODEL ---
class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.String(10), nullable=False)  # YYYY-MM-DD
    amount = db.Column(db.Float, nullable=False)
    category = db.Column(db.String(80), nullable=False)
    type = db.Column(db.String(10), nullable=False) # 'Income' or 'Expense'
    description = db.Column(db.String(200), nullable=True)

# --- HELPER FUNCTIONS ---

def get_data_as_dataframe():
    """Fetches all transactions and converts them to a Pandas DataFrame for analysis."""
    transactions = Transaction.query.all()
    if not transactions:
        return pd.DataFrame(columns=['Date', 'Amount', 'Category', 'Type', 'Description'])
    
    data = [{
        'Date': t.date, 
        'Amount': t.amount, 
        'Category': t.category, 
        'Type': t.type, 
        'Description': t.description
    } for t in transactions]
    
    return pd.DataFrame(data)

def create_plot(df):
    """Generates a Base64 encoded image of the monthly spending plot."""
    if df.empty:
        return None
        
    df['Date'] = pd.to_datetime(df['Date'])
    df['Month'] = df['Date'].dt.to_period('M')

    monthly_summary = df.groupby(['Month', 'Type'])['Amount'].sum().unstack(fill_value=0)
    
    # CRITICAL FIX: Check if there is any data to plot after grouping
    if monthly_summary.empty:
        return None

    # Plotting using Matplotlib
    fig, ax = plt.subplots(figsize=(10, 5))
    monthly_summary.get('Expense', pd.Series(dtype=float)).plot(kind='bar', ax=ax, color='salmon', label='Expense')
    monthly_summary.get('Income', pd.Series(dtype=float)).plot(kind='bar', ax=ax, color='lightgreen', label='Income')
    
    ax.set_title('Monthly Income vs. Expense Trend')
    ax.set_xlabel('Month')
    ax.set_ylabel('Amount ($)')
    ax.legend()
    plt.xticks(rotation=45)
    plt.tight_layout()

    buf = BytesIO()
    plt.savefig(buf, format='png')
    buf.seek(0)
    plt.close(fig)

    return base64.b64encode(buf.read()).decode('utf-8')

# --- FLASK ROUTES ---

@app.route('/')
def index():
    df = get_data_as_dataframe()
    
    # Calculate key metrics
    total_income = df[df['Type'] == 'Income']['Amount'].sum()
    total_expense = df[df['Type'] == 'Expense']['Amount'].sum()
    net_balance = total_income - total_expense

    plot_url = create_plot(df)
    
    # Fetch entries for the table display (sorted by date)
    entries = Transaction.query.order_by(Transaction.date.desc()).all()
    
    return render_template('index.html', 
                           total_income=total_income, 
                           total_expense=total_expense, 
                           net_balance=net_balance,
                           plot_url=plot_url,
                           entries=entries
                           )

@app.route('/add', methods=['GET', 'POST'])
def add_entry():
    if request.method == 'POST':
        new_transaction = Transaction(
            date=request.form['date'],
            amount=float(request.form['amount']),
            category=request.form['category'],
            type=request.form['type'],
            description=request.form['description']
        )
        
        db.session.add(new_transaction)
        db.session.commit()
        
        return redirect(url_for('index'))
    
    today = datetime.date.today().isoformat()
    return render_template('add_entry.html', today=today)


@app.route('/delete/<int:id>', methods=['POST'])
def delete_entry(id):
    transaction_to_delete = Transaction.query.get_or_404(id)
    db.session.delete(transaction_to_delete)
    db.session.commit()
    
    return redirect(url_for('index'))


# --- INITIALIZATION BLOCK ---
with app.app_context():
    db.create_all()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)