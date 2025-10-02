# -*- coding: utf-8 -*-
"""
REAL ESTATE CRM API WITH AUTHENTICATION
Simplified Task Management Version
"""

# ==================== IMPORTS ====================
from flask import Flask, request, jsonify, send_from_directory, g, abort
import sqlite3
import hashlib
import secrets
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, request, jsonify, send_from_directory, g, abort
from flask_cors import CORS, cross_origin  # ADD THIS LINE
import os  # <--- ADD THIS LINE
import logging  # <--- ADD THIS LINE

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
CORS(app, supports_credentials=True, origins=['http://localhost:8000'])
# ==================== DATABASE SETUP ====================
def get_db_connection():
    conn = sqlite3.connect('crm_database.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_database():
    """Initialize the database with proper schema"""
    conn = get_db_connection()
    
    # Create users table
    conn.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT DEFAULT 'agent',
            created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_login TIMESTAMP,
            is_active INTEGER DEFAULT 1
        )
    ''')
    
    # Create contacts table
    conn.execute('''
        CREATE TABLE IF NOT EXISTS contacts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            phone TEXT,
            category TEXT,
            company TEXT,
            budget TEXT,
            preferred_location TEXT,
            notes TEXT,
            status TEXT DEFAULT 'New',
            created_by INTEGER,
            created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (created_by) REFERENCES users (id)
        )
    ''')
    
    # Create sessions table
    conn.execute('''
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            token TEXT UNIQUE NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMP NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    
    # Create tasks table (SIMPLIFIED - contact-centric)
    conn.execute('''
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            contact_id INTEGER NOT NULL,
            created_by INTEGER NOT NULL,
            priority TEXT DEFAULT 'Medium',
            status TEXT DEFAULT 'Pending',
            due_date TIMESTAMP,
            created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (contact_id) REFERENCES contacts (id),
            FOREIGN KEY (created_by) REFERENCES users (id)
        )
    ''')
    app.config.update(
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=False,  # Set to True in production with HTTPS
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_DOMAIN=None
)
    # Add default admin user
    password_hash = hashlib.sha256('password123'.encode()).hexdigest()
    conn.execute('''
        INSERT OR IGNORE INTO users (name, email, password_hash, role, is_active)
        VALUES (?, ?, ?, ?, ?)
    ''', ('Admin User', 'admin@example.com', password_hash, 'admin', 1))
    
    # Add sample agent users
    conn.execute('''
        INSERT OR IGNORE INTO users (name, email, password_hash, role, is_active)
        VALUES (?, ?, ?, ?, ?)
    ''', ('John Agent', 'john@example.com', password_hash, 'agent', 1))
    
    conn.execute('''
        INSERT OR IGNORE INTO users (name, email, password_hash, role, is_active)
        VALUES (?, ?, ?, ?, ?)
    ''', ('Sarah Agent', 'sarah@example.com', password_hash, 'agent', 1))
    
    # Add sample contacts
    conn.execute('''
        INSERT OR IGNORE INTO contacts (name, email, phone, category, company, created_by)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', ('Alice Buyer', 'alice@example.com', '555-0101', 'Buyer', 'Tech Corp', 1))
    
    conn.execute('''
        INSERT OR IGNORE INTO contacts (name, email, phone, category, company, created_by)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', ('Bob Seller', 'bob@example.com', '555-0102', 'Seller', 'Real Estate Inc', 2))
    
    conn.execute('''
        INSERT OR IGNORE INTO contacts (name, email, phone, category, company, created_by)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', ('Charlie Lead', 'charlie@example.com', '555-0103', 'Lead', 'Startup Co', 3))
    
    # Add sample tasks (contact-centric)
    conn.execute('''
        INSERT OR IGNORE INTO tasks (title, description, contact_id, created_by, priority, status, due_date)
        VALUES (?, ?, ?, ?, ?, ?, datetime('now', '+7 days'))
    ''', ('Follow up with Alice Buyer', 'Discuss property preferences and budget', 1, 1, 'High', 'Pending'))
    
    conn.execute('''
        INSERT OR IGNORE INTO tasks (title, description, contact_id, created_by, priority, status, due_date)
        VALUES (?, ?, ?, ?, ?, ?, datetime('now', '+3 days'))
    ''', ('Schedule property viewing', 'Show downtown condo to Bob Seller', 2, 2, 'Medium', 'In Progress'))
    
    conn.execute('''
        INSERT OR IGNORE INTO tasks (title, description, contact_id, created_by, priority, status, due_date)
        VALUES (?, ?, ?, ?, ?, ?, datetime('now', '+1 days'))
    ''', ('Send contract documents', 'Email purchase agreement to Charlie Lead', 3, 3, 'Urgent', 'Pending'))
    
    conn.commit()
    conn.close()
    print("✅ Database initialized successfully!")

def init_database():
    """Main database initialization function"""
    init_database()
    print("🎉 Database initialization completed!")

# ==================== AUTHENTICATION DECORATORS ====================
def require_auth(f):
    """Decorator to require authentication for endpoints"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        session_token = request.cookies.get('session_token')
        
        if not session_token:
            return jsonify({'success': False, 'error': 'Authentication required'}), 401
        
        conn = get_db_connection()
        user = conn.execute(
            'SELECT users.* FROM users JOIN sessions ON users.id = sessions.user_id WHERE sessions.token = ? AND sessions.expires_at > datetime("now")',
            (session_token,)
        ).fetchone()
        conn.close()
        
        if not user:
            return jsonify({'success': False, 'error': 'Invalid or expired session'}), 401
        
        g.current_user = dict(user)
        return f(*args, **kwargs)
    
    return decorated_function

def require_admin(f):
    """Decorator to require admin privileges"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not hasattr(g, 'current_user'):
            return jsonify({'success': False, 'error': 'Authentication required'}), 401
        
        if g.current_user.get('role') != 'admin':
            return jsonify({'success': False, 'error': 'Admin privileges required'}), 403
        
        return f(*args, **kwargs)
    return decorated_function

# ==================== TASK MANAGEMENT API ENDPOINTS ====================
@app.route('/api/tasks', methods=['GET'])
@require_auth
def get_tasks():
    """Get tasks - admin sees all, agents see only their contact's tasks"""
    try:
        conn = get_db_connection()
        
        if g.current_user['role'] == 'admin':
            tasks = conn.execute('''
                SELECT t.*, c.name as contact_name, u.name as agent_name
                FROM tasks t 
                JOIN contacts c ON t.contact_id = c.id 
                JOIN users u ON c.created_by = u.id
                ORDER BY t.due_date ASC
            ''').fetchall()
        else:
            tasks = conn.execute('''
                SELECT t.*, c.name as contact_name
                FROM tasks t 
                JOIN contacts c ON t.contact_id = c.id 
                WHERE c.created_by = ?
                ORDER BY t.due_date ASC
            ''', (g.current_user['id'],)).fetchall()
        
        conn.close()
        tasks_list = [dict(task) for task in tasks]
        
        return jsonify({
            'success': True,
            'data': tasks_list,
            'count': len(tasks_list)
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Failed to fetch tasks: {str(e)}'
        }), 500

@app.route('/api/tasks', methods=['POST'])
@require_auth
def create_task():
    """Create a new task for a contact"""
    try:
        data = request.get_json()
        
        required = ['title', 'contact_id']
        for field in required:
            if not data.get(field):
                return jsonify({
                    'success': False,
                    'error': f'Missing required field: {field}'
                }), 400
        
        conn = get_db_connection()
        
        # Verify contact belongs to user (unless admin)
        if g.current_user['role'] != 'admin':
            contact = conn.execute(
                'SELECT * FROM contacts WHERE id = ? AND created_by = ?',
                (data['contact_id'], g.current_user['id'])
            ).fetchone()
            if not contact:
                return jsonify({'success': False, 'error': 'Contact not found or access denied'}), 403
        
        # Insert task
        conn.execute('''
            INSERT INTO tasks (title, description, contact_id, created_by, priority, status, due_date)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            data['title'],
            data.get('description', ''),
            data['contact_id'],
            g.current_user['id'],
            data.get('priority', 'Medium'),
            data.get('status', 'Pending'),
            data.get('due_date')
        ))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'message': 'Task created successfully!'
        }), 201
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Failed to create task: {str(e)}'
        }), 500

