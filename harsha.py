import streamlit as st
import mysql.connector
from mysql.connector import errorcode
import hashlib
from datetime import datetime
import pandas as pd

# --- Configuration ---
DB_CONFIG = {
    "host": "localhost",  # Change this if your MySQL host is different
    "user": "root",       # Change to your MySQL username
    "password": "your_mysql_password", # IMPORTANT: Change to your MySQL password
    "database": "query_db"
}
# --------------------

# --- Helper Functions for Database and Security ---

def get_db_connection():
    """Establishes and returns a MySQL database connection."""
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        return conn
    except mysql.connector.Error as err:
        st.error(f"Database Connection Error: {err}")
        st.stop()
        return None

def hash_password(password):
    """Hashes the password securely using SHA-256."""
    return hashlib.sha256(password.encode()).hexdigest()

def initialize_database():
    """Creates the necessary tables if they don't exist."""
    conn = None
    try:
        # Connect without specifying a database first, to ensure the DB exists
        temp_config = DB_CONFIG.copy()
        temp_db_name = temp_config.pop("database")
        conn = mysql.connector.connect(**temp_config)
        cursor = conn.cursor()

        # Create database if it doesn't exist
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {temp_db_name}")
        cursor.close()
        conn.close()

        # Connect with the database
        conn = get_db_connection()
        cursor = conn.cursor()

        # 1. Create users table (for Login System)
        USERS_TABLE = """
        CREATE TABLE IF NOT EXISTS users (
            username VARCHAR(50) PRIMARY KEY,
            hashed_password TEXT NOT NULL,
            role VARCHAR(10) NOT NULL
        )
        """
        cursor.execute(USERS_TABLE)

        # 2. Create queries table (for Query Management)
        QUERIES_TABLE = """
        CREATE TABLE IF NOT EXISTS queries (
            query_id INT AUTO_INCREMENT PRIMARY KEY,
            email VARCHAR(100),
            mobile_number VARCHAR(15),
            query_heading VARCHAR(255) NOT NULL,
            query_description TEXT NOT NULL,
            query_created_time DATETIME NOT NULL,
            status VARCHAR(10) NOT NULL,
            query_closed_time DATETIME NULL
        )
        """
        cursor.execute(QUERIES_TABLE)

        conn.commit()
        cursor.close()
        conn.close()
        st.success("Database and tables initialized successfully!")

    except mysql.connector.Error as err:
        st.error(f"Failed to initialize database: {err}")
    finally:
        if conn and conn.is_connected():
            conn.close()

# --- Main Project Functions (The 3-Step Approach) ---

## 1. Login System (Client & Support Team)
def login_page():
    """Handles user registration and login."""
    st.title("🔐 Client Query Management - Login")
    st.subheader("Login or Register")

    # Initialize Session State
    if 'logged_in' not in st.session_state:
        st.session_state['logged_in'] = False
        st.session_state['role'] = None
        
    if st.session_state.logged_in:
        # If already logged in, show a message and a logout button
        st.success(f"Logged in as {st.session_state.role} ({st.session_state.username})")
        if st.button("Logout"):
            st.session_state.logged_in = False
            st.session_state.role = None
            st.session_state.username = None
            st.rerun()
        return # Stop execution of the login page

    tab1, tab2 = st.tabs(["Login", "Register"])

    with tab1:
        with st.form("login_form"):
            login_user = st.text_input("Username (Login)", key="login_user")
            login_pass = st.text_input("Password (Login)", type="password", key="login_pass")
            submit_login = st.form_submit_button("Log In")

            if submit_login:
                conn = get_db_connection()
                cursor = conn.cursor(dictionary=True)
                hashed_pass = hash_password(login_pass)

                query = "SELECT username, role, hashed_password FROM users WHERE username = %s AND hashed_password = %s"
                cursor.execute(query, (login_user, hashed_pass))
                user = cursor.fetchone()

                if user:
                    st.session_state.logged_in = True
                    st.session_state.role = user['role']
                    st.session_state.username = user['username']
                    st.success(f"Login successful! Redirecting to {user['role']} dashboard.")
                    st.rerun()
                else:
                    st.error("Invalid Username or Password.")
                conn.close()

    with tab2:
        with st.form("register_form"):
            reg_user = st.text_input("Username (Register)", key="reg_user")
            reg_pass = st.text_input("Password (Register)", type="password", key="reg_pass")
            reg_role = st.selectbox("Role", ['Client', 'Support'], key="reg_role")
            submit_register = st.form_submit_button("Register")

            if submit_register:
                conn = get_db_connection()
                cursor = conn.cursor()
                try:
                    hashed_pass = hash_password(reg_pass)
                    insert_query = "INSERT INTO users (username, hashed_password, role) VALUES (%s, %s, %s)"
                    cursor.execute(insert_query, (reg_user, hashed_pass, reg_role))
                    conn.commit()
                    st.success(f"User **{reg_user}** registered successfully as a **{reg_role}**! You can now log in.")
                except mysql.connector.Error as err:
                    if err.errno == errorcode.ER_DUP_ENTRY:
                        st.error("Username already exists. Please choose another.")
                    else:
                        st.error(f"Registration failed: {err}")
                finally:
                    conn.close()

