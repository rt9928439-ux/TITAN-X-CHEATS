#!/usr/bin/env python3
"""
Telegram Python Hosting Bot - Complete Single File Solution
Fixed: asyncio.create_task() now called after event loop is running
"""

import os
import sys
import json
import sqlite3
import subprocess
import signal
import time
import shutil
import zipfile
import tempfile
import logging
import asyncio
import psutil
import requests

try:
    asyncio.get_event_loop()
except RuntimeError:
    asyncio.set_event_loop(asyncio.new_event_loop())
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, asdict
from contextlib import contextmanager

# Telegram imports
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputFile
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    filters,
    ContextTypes,
    ConversationHandler,
)

# ==================================================
# CONFIGURATION
# ==================================================

# Bot Configuration
BOT_TOKEN = "9081098439:AAE44c9y95Zr1BPdTxjD6ZotRDTx4Ghn_LM"
OWNER_ID = 8982073189  # Your Telegram User ID
OWNER_USERNAME = "@titanisback0"
UPDATES_CHANNEL = "https://t.me/+PCk5wh8q3u00YzZl"

# Hosting Configuration
HOSTING_BASE_DIR = "hosting_data"
MAX_FILE_SIZE_MB = 50
MAX_FILES_PER_USER = 20
MAX_PROCESSES_PER_USER = 5
MAX_LOG_SIZE_MB = 10
AUTO_RESTART_CRASHED = True
CHECK_INTERVAL_SECONDS = 30

# Database
DB_FILE = "hosting_bot.db"

# ==================================================
# LOGGING
# ==================================================

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ==================================================
# DATABASE LAYER
# ==================================================