@app.route('/api/contacts/<int:contact_id>/tasks', methods=['GET'])
@require_auth
def get_contact_tasks(contact_id):
    """Get tasks for a specific contact"""
    try:
        conn = get_db_connection()
        
        # Verify contact exists and user has permission
        if g.current_user['role'] == 'admin':
            contact = conn.execute('SELECT * FROM contacts WHERE id = ?', (contact_id,)).fetchone()
        else:
            contact = conn.execute(
                'SELECT * FROM contacts WHERE id = ? AND created_by = ?',
                (contact_id, g.current_user['id'])
            ).fetchone()
            
        if not contact:
            return jsonify({'success': False, 'error': 'Contact not found'}), 404
        
        # Get tasks for this contact
        tasks = conn.execute('''
            SELECT t.* 
            FROM tasks t 
            WHERE t.contact_id = ?
            ORDER BY t.due_date ASC
        ''', (contact_id,)).fetchall()
        
        conn.close()
        
        return jsonify({
            'success': True,
            'data': [dict(task) for task in tasks],
            'count': len(tasks)
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Failed to fetch contact tasks: {str(e)}'
        }), 500
# ==================== CONTACT MANAGEMENT ENDPOINTS ====================
@app.route('/api/contacts', methods=['POST'])
@require_auth
def create_contact():
    """Create a new contact"""
    try:
        data = request.get_json()
        
        # Required fields
        required = ['name', 'email', 'phone']
        for field in required:
            if not data.get(field):
                return jsonify({
                    'success': False,
                    'error': f'Missing required field: {field}'
                }), 400
        
        conn = get_db_connection()
        
        # Insert contact
        conn.execute('''
            INSERT INTO contacts (name, email, phone, category, company, budget, preferred_location, notes, created_by, created_date)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, datetime("now"))
        ''', (
            data['name'],
            data['email'],
            data['phone'],
            data.get('category', ''),
            data.get('company', ''),
            data.get('budget', ''),
            data.get('preferred_location', ''),
            data.get('notes', ''),
            g.current_user['id']
        ))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'message': 'Contact created successfully!'
        }), 201
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Failed to create contact: {str(e)}'
        }), 500