## 2. Query Insertion Page (Client Side)
def client_page():
    """Allows clients to submit new queries."""
    st.title("📝 Client Query Submission")
    st.subheader(f"Welcome, {st.session_state.username} (Client)")

    with st.form("query_form"):
        st.write("Submit a new support query below:")
        email = st.text_input("Email ID", max_chars=100)
        mobile = st.text_input("Mobile Number", max_chars=15)
        heading = st.text_input("Query Heading", max_chars=255)
        description = st.text_area("Query Description")
        
        submit_query = st.form_submit_button("Submit Query")

        if submit_query:
            if not all([email, mobile, heading, description]):
                st.error("Please fill in all the required fields.")
                return

            conn = get_db_connection()
            cursor = conn.cursor()
            
            # Auto-generated fields
            created_time = datetime.now()
            status = "Open"
            
            insert_query = """
            INSERT INTO queries 
            (email, mobile_number, query_heading, query_description, query_created_time, status, query_closed_time) 
            VALUES (%s, %s, %s, %s, %s, %s, NULL)
            """
            try:
                cursor.execute(insert_query, (email, mobile, heading, description, created_time, status))
                conn.commit()
                st.success("Your query has been submitted successfully! Status: **Open**")
            except mysql.connector.Error as err:
                st.error(f"Failed to submit query: {err}")
            finally:
                conn.close()

## 3. Query Management Page (Support Team Side)
def support_dashboard():
    """Dashboard for support team to view, filter, and close queries."""
    st.title("⚙️ Support Team Dashboard")
    st.subheader(f"Welcome, {st.session_state.username} (Support)")

    conn = get_db_connection()
    if conn:
        # --- Query Filtering and Display ---
        
        # Fetch all data
        query = "SELECT query_id, email, mobile_number, query_heading, query_description, query_created_time, status, query_closed_time FROM queries ORDER BY query_created_time DESC"
        df = pd.read_sql(query, conn)
        
        # Filtering options
        filter_status = st.selectbox("Filter by Status", ["All", "Open", "Closed"], index=1)
        
        filtered_df = df
        if filter_status != "All":
            filtered_df = df[df['status'] == filter_status]

        st.metric(label="Total Queries", value=df.shape[0])
        st.metric(label=f"{filter_status} Queries", value=filtered_df.shape[0])

        st.markdown("### Query List")
        # Display the DataFrame
        st.dataframe(filtered_df, use_container_width=True, hide_index=True)
        
        conn.close()

        # --- Query Closure Functionality ---
        if filter_status == "Open" and not filtered_df.empty:
            st.markdown("### Close an Open Query")
            
            # Create a list of open query IDs
            open_query_ids = filtered_df['query_id'].tolist()
            
            with st.form("close_query_form"):
                query_to_close = st.selectbox("Select Query ID to Close", options=open_query_ids)
                submit_close = st.form_submit_button("Close Query")

                if submit_close and query_to_close:
                    close_query(query_to_close)

def close_query(query_id):
    """Updates the status of a specific query to 'Closed'."""
    conn = get_db_connection()
    if conn:
        cursor = conn.cursor()
        closed_time = datetime.now()
        
        update_query = "UPDATE queries SET status = 'Closed', query_closed_time = %s WHERE query_id = %s"
        try:
            cursor.execute(update_query, (closed_time, query_id))
            conn.commit()
            st.success(f"Query ID **{query_id}** successfully closed at {closed_time.strftime('%Y-%m-%d %H:%M:%S')}!")
            # Rerun to refresh the dashboard
            st.rerun()
        except mysql.connector.Error as err:
            st.error(f"Error closing query: {err}")
        finally:
            conn.close()


# --- Main Application Logic ---

def main():
    """Runs the main application flow."""
    st.set_page_config(page_title="Query Management System", layout="wide")
    
    st.sidebar.title("App Navigation")

    # Initial setup step (can be removed after first successful run)
    if st.sidebar.button("Setup/Initialize Database"):
        initialize_database()

    # --- Login/Session Check ---
    if 'logged_in' not in st.session_state:
        st.session_state['logged_in'] = False

    if not st.session_state.logged_in:
        login_page()
    else:
        # User is logged in, show the appropriate page based on role
        if st.session_state.role == 'Client':
            client_page()
        elif st.session_state.role == 'Support':
            support_dashboard()
        
        # Add logout button to sidebar for convenience
        if st.sidebar.button("Logout"):
            st.session_state.logged_in = False
            st.session_state.role = None
            st.session_state.username = None
            st.rerun()

if __name__ == '__main__':
    main()