class Database:
    def __init__(self, db_file: str):
        self.db_file = db_file
        self.init_db()

    @contextmanager
    def get_connection(self):
        conn = sqlite3.connect(self.db_file)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def init_db(self):
        with self.get_connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    first_name TEXT,
                    last_name TEXT,
                    created_at TEXT,
                    is_admin INTEGER DEFAULT 0,
                    file_count INTEGER DEFAULT 0
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS projects (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    filename TEXT,
                    file_path TEXT,
                    log_path TEXT,
                    pid INTEGER,
                    status TEXT,
                    start_time TEXT,
                    created_at TEXT,
                    restart_count INTEGER DEFAULT 0,
                    auto_restart INTEGER DEFAULT 1,
                    process_type TEXT DEFAULT 'python',
                    FOREIGN KEY (user_id) REFERENCES users(user_id)
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS commands (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id INTEGER,
                    command TEXT,
                    executed_at TEXT,
                    output TEXT,
                    FOREIGN KEY (project_id) REFERENCES projects(id)
                )
            """)
            
            # Add admin user
            conn.execute("""
                INSERT OR REPLACE INTO users (user_id, username, is_admin, created_at)
                VALUES (?, ?, 1, ?)
            """, (OWNER_ID, OWNER_USERNAME, datetime.now().isoformat()))
            conn.commit()

    def add_user(self, user_id: int, username: str, first_name: str, last_name: str = ""):
        with self.get_connection() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO users (user_id, username, first_name, last_name, created_at)
                VALUES (?, ?, ?, ?, ?)
            """, (user_id, username, first_name, last_name, datetime.now().isoformat()))
            conn.commit()

    def get_user(self, user_id: int):
        with self.get_connection() as conn:
            return conn.execute(
                "SELECT * FROM users WHERE user_id = ?", (user_id,)
            ).fetchone()

    def get_all_users(self):
        with self.get_connection() as conn:
            return conn.execute("SELECT * FROM users").fetchall()

    def add_project(self, user_id: int, filename: str, file_path: str, log_path: str, 
                   pid: int = 0, status: str = "stopped"):
        with self.get_connection() as conn:
            cursor = conn.execute("""
                INSERT INTO projects (user_id, filename, file_path, log_path, pid, status, start_time, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (user_id, filename, file_path, log_path, pid, status, 
                  datetime.now().isoformat(), datetime.now().isoformat()))
            project_id = cursor.lastrowid
            conn.commit()
            return project_id

    def get_project(self, project_id: int):
        with self.get_connection() as conn:
            return conn.execute(
                "SELECT * FROM projects WHERE id = ?", (project_id,)
            ).fetchone()

    def get_user_projects(self, user_id: int):
        with self.get_connection() as conn:
            return conn.execute(
                "SELECT * FROM projects WHERE user_id = ? ORDER BY created_at DESC", 
                (user_id,)
            ).fetchall()

    def get_all_projects(self):
        with self.get_connection() as conn:
            return conn.execute("SELECT * FROM projects ORDER BY created_at DESC").fetchall()

    def update_project_status(self, project_id: int, status: str, pid: int = None):
        with self.get_connection() as conn:
            if pid is not None:
                conn.execute("""
                    UPDATE projects SET status = ?, pid = ?, start_time = ?
                    WHERE id = ?
                """, (status, pid, datetime.now().isoformat(), project_id))
            else:
                conn.execute("""
                    UPDATE projects SET status = ?
                    WHERE id = ?
                """, (status, project_id))
            conn.commit()

    def update_project_pid(self, project_id: int, pid: int):
        with self.get_connection() as conn:
            conn.execute("""
                UPDATE projects SET pid = ?
                WHERE id = ?
            """, (pid, project_id))
            conn.commit()

    def increment_restart_count(self, project_id: int):
        with self.get_connection() as conn:
            conn.execute("""
                UPDATE projects SET restart_count = restart_count + 1
                WHERE id = ?
            """, (project_id,))
            conn.commit()

    def delete_project(self, project_id: int):
        with self.get_connection() as conn:
            conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
            conn.commit()

    def get_running_projects(self):
        with self.get_connection() as conn:
            return conn.execute(
                "SELECT * FROM projects WHERE status = 'running'"
            ).fetchall()

    def get_stats(self):
        with self.get_connection() as conn:
            total_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            total_files = conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
            running = conn.execute("SELECT COUNT(*) FROM projects WHERE status = 'running'").fetchone()[0]
            stopped = conn.execute("SELECT COUNT(*) FROM projects WHERE status = 'stopped'").fetchone()[0]
            crashed = conn.execute("SELECT COUNT(*) FROM projects WHERE status = 'crashed'").fetchone()[0]
            return {
                "total_users": total_users,
                "total_files": total_files,
                "running": running,
                "stopped": stopped,
                "crashed": crashed
            }

# ==================================================
# PROCESS MANAGER
# ==================================================

class ProcessManager:
    def __init__(self, db: Database):
        self.db = db
        self.processes = {}  # pid -> subprocess.Popen
        self.running_projects = set()
        self.monitoring_task = None

    def start_process(self, project_id: int, file_path: str, log_path: str) -> Tuple[bool, int, str]:
        """Start a Python process and return (success, pid, error_message)"""
        try:
            # Check if file exists
            if not os.path.exists(file_path):
                return False, 0, "File not found"

            # Open log file
            log_file = open(log_path, 'a')
            
            # Start process
            process = subprocess.Popen(
                [sys.executable, file_path],
                stdout=log_file,
                stderr=log_file,
                stdin=subprocess.PIPE,
                text=True,
                preexec_fn=os.setsid if os.name != 'nt' else None
            )
            
            pid = process.pid
            self.processes[pid] = process
            self.running_projects.add(project_id)
            
            # Update database
            self.db.update_project_status(project_id, "running", pid)
            
            logger.info(f"Started process {pid} for project {project_id}")
            return True, pid, ""
            
        except Exception as e:
            error_msg = str(e)
            logger.error(f"Failed to start process: {error_msg}")
            return False, 0, error_msg

    def stop_process(self, project_id: int, pid: int) -> Tuple[bool, str]:
        """Stop a process and return (success, message)"""
        try:
            if pid == 0:
                return False, "No PID found"
                
            # Check if process exists
            if not self.is_process_running(pid):
                return False, "Process not running"
            
            # Terminate process
            process = self.processes.get(pid)
            if process:
                if os.name != 'nt':
                    os.killpg(os.getpgid(pid), signal.SIGTERM)
                else:
                    process.terminate()
                
                # Wait for process to terminate
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    if os.name != 'nt':
                        os.killpg(os.getpgid(pid), signal.SIGKILL)
                    else:
                        process.kill()
                    process.wait()
            else:
                # Process not in our tracking, use system kill
                if os.name != 'nt':
                    os.killpg(os.getpgid(pid), signal.SIGTERM)
                else:
                    subprocess.run(['taskkill', '/F', '/PID', str(pid)], capture_output=True)
            
            # Cleanup
            if pid in self.processes:
                del self.processes[pid]
            self.running_projects.discard(project_id)
            
            # Update database
            self.db.update_project_status(project_id, "stopped")
            
            logger.info(f"Stopped process {pid} for project {project_id}")
            return True, "Process stopped successfully"
            
        except Exception as e:
            error_msg = str(e)
            logger.error(f"Failed to stop process: {error_msg}")
            return False, error_msg

    def restart_process(self, project_id: int, file_path: str, log_path: str) -> Tuple[bool, int, str]:
        """Restart a process and return (success, new_pid, message)"""
        # Get current process info
        project = self.db.get_project(project_id)
        if not project:
            return False, 0, "Project not found"
        
        # Stop existing process
        if project['pid'] > 0:
            success, msg = self.stop_process(project_id, project['pid'])
            if not success and "not running" not in msg:
                return False, 0, f"Failed to stop: {msg}"
        
        # Increment restart count
        self.db.increment_restart_count(project_id)
        
        # Start new process
        success, pid, error = self.start_process(project_id, file_path, log_path)
        if not success:
            return False, 0, f"Failed to start: {error}"
        
        return True, pid, "Process restarted successfully"

    def is_process_running(self, pid: int) -> bool:
        """Check if a process with given PID is running"""
        try:
            if os.name != 'nt':
                # Unix: check if process exists
                os.kill(pid, 0)
                return True
            else:
                # Windows: use psutil
                return psutil.pid_exists(pid)
        except (OSError, ProcessLookupError):
            return False

    def send_stdin(self, pid: int, command: str) -> Tuple[bool, str]:
        """Send input to process's stdin"""
        try:
            process = self.processes.get(pid)
            if not process:
                return False, "Process not found in tracking"
            
            if not process.stdin:
                return False, "Process does not support stdin"
            
            process.stdin.write(command + '\n')
            process.stdin.flush()
            return True, "Command sent successfully"
            
        except Exception as e:
            return False, f"Failed to send command: {str(e)}"

    async def check_all_processes(self):
        """Check all running processes and update status if crashed"""
        running_projects = self.db.get_running_projects()
        
        for project in running_projects:
            pid = project['pid']
            project_id = project['id']
            
            if pid == 0:
                self.db.update_project_status(project_id, "stopped")
                continue
                
            if not self.is_process_running(pid):
                # Process crashed
                self.db.update_project_status(project_id, "crashed")
                self.running_projects.discard(project_id)
                if pid in self.processes:
                    del self.processes[pid]
                
                logger.warning(f"Process {pid} for project {project_id} crashed")
                
                # Auto-restart if enabled
                if AUTO_RESTART_CRASHED and project['auto_restart']:
                    logger.info(f"Auto-restarting project {project_id}")
                    file_path = project['file_path']
                    log_path = project['log_path']
                    success, new_pid, _ = self.start_process(project_id, file_path, log_path)
                    if success:
                        logger.info(f"Auto-restarted project {project_id} with PID {new_pid}")
        
        # Clean up dead processes from tracking
        for pid in list(self.processes.keys()):
            if not self.is_process_running(pid):
                del self.processes[pid]

    async def monitor_loop(self):
        """Background monitoring loop"""
        while True:
            try:
                await self.check_all_processes()
            except Exception as e:
                logger.error(f"Monitoring error: {e}")
            await asyncio.sleep(CHECK_INTERVAL_SECONDS)

# ==================================================
# FILE MANAGER
# ==================================================

class FileManager:
    def __init__(self, base_dir: str, db: Database, process_manager: ProcessManager):
        self.base_dir = Path(base_dir)
        self.db = db
        self.process_manager = process_manager
        self.base_dir.mkdir(exist_ok=True)

    def get_user_dir(self, user_id: int) -> Path:
        """Get user's directory, create if not exists"""
        user_dir = self.base_dir / str(user_id)
        user_dir.mkdir(exist_ok=True)
        return user_dir

    def save_file(self, user_id: int, filename: str, content: bytes) -> Tuple[bool, str, str]:
        """Save uploaded file, returns (success, file_path, error_message)"""
        try:
            # Validate filename
            if not filename.endswith('.py') and not filename.endswith('.zip'):
                return False, "", "Only .py and .zip files are allowed"
            
            # Check file size
            if len(content) > MAX_FILE_SIZE_MB * 1024 * 1024:
                return False, "", f"File size exceeds {MAX_FILE_SIZE_MB}MB limit"
            
            # Check user file count
            user_projects = self.db.get_user_projects(user_id)
            if len(user_projects) >= MAX_FILES_PER_USER:
                return False, "", f"Maximum {MAX_FILES_PER_USER} files per user"
            
            # Check running processes
            running_count = sum(1 for p in user_projects if p['status'] == 'running')
            if running_count >= MAX_PROCESSES_PER_USER:
                return False, "", f"Maximum {MAX_PROCESSES_PER_USER} processes per user"
            
            user_dir = self.get_user_dir(user_id)
            file_path = user_dir / filename
            
            # Check if file already exists
            if file_path.exists():
                # For safety, rename old file
                backup_path = user_dir / f"{filename}.old"
                if backup_path.exists():
                    backup_path.unlink()
                file_path.rename(backup_path)
            
            # Save file
            with open(file_path, 'wb') as f:
                f.write(content)
            
            return True, str(file_path), ""
            
        except Exception as e:
            return False, "", str(e)

    def delete_file(self, project_id: int, user_id: int) -> Tuple[bool, str]:
        """Delete project file and its logs"""
        try:
            project = self.db.get_project(project_id)
            if not project:
                return False, "Project not found"
            
            # Verify ownership
            if project['user_id'] != user_id:
                return False, "Access denied"
            
            # Stop process if running
            if project['pid'] > 0 and project['status'] == 'running':
                self.process_manager.stop_process(project_id, project['pid'])
            
            # Delete files
            file_path = Path(project['file_path'])
            if file_path.exists():
                file_path.unlink()
            
            # Delete log file
            log_path = Path(project['log_path'])
            if log_path.exists():
                log_path.unlink()
            
            # Delete from database
            self.db.delete_project(project_id)
            
            return True, "Project deleted successfully"
            
        except Exception as e:
            return False, str(e)

    def get_log_content(self, project_id: int, max_lines: int = 100) -> Tuple[bool, str]:
        """Get log file content"""
        try:
            project = self.db.get_project(project_id)
            if not project:
                return False, "Project not found"
            
            log_path = Path(project['log_path'])
            if not log_path.exists():
                return False, "Log file not found"
            
            # Check log size
            log_size = log_path.stat().st_size
            if log_size > MAX_LOG_SIZE_MB * 1024 * 1024:
                return False, f"Log file too large ({log_size / (1024*1024):.1f}MB)"
            
            with open(log_path, 'r', encoding='utf-8', errors='ignore') as f:
                lines = f.readlines()
                
            if len(lines) > max_lines:
                lines = lines[-max_lines:]
                content = f"... (showing last {max_lines} lines)\n\n"
            else:
                content = ""
            
            content += ''.join(lines)
            return True, content
            
        except Exception as e:
            return False, str(e)

    def extract_zip(self, user_id: int, zip_path: str) -> Tuple[bool, str, List[str]]:
        """Extract zip file and return success, message, list of Python files"""
        try:
            user_dir = self.get_user_dir(user_id)
            
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                zip_ref.extractall(user_dir)
            
            # Find Python files in extracted directory
            python_files = []
            for root, _, files in os.walk(user_dir):
                for file in files:
                    if file.endswith('.py') and 'site-packages' not in root:
                        rel_path = os.path.relpath(os.path.join(root, file), user_dir)
                        python_files.append(rel_path)
            
            return True, f"Extracted {len(python_files)} Python files", python_files
            
        except Exception as e:
            return False, str(e), []

    def install_requirements(self, user_id: int) -> Tuple[bool, str]:
        """Install requirements.txt if exists"""
        try:
            user_dir = self.get_user_dir(user_id)
            req_file = user_dir / 'requirements.txt'
            
            if not req_file.exists():
                return True, "No requirements.txt found"
            
            result = subprocess.run(
                [sys.executable, '-m', 'pip', 'install', '-r', str(req_file)],
                capture_output=True,
                text=True,
                timeout=300
            )
            
            if result.returncode == 0:
                return True, "Dependencies installed successfully"
            else:
                return False, f"Installation failed: {result.stderr}"
                
        except subprocess.TimeoutExpired:
            return False, "Installation timed out"
        except Exception as e:
            return False, str(e)

# ==================================================
# TELEGRAM BOT HANDLERS
# ==================================================

class HostingBot:
    def __init__(self, token: str):
        self.token = token
        self.db = Database(DB_FILE)
        self.process_manager = ProcessManager(self.db)
        self.file_manager = FileManager(HOSTING_BASE_DIR, self.db, self.process_manager)
        self.start_time = datetime.now()
        self.monitor_task = None
        
        # Initialize bot
        self.application = None
        self.setup_bot()

    def setup_bot(self):
        """Setup the bot application"""
        self.application = Application.builder().token(self.token).build()
        self.setup_handlers()

    def setup_handlers(self):
        """Setup all handlers"""
        # Command handlers
        self.application.add_handler(CommandHandler("start", self.start_command))
        self.application.add_handler(CommandHandler("admin", self.admin_command))
        
        # Callback handlers
        self.application.add_handler(CallbackQueryHandler(self.button_callback, pattern="^main$"))
        self.application.add_handler(CallbackQueryHandler(self.button_callback, pattern="^(upload|files|stats|speed|command|updates|contact|admin_panel)$"))
        self.application.add_handler(CallbackQueryHandler(self.button_callback, pattern="^file_"))
        self.application.add_handler(CallbackQueryHandler(self.button_callback, pattern="^project_"))
        self.application.add_handler(CallbackQueryHandler(self.button_callback, pattern="^action_"))
        self.application.add_handler(CallbackQueryHandler(self.button_callback, pattern="^confirm_"))
        self.application.add_handler(CallbackQueryHandler(self.button_callback, pattern="^back_to_"))
        self.application.add_handler(CallbackQueryHandler(self.button_callback, pattern="^run_py_"))
        self.application.add_handler(CallbackQueryHandler(self.button_callback, pattern="^command_"))
        
        # Message handlers
        self.application.add_handler(MessageHandler(filters.Document.ALL, self.handle_file_upload))
        self.application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_command_input))

    async def start_monitoring(self):
        """Start the background monitoring task after event loop is running"""
        if self.monitor_task is None or self.monitor_task.done():
            self.monitor_task = asyncio.create_task(self.process_manager.monitor_loop())
            logger.info("Monitoring task started")

    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /start command"""
        user = update.effective_user
        self.db.add_user(user.id, user.username or "", user.first_name or "", user.last_name or "")
        
        await self.show_main_menu(update, context)

    async def admin_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /admin command"""
        user_id = update.effective_user.id
        if user_id != OWNER_ID:
            await update.message.reply_text("⚠️ Admin access required.")
            return
        
        await self.show_admin_panel(update, context)

    async def show_main_menu(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show main menu with buttons"""
        user_id = update.effective_user.id
        stats = self.db.get_stats()
        
        # Get user stats
        user_projects = self.db.get_user_projects(user_id)
        user_running = sum(1 for p in user_projects if p['status'] == 'running')
        
        welcome_text = (
            "🏠 Main Menu\n\n"
            "Welcome to Python Hosting Bot!\n"
            "Select an option below:\n\n"
            f"📊 Your Stats: {len(user_projects)} files, {user_running} running"
        )
        
        keyboard = [
            [
                InlineKeyboardButton("📢 Updates Channel", callback_data="updates"),
                InlineKeyboardButton("📤 Upload File", callback_data="upload")
            ],
            [
                InlineKeyboardButton("📁 Check Files", callback_data="files"),
                InlineKeyboardButton("⚡ Bot Speed", callback_data="speed")
            ],
            [
                InlineKeyboardButton("📊 Statistics", callback_data="stats"),
                InlineKeyboardButton("📤 Send Command", callback_data="command")
            ],
            [
                InlineKeyboardButton("📞 Contact Owner", callback_data="contact")
            ]
        ]
        
        # Add admin button if owner
        if user_id == OWNER_ID:
            keyboard.append([InlineKeyboardButton("⚙️ Admin Panel", callback_data="admin_panel")])
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        if update.callback_query:
            await update.callback_query.edit_message_text(
                welcome_text,
                reply_markup=reply_markup
            )
        else:
            await update.message.reply_text(
                welcome_text,
                reply_markup=reply_markup
            )

    async def show_admin_panel(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show admin panel"""
        user_id = update.effective_user.id
        if user_id != OWNER_ID:
            await update.callback_query.answer("⚠️ Admin access required.", show_alert=True)
            return
        
        stats = self.db.get_stats()
        all_projects = self.db.get_all_projects()
        
        text = (
            "⚙️ Admin Panel\n\n"
            f"👥 Total Users: {stats['total_users']}\n"
            f"📁 Total Files: {stats['total_files']}\n"
            f"🟢 Running: {stats['running']}\n"
            f"🔴 Stopped: {stats['stopped']}\n"
            f"⚠️ Crashed: {stats['crashed']}\n\n"
            "Select an option:"
        )
        
        keyboard = [
            [InlineKeyboardButton("📊 View All Projects", callback_data="admin_projects")],
            [InlineKeyboardButton("📊 System Stats", callback_data="admin_stats")],
            [InlineKeyboardButton("🔄 Refresh", callback_data="admin_refresh")],
            [InlineKeyboardButton("🔙 Back to Main", callback_data="main")]
        ]
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.callback_query.edit_message_text(
            text,
            reply_markup=reply_markup
        )

    async def button_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle all callback queries"""
        query = update.callback_query
        await query.answer()
        
        data = query.data
        user_id = query.from_user.id
        
        # Handle main menu actions
        if data == "main":
            await self.show_main_menu(update, context)
            return
        
        elif data == "upload":
            await query.edit_message_text(
                "📤 Please send your Python file.\n\n"
                "Supported formats: .py, .zip\n"
                f"Max size: {MAX_FILE_SIZE_MB}MB"
            )
            context.user_data['waiting_for_file'] = True
            return
        
        elif data == "files":
            await self.show_files(update, context)
            return
        
        elif data == "stats":
            await self.show_stats(update, context)
            return
        
        elif data == "speed":
            await self.show_speed(update, context)
            return
        
        elif data == "command":
            await self.show_send_command(update, context)
            return
        
        elif data == "updates":
            await query.edit_message_text(
                f"📢 Visit our updates channel: {UPDATES_CHANNEL}\n\n"
                "Stay updated with new features and announcements!"
            )
            return
        
        elif data == "contact":
            await query.edit_message_text(
                f"📞 Contact Owner: @{OWNER_USERNAME}\n\n"
                "Feel free to reach out for support or feedback!"
            )
            return
        
        elif data == "admin_panel":
            await self.show_admin_panel(update, context)
            return
        
        elif data == "admin_projects":
            await self.show_admin_projects(update, context)
            return
        
        elif data == "admin_stats":
            await self.show_admin_stats(update, context)
            return
        
        elif data == "admin_refresh":
            await self.show_admin_panel(update, context)
            return
        
        # Handle run Python file from zip
        elif data.startswith("run_py_"):
            parts = data.split("_")
            user_id_from_data = int(parts[2])
            py_file = "_".join(parts[3:])
            
            if user_id_from_data != user_id and user_id != OWNER_ID:
                await query.answer("Access denied.", show_alert=True)
                return
            
            # Run the selected Python file
            user_dir = self.file_manager.get_user_dir(user_id)
            file_path = user_dir / py_file
            log_path = user_dir / f"{Path(py_file).stem}.log"
            
            if not file_path.exists():
                await query.edit_message_text("File not found.")
                return
            
            # Add project to database
            project_id = self.db.add_project(user_id, py_file, str(file_path), str(log_path))
            
            # Start process
            success, pid, error = self.process_manager.start_process(project_id, str(file_path), str(log_path))
            
            if success:
                await query.edit_message_text(
                    f"✅ Python script '{py_file}' started!\n\n"
                    f"🆔 PID: {pid}\n\n"
                    f"📜 Logs: {log_path}"
                )
            else:
                await query.edit_message_text(f"❌ Failed to start: {error}")
            
            await asyncio.sleep(2)
            await self.show_files(update, context)
            return
        
        # Handle project actions
        elif data.startswith("project_"):
            parts = data.split("_")
            project_id = int(parts[1])
            action = parts[2] if len(parts) > 2 else "view"
            
            if action == "view":
                await self.show_project_details(update, context, project_id)
            elif action == "start":
                await self.start_project(update, context, project_id)
            elif action == "stop":
                await self.stop_project(update, context, project_id)
            elif action == "restart":
                await self.restart_project(update, context, project_id)
            elif action == "logs":
                await self.show_logs(update, context, project_id)
            elif action == "delete":
                await self.confirm_delete(update, context, project_id)
            elif action == "info":
                await self.show_project_info(update, context, project_id)
        
        # Handle command selection
        elif data.startswith("command_"):
            project_id = int(data.split("_")[1])
            project = self.db.get_project(project_id)
            
            if not project or project['user_id'] != user_id:
                await query.answer("Access denied.", show_alert=True)
                return
            
            context.user_data['waiting_for_command'] = True
            context.user_data['command_project_id'] = project_id
            
            await query.edit_message_text(
                f"📤 Send command to {project['filename']}\n\n"
                "Type your command and send it as a message:"
            )
            return
        
        # Handle confirmation actions
        elif data.startswith("confirm_"):
            parts = data.split("_")
            project_id = int(parts[1])
            action = parts[2]
            
            if action == "delete":
                await self.delete_project(update, context, project_id)
        
        # Handle back actions
        elif data.startswith("back_to_"):
            back_to = data.replace("back_to_", "")
            if back_to == "files":
                await self.show_files(update, context)
            elif back_to == "main":
                await self.show_main_menu(update, context)

    async def show_files(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show user's files"""
        user_id = update.effective_user.id
        projects = self.db.get_user_projects(user_id)
        
        if not projects:
            text = "📁 You have no files uploaded yet.\n\nUpload your first Python script using the Upload File button!"
            keyboard = [[InlineKeyboardButton("🔙 Back to Main", callback_data="main")]]
            await update.callback_query.edit_message_text(
                text,
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
            return
        
        text = "📁 Your Files\n\n"
        buttons = []
        
        for project in projects:
            status_emoji = {
                'running': '🟢 Running',
                'stopped': '🔴 Stopped',
                'crashed': '⚠️ Crashed',
                'starting': '⏳ Starting'
            }.get(project['status'], '❓ Unknown')
            
            text += f"🐍 {project['filename']}\n"
            text += f"   Status: {status_emoji}\n"
            
            if project['pid'] > 0:
                text += f"   🆔 PID: {project['pid']}\n"
            
            text += "\n"
            
            # Add action buttons
            row = []
            if project['status'] != 'running':
                row.append(InlineKeyboardButton("▶️ Start", callback_data=f"project_{project['id']}_start"))
            else:
                row.append(InlineKeyboardButton("🛑 Stop", callback_data=f"project_{project['id']}_stop"))
            row.append(InlineKeyboardButton("🔄 Restart", callback_data=f"project_{project['id']}_restart"))
            buttons.append(row)
            
            row2 = [
                InlineKeyboardButton("📜 Logs", callback_data=f"project_{project['id']}_logs"),
                InlineKeyboardButton("ℹ️ Info", callback_data=f"project_{project['id']}_info")
            ]
            buttons.append(row2)
            
            row3 = [
                InlineKeyboardButton("🗑️ Delete", callback_data=f"project_{project['id']}_delete")
            ]
            buttons.append(row3)
            
            buttons.append([])  # Spacer
        
        buttons.append([InlineKeyboardButton("🔙 Back to Main", callback_data="main")])
        
        await update.callback_query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup(buttons)
        )

    async def show_project_details(self, update: Update, context: ContextTypes.DEFAULT_TYPE, project_id: int):
        """Show project details with action buttons"""
        project = self.db.get_project(project_id)
        if not project:
            await update.callback_query.edit_message_text("Project not found.")
            return
        
        status_emoji = {
            'running': '🟢 Running',
            'stopped': '🔴 Stopped',
            'crashed': '⚠️ Crashed',
            'starting': '⏳ Starting'
        }.get(project['status'], '❓ Unknown')
        
        text = (
            f"📄 {project['filename']}\n\n"
            f"Status: {status_emoji}\n"
            f"PID: {project['pid'] or 'N/A'}\n"
            f"Restarts: {project['restart_count']}\n"
            f"Created: {project['created_at']}\n"
            f"Started: {project['start_time'] or 'Never'}"
        )
        
        keyboard = [
            [
                InlineKeyboardButton("▶️ Start", callback_data=f"project_{project_id}_start"),
                InlineKeyboardButton("🛑 Stop", callback_data=f"project_{project_id}_stop")
            ],
            [
                InlineKeyboardButton("🔄 Restart", callback_data=f"project_{project_id}_restart"),
                InlineKeyboardButton("📜 Logs", callback_data=f"project_{project_id}_logs")
            ],
            [
                InlineKeyboardButton("ℹ️ More Info", callback_data=f"project_{project_id}_info"),
                InlineKeyboardButton("🗑️ Delete", callback_data=f"project_{project_id}_delete")
            ],
            [InlineKeyboardButton("🔙 Back to Files", callback_data="back_to_files")]
        ]
        
        await update.callback_query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    async def start_project(self, update: Update, context: ContextTypes.DEFAULT_TYPE, project_id: int):
        """Start a project"""
        user_id = update.effective_user.id
        project = self.db.get_project(project_id)
        
        if not project:
            await update.callback_query.edit_message_text("Project not found.")
            return
        
        if project['user_id'] != user_id and user_id != OWNER_ID:
            await update.callback_query.answer("Access denied.", show_alert=True)
            return
        
        if project['status'] == 'running':
            await update.callback_query.answer("Project is already running.", show_alert=True)
            return
        
        # Start process
        success, pid, error = self.process_manager.start_process(
            project_id, project['file_path'], project['log_path']
        )
        
        if success:
            text = f"✅ {project['filename']} started!\n\n🆔 PID: {pid}"
            await update.callback_query.edit_message_text(text)
        else:
            await update.callback_query.edit_message_text(f"❌ Failed to start: {error}")
        
        # Refresh file list
        await asyncio.sleep(2)
        await self.show_files(update, context)

    async def stop_project(self, update: Update, context: ContextTypes.DEFAULT_TYPE, project_id: int):
        """Stop a project"""
        user_id = update.effective_user.id
        project = self.db.get_project(project_id)
        
        if not project:
            await update.callback_query.edit_message_text("Project not found.")
            return
        
        if project['user_id'] != user_id and user_id != OWNER_ID:
            await update.callback_query.answer("Access denied.", show_alert=True)
            return
        
        if project['status'] != 'running':
            await update.callback_query.answer("Project is not running.", show_alert=True)
            return
        
        # Stop process
        success, message = self.process_manager.stop_process(project_id, project['pid'])
        
        if success:
            text = f"🛑 {project['filename']} stopped successfully."
            await update.callback_query.edit_message_text(text)
        else:
            await update.callback_query.edit_message_text(f"❌ Failed to stop: {message}")
        
        # Refresh file list
        await asyncio.sleep(2)
        await self.show_files(update, context)

    async def restart_project(self, update: Update, context: ContextTypes.DEFAULT_TYPE, project_id: int):
        """Restart a project"""
        user_id = update.effective_user.id
        project = self.db.get_project(project_id)
        
        if not project:
            await update.callback_query.edit_message_text("Project not found.")
            return
        
        if project['user_id'] != user_id and user_id != OWNER_ID:
            await update.callback_query.answer("Access denied.", show_alert=True)
            return
        
        await update.callback_query.edit_message_text(f"🔄 Restarting {project['filename']}...")
        
        # Restart process
        success, pid, message = self.process_manager.restart_process(
            project_id, project['file_path'], project['log_path']
        )
        
        if success:
            text = f"✅ {project['filename']} restarted!\n\n🆔 New PID: {pid}"
            await update.callback_query.edit_message_text(text)
        else:
            await update.callback_query.edit_message_text(f"❌ Failed to restart: {message}")
        
        # Refresh file list
        await asyncio.sleep(2)
        await self.show_files(update, context)

    async def show_logs(self, update: Update, context: ContextTypes.DEFAULT_TYPE, project_id: int):
        """Show project logs"""
        user_id = update.effective_user.id
        project = self.db.get_project(project_id)
        
        if not project:
            await update.callback_query.edit_message_text("Project not found.")
            return
        
        if project['user_id'] != user_id and user_id != OWNER_ID:
            await update.callback_query.answer("Access denied.", show_alert=True)
            return
        
        success, content = self.file_manager.get_log_content(project_id, 100)
        
        if not success:
            await update.callback_query.edit_message_text(f"❌ {content}")
            return
        
        if not content.strip():
            await update.callback_query.edit_message_text("Log file is empty.")
            return
        
        # Send log content
        if len(content) > 4000:
            # Send as file
            log_file = Path(project['log_path'])
            if log_file.exists():
                await update.callback_query.message.reply_document(
                    document=open(log_file, 'rb'),
                    filename=f"{project['filename']}.log",
                    caption=f"📜 Logs for {project['filename']}"
                )
                await update.callback_query.delete_message()
        else:
            await update.callback_query.edit_message_text(
                f"📜 Logs for {project['filename']}:\n\n```\n{content}\n```",
                parse_mode='Markdown'
            )
        
        # Add back button
        keyboard = [[InlineKeyboardButton("🔙 Back to Files", callback_data="back_to_files")]]
        await update.callback_query.message.reply_text(
            "Select an option:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    async def show_project_info(self, update: Update, context: ContextTypes.DEFAULT_TYPE, project_id: int):
        """Show detailed project info"""
        user_id = update.effective_user.id
        project = self.db.get_project(project_id)
        
        if not project:
            await update.callback_query.edit_message_text("Project not found.")
            return
        
        if project['user_id'] != user_id and user_id != OWNER_ID:
            await update.callback_query.answer("Access denied.", show_alert=True)
            return
        
        file_path = Path(project['file_path'])
        log_path = Path(project['log_path'])
        
        status_emoji = {
            'running': '🟢',
            'stopped': '🔴',
            'crashed': '⚠️',
            'starting': '⏳'
        }.get(project['status'], '❓')
        
        text = (
            f"📄 File Info\n\n"
            f"📝 Name: {project['filename']}\n"
            f"📦 Size: {file_path.stat().st_size / 1024:.1f} KB\n"
            f"Status: {status_emoji} {project['status'].title()}\n"
            f"🆔 PID: {project['pid'] or 'N/A'}\n"
            f"🔄 Restarts: {project['restart_count']}\n"
            f"📁 Path: {project['file_path']}\n"
            f"📜 Log: {project['log_path']}\n"
            f"📅 Created: {project['created_at']}\n"
            f"⏰ Started: {project['start_time'] or 'Never'}\n"
            f"💾 Log Size: {log_path.stat().st_size / 1024:.1f} KB" if log_path.exists() else "No log file"
        )
        
        keyboard = [
            [InlineKeyboardButton("🔙 Back to Files", callback_data="back_to_files")]
        ]
        
        await update.callback_query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    async def confirm_delete(self, update: Update, context: ContextTypes.DEFAULT_TYPE, project_id: int):
        """Confirm project deletion"""
        project = self.db.get_project(project_id)
        if not project:
            await update.callback_query.edit_message_text("Project not found.")
            return
        
        keyboard = [
            [
                InlineKeyboardButton("✅ Confirm Delete", callback_data=f"confirm_{project_id}_delete"),
                InlineKeyboardButton("❌ Cancel", callback_data=f"project_{project_id}_view")
            ]
        ]
        
        await update.callback_query.edit_message_text(
            f"⚠️ Are you sure you want to delete {project['filename']}?\n\n"
            "This will remove the file and all logs.",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    async def delete_project(self, update: Update, context: ContextTypes.DEFAULT_TYPE, project_id: int):
        """Delete a project"""
        user_id = update.effective_user.id
        project = self.db.get_project(project_id)
        
        if not project:
            await update.callback_query.edit_message_text("Project not found.")
            return
        
        if project['user_id'] != user_id and user_id != OWNER_ID:
            await update.callback_query.answer("Access denied.", show_alert=True)
            return
        
        success, message = self.file_manager.delete_file(project_id, user_id)
        
        if success:
            await update.callback_query.edit_message_text(f"✅ {message}")
        else:
            await update.callback_query.edit_message_text(f"❌ {message}")
        
        # Refresh file list
        await asyncio.sleep(2)
        await self.show_files(update, context)

    async def show_stats(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show statistics"""
        stats = self.db.get_stats()
        
        # System stats
        cpu_percent = psutil.cpu_percent(interval=0.5)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        
        # Bot uptime
        if hasattr(self, 'start_time'):
            uptime = datetime.now() - self.start_time
            uptime_str = str(uptime).split('.')[0]
        else:
            uptime_str = "N/A"
        
        text = (
            "📊 Statistics\n\n"
            "👥 Users:\n"
            f"• Total Users: {stats['total_users']}\n\n"
            "📁 Files:\n"
            f"• Total Files: {stats['total_files']}\n"
            f"• Running: {stats['running']}\n"
            f"• Stopped: {stats['stopped']}\n"
            f"• Crashed: {stats['crashed']}\n\n"
            "💻 System:\n"
            f"• CPU Usage: {cpu_percent:.1f}%\n"
            f"• RAM Usage: {memory.percent:.1f}% ({memory.used / (1024**3):.1f}/{memory.total / (1024**3):.1f} GB)\n"
            f"• Disk Usage: {disk.percent:.1f}% ({disk.used / (1024**3):.1f}/{disk.total / (1024**3):.1f} GB)\n"
            f"• Running Processes: {stats['running']}\n\n"
            f"⏰ Bot Uptime: {uptime_str}\n\n"
            "🔄 Auto-restart: Enabled" if AUTO_RESTART_CRASHED else "🔄 Auto-restart: Disabled"
        )
        
        keyboard = [[InlineKeyboardButton("🔄 Refresh", callback_data="stats")]]
        if update.callback_query.data != "stats":
            keyboard.append([InlineKeyboardButton("🔙 Back to Main", callback_data="main")])
        
        await update.callback_query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    async def show_speed(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show bot speed"""
        start_time = time.time()
        
        # Simulate a simple operation
        await asyncio.sleep(0.1)
        
        elapsed_ms = (time.time() - start_time) * 1000
        
        text = f"⚡ Bot Speed\n\n🏓 Pong: {elapsed_ms:.0f} ms\n\n"
        text += "The bot is running smoothly!"
        
        keyboard = [[InlineKeyboardButton("🔙 Back to Main", callback_data="main")]]
        
        await update.callback_query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    async def show_send_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show send command interface"""
        user_id = update.effective_user.id
        projects = self.db.get_user_projects(user_id)
        running_projects = [p for p in projects if p['status'] == 'running']
        
        if not running_projects:
            text = "⚠️ You have no running projects.\n\nStart a project first to send commands."
            keyboard = [[InlineKeyboardButton("🔙 Back to Main", callback_data="main")]]
            await update.callback_query.edit_message_text(
                text,
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
            return
        
        text = "📤 Send Command\n\nSelect a running project to send a command:"
        keyboard = []
        
        for project in running_projects:
            keyboard.append([
                InlineKeyboardButton(f"🐍 {project['filename']}", callback_data=f"command_{project['id']}")
            ])
        
        keyboard.append([InlineKeyboardButton("🔙 Back to Main", callback_data="main")])
        
        await update.callback_query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    async def handle_file_upload(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle file upload"""
        if not context.user_data.get('waiting_for_file'):
            return
        
        user_id = update.effective_user.id
        document = update.message.document
        
        if not document:
            await update.message.reply_text("Please send a file, not a message.")
            return
        
        # Check file type
        filename = document.file_name
        if not filename.endswith(('.py', '.zip')):
            await update.message.reply_text("❌ Only .py and .zip files are allowed.")
            return
        
        # Download file
        await update.message.reply_text(f"📥 Downloading '{filename}'...")
        
        file = await document.get_file()
        file_content = await file.download_as_bytearray()
        
        # Save file
        success, file_path, error = self.file_manager.save_file(user_id, filename, file_content)
        
        if not success:
            await update.message.reply_text(f"❌ {error}")
            return
        
        await update.message.reply_text(f"✅ Downloaded '{filename}'. Processing...")
        
        # Handle zip file
        if filename.endswith('.zip'):
            success, message, python_files = self.file_manager.extract_zip(user_id, file_path)
            if not success:
                await update.message.reply_text(f"❌ {message}")
                return
            
            await update.message.reply_text(f"✅ {message}")
            
            if python_files:
                # Show main file selection
                keyboard = []
                for py_file in python_files:
                    keyboard.append([
                        InlineKeyboardButton(
                            f"▶️ {py_file}", 
                            callback_data=f"run_py_{user_id}_{py_file}"
                        )
                    ])
                keyboard.append([InlineKeyboardButton("❌ Cancel", callback_data="main")])
                
                await update.message.reply_text(
                    "Select the main Python file to run:",
                    reply_markup=InlineKeyboardMarkup(keyboard)
                )
            else:
                await update.message.reply_text("No Python files found in the archive.")
            return
        
        # Handle Python file
        # Add project to database first
        log_path = Path(file_path).parent / f"{Path(filename).stem}.log"
        project_id = self.db.add_project(user_id, filename, file_path, str(log_path), 0, "stopped")
        
        # Check for requirements.txt in user directory
        user_dir = self.file_manager.get_user_dir(user_id)
        req_file = user_dir / 'requirements.txt'
        
        if req_file.exists():
            await update.message.reply_text("📦 Installing dependencies from requirements.txt...")
            success, message = self.file_manager.install_requirements(user_id)
            await update.message.reply_text(f"✅ {message}" if success else f"❌ {message}")
        
        # Start process
        success, pid, error = self.process_manager.start_process(project_id, file_path, str(log_path))
        
        if success:
            await update.message.reply_text(
                f"✅ Python script '{filename}' started!\n\n"
                f"🆔 PID: {pid}\n\n"
                f"📜 Logs: {log_path}"
            )
        else:
            # Update status to crashed
            self.db.update_project_status(project_id, "crashed")
            await update.message.reply_text(f"❌ Failed to start: {error}")
        
        context.user_data['waiting_for_file'] = False
        
        # Show main menu
        await self.show_main_menu(update, context)

    async def handle_command_input(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle command input for running projects"""
        if not context.user_data.get('waiting_for_command'):
            return
        
        user_id = update.effective_user.id
        project_id = context.user_data.get('command_project_id')
        
        if not project_id:
            await update.message.reply_text("No project selected.")
            return
        
        project = self.db.get_project(project_id)
        if not project or project['user_id'] != user_id:
            await update.message.reply_text("Project not found or access denied.")
            return
        
        command = update.message.text
        
        # Send command to process
        success, message = self.process_manager.send_stdin(project['pid'], command)
        
        if success:
            await update.message.reply_text(f"✅ Command sent to {project['filename']}\n\n📤 {command}")
        else:
            await update.message.reply_text(f"❌ {message}")
        
        context.user_data['waiting_for_command'] = False
        context.user_data['command_project_id'] = None

    async def show_admin_projects(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show all projects in admin panel"""
        all_projects = self.db.get_all_projects()
        
        if not all_projects:
            text = "No projects found."
            keyboard = [[InlineKeyboardButton("🔙 Back to Admin", callback_data="admin_panel")]]
            await update.callback_query.edit_message_text(
                text,
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
            return
        
        text = "📊 All Projects\n\n"
        
        for project in all_projects:
            user = self.db.get_user(project['user_id'])
            username = user['username'] if user else "Unknown"
            
            status_emoji = {
                'running': '🟢',
                'stopped': '🔴',
                'crashed': '⚠️',
                'starting': '⏳'
            }.get(project['status'], '❓')
            
            text += f"{status_emoji} {project['filename']} (User: {username})\n"
            text += f"   ID: {project['id']} | PID: {project['pid'] or 'N/A'}\n\n"
        
        keyboard = [
            [InlineKeyboardButton("🔄 Refresh", callback_data="admin_projects")],
            [InlineKeyboardButton("🔙 Back to Admin", callback_data="admin_panel")]
        ]
        
        await update.callback_query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    async def show_admin_stats(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show detailed admin stats"""
        stats = self.db.get_stats()
        users = self.db.get_all_users()
        
        # System stats
        cpu_percent = psutil.cpu_percent(interval=0.5)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        
        text = (
            "📊 System Statistics\n\n"
            "👥 Users:\n"
            f"• Total Users: {stats['total_users']}\n\n"
            "📁 Projects:\n"
            f"• Total Files: {stats['total_files']}\n"
            f"• Running: {stats['running']}\n"
            f"• Stopped: {stats['stopped']}\n"
            f"• Crashed: {stats['crashed']}\n\n"
            "💻 System:\n"
            f"• CPU Usage: {cpu_percent:.1f}%\n"
            f"• RAM Usage: {memory.percent:.1f}% ({memory.used / (1024**3):.1f}/{memory.total / (1024**3):.1f} GB)\n"
            f"• Disk Usage: {disk.percent:.1f}% ({disk.used / (1024**3):.1f}/{disk.total / (1024**3):.1f} GB)\n\n"
            "👤 Users List:\n"
        )
        
        for user in users[:10]:  # Show first 10 users
            text += f"• {user['username'] or user['first_name']} (ID: {user['user_id']})\n"
        
        if len(users) > 10:
            text += f"... and {len(users) - 10} more users\n"
        
        keyboard = [
            [InlineKeyboardButton("🔄 Refresh", callback_data="admin_stats")],
            [InlineKeyboardButton("🔙 Back to Admin", callback_data="admin_panel")]
        ]
        
        await update.callback_query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    async def post_init(self, application):
        """Called after application is initialized"""
        logger.info("Bot initialized, starting monitoring...")
        await self.start_monitoring()

    def run(self):
        """Run the bot"""
        logger.info("Starting Python Hosting Bot...")
        
        # Add post_init handler
        self.application.post_init = self.post_init
        
        # Run the application
        self.application.run_polling(allowed_updates=Update.ALL_TYPES)

# ==================================================
# MAIN ENTRY POINT
# ==================================================

def main():
    """Main entry point"""
    if not BOT_TOKEN or BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        print("ERROR: Please set BOT_TOKEN in the configuration section.")
        sys.exit(1)
    
    # Create bot instance
    bot = HostingBot(BOT_TOKEN)
    
    # Run bot
    bot.run()

if __name__ == "__main__":
    main()