@app.route('/api/contacts/<int:contact_id>', methods=['GET'])
@require_auth
def get_contact(contact_id):
    """Get a single contact by ID"""
    try:
        conn = get_db_connection()
        
        if g.current_user['role'] == 'admin':
            contact = conn.execute('SELECT * FROM contacts WHERE id = ?', (contact_id,)).fetchone()
        else:
            contact = conn.execute(
                'SELECT * FROM contacts WHERE id = ? AND created_by = ?',
                (contact_id, g.current_user['id'])
            ).fetchone()
        
        conn.close()
        
        if not contact:
            return jsonify({
                'success': False,
                'error': f'Contact with ID {contact_id} not found'
            }), 404
        
        return jsonify({
            'success': True,
            'data': dict(contact)
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Failed to fetch contact: {str(e)}'
        }), 500

# ==================== ADMIN ENDPOINTS ====================
@app.route('/api/admin/users', methods=['GET'])
@require_auth
@require_admin
def get_all_users():
    """Get all users with detailed info (Admin only)"""
    try:
        conn = get_db_connection()
        users = conn.execute('''
            SELECT 
                u.id, u.name, u.email, u.role, u.created_date, u.last_login, u.is_active,
                COUNT(c.id) as total_contacts,
                COUNT(t.id) as total_tasks
            FROM users u
            LEFT JOIN contacts c ON u.id = c.created_by
            LEFT JOIN tasks t ON u.id = t.created_by
            GROUP BY u.id
            ORDER BY u.created_date DESC
        ''').fetchall()
        conn.close()
        
        return jsonify({
            'success': True,
            'data': [dict(user) for user in users],
            'count': len(users)
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Failed to fetch users: {str(e)}'
        }), 500
    
    # Add to your API endpoints
@app.route('/api/contacts/<int:contact_id>', methods=['PUT'])
@require_auth
def update_contact(contact_id):
    """Update a contact"""
    try:
        data = request.get_json()
        
        conn = get_db_connection()
        contact = conn.execute('SELECT * FROM contacts WHERE id = ?', (contact_id,)).fetchone()
        
        if not contact:
            return jsonify({'success': False, 'error': 'Contact not found'}), 404
        
        # Only allow updates if user is admin or contact creator
        if g.current_user['role'] != 'admin' and contact['created_by'] != g.current_user['id']:
            return jsonify({'success': False, 'error': 'Access denied'}), 403
        
        # Build update query
        update_fields = []
        values = []
        
        field_mapping = {
            'name': 'name',
            'email': 'email',
            'phone': 'phone',
            'category': 'category',
            'company': 'company',
            'budget': 'budget',
            'preferred_location': 'preferred_location',
            'notes': 'notes',
            'status': 'status'
        }
        
        for form_field, db_field in field_mapping.items():
            if form_field in data:
                update_fields.append(f"{db_field} = ?")
                values.append(data[form_field])
        
        if not update_fields:
            return jsonify({'success': False, 'error': 'No fields to update'}), 400
        
        values.append(contact_id)
        
        query = f'UPDATE contacts SET {", ".join(update_fields)} WHERE id = ?'
        conn.execute(query, values)
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'message': 'Contact updated successfully!'
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Failed to update contact: {str(e)}'
        }), 500
# Add this debug endpoint to your Flask API to test if the agents performance route exists
@app.route('/api/debug/endpoints', methods=['GET'])
def debug_endpoints():
    """Debug endpoint to list all available endpoints"""
    import urllib
    output = []
    for rule in app.url_map.iter_rules():
        methods = ','.join(sorted(rule.methods))
        line = urllib.parse.unquote(f"{rule.endpoint:50} {methods:20} {rule}")
        output.append(line)
    
    return jsonify({
        'success': True,
        'endpoints': sorted(output),
        'total_endpoints': len(output)
    })
@app.route('/api/admin/stats', methods=['GET'])
@require_auth
@require_admin
def get_admin_stats():
    """Get admin dashboard stats"""
    try:
        conn = get_db_connection()
        
        stats = conn.execute('''
            SELECT 
                COUNT(DISTINCT u.id) as total_users,
                COUNT(DISTINCT c.id) as total_contacts,
                COUNT(DISTINCT t.id) as total_tasks,
                SUM(CASE WHEN t.status = 'Completed' THEN 1 ELSE 0 END) as completed_tasks,
                SUM(CASE WHEN t.status = 'Pending' THEN 1 ELSE 0 END) as pending_tasks
            FROM users u
            LEFT JOIN contacts c ON u.id = c.created_by
            LEFT JOIN tasks t ON u.id = t.created_by
        ''').fetchone()
        
        conn.close()
        
        return jsonify({
            'success': True,
            'data': dict(stats)
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Failed to fetch admin stats: {str(e)}'
        }), 500    
# ==================== AGENT PERFORMANCE ENDPOINTS ====================
@app.route('/api/agents/performance', methods=['GET'])
@require_auth
@require_admin
def get_agents_performance():
    """Get performance overview of all agents (Admin only)"""
    try:
        conn = get_db_connection()
        
        agents = conn.execute('''
            SELECT 
                u.id, u.name, u.email, u.role, u.is_active,
                COUNT(DISTINCT c.id) as total_contacts,
                COUNT(DISTINCT t.id) as total_tasks,
                SUM(CASE WHEN t.status = 'Completed' THEN 1 ELSE 0 END) as completed_tasks,
                SUM(CASE WHEN t.status = 'Pending' THEN 1 ELSE 0 END) as pending_tasks,
                COUNT(DISTINCT CASE WHEN date(c.created_date) = date('now') THEN c.id END) as today_contacts,
                COUNT(DISTINCT CASE WHEN date(t.created_date) = date('now') THEN t.id END) as today_tasks
            FROM users u
            LEFT JOIN contacts c ON u.id = c.created_by
            LEFT JOIN tasks t ON u.id = t.created_by
            WHERE u.role = 'agent' AND u.is_active = 1
            GROUP BY u.id
            ORDER BY u.name
        ''').fetchall()
        
        conn.close()
        
        return jsonify({
            'success': True,
            'data': [dict(agent) for agent in agents],
            'count': len(agents)
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Failed to fetch agents performance: {str(e)}'
        }), 500

@app.route('/api/agents/<int:agent_id>/dashboard', methods=['GET'])
@require_auth
def get_agent_dashboard(agent_id):
    """Get individual agent dashboard data"""
    try:
        conn = get_db_connection()
        
        # Verify access - admin or the agent themselves
        if g.current_user['role'] != 'admin' and g.current_user['id'] != agent_id:
            return jsonify({'success': False, 'error': 'Access denied'}), 403
        
        # Daily stats
        today = datetime.now().strftime('%Y-%m-%d')
        
        stats = conn.execute('''
            SELECT 
                COUNT(DISTINCT c.id) as today_contacts,
                COUNT(DISTINCT t.id) as today_tasks,
                COUNT(DISTINCT CASE WHEN t.status = 'Completed' AND date(t.updated_date) = ? THEN t.id END) as completed_today,
                COUNT(DISTINCT CASE WHEN t.status = 'Pending' THEN t.id END) as pending_tasks,
                COUNT(DISTINCT CASE WHEN t.status = 'Completed' THEN t.id END) as total_completed_tasks,
                COUNT(DISTINCT c.id) as total_contacts,
                COUNT(DISTINCT t.id) as total_tasks
            FROM users u
            LEFT JOIN contacts c ON u.id = c.created_by
            LEFT JOIN tasks t ON u.id = t.created_by
            WHERE u.id = ?
        ''', (today, agent_id)).fetchone()
        
        # Today's contacts
        today_contacts = conn.execute('''
            SELECT c.* 
            FROM contacts c 
            WHERE c.created_by = ? AND date(c.created_date) = date('now')
            ORDER BY c.created_date DESC
            LIMIT 10
        ''', (agent_id,)).fetchall()
        
        # Today's tasks
        today_tasks = conn.execute('''
            SELECT t.*, c.name as contact_name
            FROM tasks t 
            JOIN contacts c ON t.contact_id = c.id
            WHERE t.created_by = ? AND date(t.created_date) = date('now')
            ORDER BY t.created_date DESC
            LIMIT 10
        ''', (agent_id,)).fetchall()
        
        conn.close()
        
        return jsonify({
            'success': True,
            'data': {
                'stats': dict(stats),
                'today_contacts': [dict(contact) for contact in today_contacts],
                'today_tasks': [dict(task) for task in today_tasks],
                'agent_id': agent_id
            }
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Failed to fetch agent dashboard: {str(e)}'
        }), 500

@app.route('/api/agents/<int:agent_id>/contacts', methods=['GET'])
@require_auth
def get_agent_contacts(agent_id):
    """Get all contacts for a specific agent with filtering"""
    try:
        # Verify access
        if g.current_user['role'] != 'admin' and g.current_user['id'] != agent_id:
            return jsonify({'success': False, 'error': 'Access denied'}), 403
        
        category_filter = request.args.get('category', '')
        status_filter = request.args.get('status', '')
        
        conn = get_db_connection()
        
        query = 'SELECT * FROM contacts WHERE created_by = ?'
        params = [agent_id]
        
        if category_filter:
            query += ' AND category = ?'
            params.append(category_filter)
            
        if status_filter:
            query += ' AND status = ?'
            params.append(status_filter)
            
        query += ' ORDER BY created_date DESC'
        
        contacts = conn.execute(query, params).fetchall()
        conn.close()
        
        return jsonify({
            'success': True,
            'data': [dict(contact) for contact in contacts],
            'count': len(contacts)
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Failed to fetch agent contacts: {str(e)}'
        }), 500

@app.route('/api/agents/<int:agent_id>/tasks', methods=['GET'])
@require_auth
def get_agent_tasks(agent_id):
    """Get all tasks for a specific agent with filtering"""
    try:
        # Verify access
        if g.current_user['role'] != 'admin' and g.current_user['id'] != agent_id:
            return jsonify({'success': False, 'error': 'Access denied'}), 403
        
        status_filter = request.args.get('status', '')
        priority_filter = request.args.get('priority', '')
        
        conn = get_db_connection()
        
        query = '''
            SELECT t.*, c.name as contact_name
            FROM tasks t 
            JOIN contacts c ON t.contact_id = c.id
            WHERE t.created_by = ?
        '''
        params = [agent_id]
        
        if status_filter:
            query += ' AND t.status = ?'
            params.append(status_filter)
            
        if priority_filter:
            query += ' AND t.priority = ?'
            params.append(priority_filter)
            
        query += ' ORDER BY t.due_date ASC'
        
        tasks = conn.execute(query, params).fetchall()
        conn.close()
        
        return jsonify({
            'success': True,
            'data': [dict(task) for task in tasks],
            'count': len(tasks)
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Failed to fetch agent tasks: {str(e)}'
        }), 500
@app.route('/api/tasks/<int:task_id>', methods=['PUT'])
@require_auth
def update_task(task_id):
    """Update a task"""
    try:
        data = request.get_json()
        
        conn = get_db_connection()
        task = conn.execute('SELECT * FROM tasks WHERE id = ?', (task_id,)).fetchone()
        
        if not task:
            return jsonify({'success': False, 'error': 'Task not found'}), 404
        
        # Only allow updates if user is admin or task creator
        if g.current_user['role'] != 'admin' and task['created_by'] != g.current_user['id']:
            return jsonify({'success': False, 'error': 'Access denied'}), 403
        
        # Build update query
        update_fields = []
        values = []
        
        field_mapping = {
            'title': 'title',
            'description': 'description',
            'priority': 'priority',
            'status': 'status',
            'due_date': 'due_date'
        }
        
        for form_field, db_field in field_mapping.items():
            if form_field in data:
                update_fields.append(f"{db_field} = ?")
                values.append(data[form_field])
        
        if not update_fields:
            return jsonify({'success': False, 'error': 'No fields to update'}), 400
        
        update_fields.append("updated_date = datetime('now')")
        values.append(task_id)
        
        query = f'UPDATE tasks SET {", ".join(update_fields)} WHERE id = ?'
        conn.execute(query, values)
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'message': 'Task updated successfully!'
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Failed to update task: {str(e)}'
        }), 500

@app.route('/api/tasks/<int:task_id>', methods=['DELETE'])
@require_auth
def delete_task(task_id):
    """Delete a task"""
    try:
        conn = get_db_connection()
        task = conn.execute('SELECT * FROM tasks WHERE id = ?', (task_id,)).fetchone()
        
        if not task:
            return jsonify({'success': False, 'error': 'Task not found'}), 404
        
        if g.current_user['role'] != 'admin' and task['created_by'] != g.current_user['id']:
            return jsonify({'success': False, 'error': 'Access denied'}), 403
        
        conn.execute('DELETE FROM tasks WHERE id = ?', (task_id,))
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'message': 'Task deleted successfully!'
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Failed to delete task: {str(e)}'
        }), 500

# ==================== AUTHENTICATION ENDPOINTS ====================
# Add this to your Flask app configuration
app.config.update(
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=False,  # Set to True in production with HTTPS
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_DOMAIN=None
)

# Also update your login endpoint to be more explicit about cookies:
@app.route('/api/auth/login', methods=['POST'])
def login():
    try:
        data = request.get_json()
        email = data.get('email')
        password = data.get('password')
        
        if not email or not password:
            return jsonify({'success': False, 'error': 'Email and password required'}), 400
        
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        
        conn = get_db_connection()
        user = conn.execute(
            'SELECT * FROM users WHERE email = ? AND password_hash = ? AND is_active = 1',
            (email, password_hash)
        ).fetchone()
        
        if not user:
            return jsonify({'success': False, 'error': 'Invalid credentials'}), 401
        
        session_token = secrets.token_urlsafe(32)
        expires_at = (datetime.now() + timedelta(days=7)).strftime('%Y-%m-%d %H:%M:%S')
        
        conn.execute(
            'INSERT INTO sessions (user_id, token, expires_at) VALUES (?, ?, ?)',
            (user['id'], session_token, expires_at)
        )
        
        conn.execute('UPDATE users SET last_login = datetime("now") WHERE id = ?', (user['id'],))
        conn.commit()
        conn.close()
        
        response = jsonify({
            'success': True,
            'message': 'Login successful',
            'user': {
                'id': user['id'],
                'name': user['name'],
                'email': user['email'],
                'role': user['role']
            }
        })
        
        # Explicit cookie settings
        response.set_cookie(
            'session_token',
            session_token,
            httponly=True,
            secure=False,  # Set to True in production
            samesite='Lax',
            max_age=7*24*60*60,
            path='/'
        )
        
        return response, 200
        
    except Exception as e:
        return jsonify({'success': False, 'error': f'Login failed: {str(e)}'}), 500
@app.route('/mobile')
def serve_mobile():
    return send_from_directory('.', 'mobile_crm.html')
@app.route('/api/auth/logout', methods=['POST'])
def logout():
    """User logout endpoint"""
    try:
        session_token = request.cookies.get('session_token')
        
        if session_token:
            conn = get_db_connection()
            conn.execute('DELETE FROM sessions WHERE token = ?', (session_token,))
            conn.commit()
            conn.close()
        
        response = jsonify({'success': True, 'message': 'Logout successful'})
        response.set_cookie('session_token', '', expires=0)
        return response, 200
        
    except Exception as e:
        return jsonify({'success': False, 'error': f'Logout failed: {str(e)}'}), 500

@app.route('/api/auth/me', methods=['GET'])
@require_auth
def get_current_user():
    """Get current user info"""
    return jsonify({
        'success': True,
        'user': {
            'id': g.current_user['id'],
            'name': g.current_user['name'],
            'email': g.current_user['email'],
            'role': g.current_user['role']
        }
    }), 200

# ==================== BASIC API ENDPOINTS ====================
@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({
        'success': True,
        'message': 'API is working!',
        'timestamp': datetime.now().isoformat()
    }), 200

@app.route('/api/contacts', methods=['GET'])
@require_auth
def get_contacts():
    """Get contacts - different view based on user role"""
    try:
        conn = get_db_connection()
        
        if g.current_user['role'] == 'admin':
            contacts = conn.execute('SELECT * FROM contacts ORDER BY name').fetchall()
        else:
            contacts = conn.execute(
                'SELECT * FROM contacts WHERE created_by = ? ORDER BY name',
                (g.current_user['id'],)
            ).fetchall()
        
        conn.close()
        contacts_list = [dict(contact) for contact in contacts]
        
        return jsonify({
            'success': True,
            'data': contacts_list,
            'count': len(contacts_list),
            'user_role': g.current_user['role']
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Database error: {str(e)}'
        }), 500

# ==================== CLIENT-SIDE ROUTING ====================
@app.route('/')
def serve_frontend():
    return send_from_directory('.', 'basic_crm.html')

@app.route('/mobile')  # <--- ADD THIS ROUTE
def serve_mobile():
    return send_from_directory('.', 'mobile_crm.html')

@app.route('/<path:path>')
def serve_any(path):
    if path.startswith('api/'):
        abort(404)
    return send_from_directory('.', 'basic_crm.html')

@app.errorhandler(404)
def handle_404(error):
    if request.path.startswith('/api/'):
        return jsonify({'success': False, 'error': 'API endpoint not found'}), 404
    return send_from_directory('.', 'basic_crm.html')
# ==================== ADD MISSING ENDPOINTS ====================
@app.route('/api/contacts/<int:contact_id>', methods=['DELETE'])
@require_auth
def delete_contact(contact_id):
    """Delete a contact"""
    try:
        conn = get_db_connection()
        contact = conn.execute('SELECT * FROM contacts WHERE id = ?', (contact_id,)).fetchone()
        
        if not contact:
            return jsonify({'success': False, 'error': 'Contact not found'}), 404
        
        # Only allow deletion if user is admin or contact creator
        if g.current_user['role'] != 'admin' and contact['created_by'] != g.current_user['id']:
            return jsonify({'success': False, 'error': 'Access denied'}), 403
        
        conn.execute('DELETE FROM contacts WHERE id = ?', (contact_id,))
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'message': 'Contact deleted successfully!'
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Failed to delete contact: {str(e)}'
        }), 500

@app.route('/api/admin/users/<int:user_id>/toggle', methods=['POST'])
@require_auth
@require_admin
def toggle_user_status(user_id):
    """Toggle user active/inactive status"""
    try:
        conn = get_db_connection()
        
        user = conn.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
        if not user:
            return jsonify({'success': False, 'error': 'User not found'}), 404
        
        new_status = 0 if user['is_active'] else 1
        
        conn.execute('UPDATE users SET is_active = ? WHERE id = ?', (new_status, user_id))
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'message': f'User {"activated" if new_status else "deactivated"} successfully',
            'new_status': new_status
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Failed to toggle user status: {str(e)}'
        }), 500
# ==================== START SERVER ====================
if __name__ == '__main__':
    # Initialize database
    if not os.path.exists('crm_database.db'):
        init_database()
    else:
        # Ensure database is properly initialized
        init_database()
    
    port = int(os.environ.get('PORT', 5000))
    print(f"🚀 Starting Real Estate CRM on port {port}...")
    
    # Use debug=False for production
    app.run(host='0.0.0.0', port=port, debug=False)