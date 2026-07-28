python
import sys
import sqlite3
import json
import subprocess
import platform
import requests
import time
import os
from datetime import datetime
from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *

------------------- ثوابت التهيئة -------------------

OLLAMA_URL = "http://localhost:11434"
MODEL_NAME = "llama3.2:1b"  # نموذج خفيف (~1.3GB)
OLLAMA_INSTALL_URL = "https://ollama.com/download"

------------------- قاعدة البيانات -------------------

class Database:
def init(self):
self.conn = sqlite3.connect('company_system.db')
self.cursor = self.conn.cursor()
self.create_tables()

def create_tables(self):  
    # 1. الموظفين  
    self.cursor.execute('''  
        CREATE TABLE IF NOT EXISTS employees (  
            id INTEGER PRIMARY KEY AUTOINCREMENT,  
            name TEXT, email TEXT, phone TEXT,  
            department TEXT, role TEXT, hire_date TEXT,  
            salary REAL,  
            auto_pilot INTEGER DEFAULT 0,  
            handover_instructions TEXT,  
            auto_approve_limit REAL DEFAULT 500  
        )  
    ''')  
    # 2. الإجازات  
    self.cursor.execute('''  
        CREATE TABLE IF NOT EXISTS leaves (  
            id INTEGER PRIMARY KEY AUTOINCREMENT,  
            emp_id INTEGER, type TEXT, start_date TEXT,  
            end_date TEXT, days INTEGER, status TEXT  
        )  
    ''')  
    # 3. الحضور  
    self.cursor.execute('''  
        CREATE TABLE IF NOT EXISTS attendance (  
            id INTEGER PRIMARY KEY AUTOINCREMENT,  
            emp_id INTEGER, date TEXT, check_in TEXT,  
            check_out TEXT, hours REAL  
        )  
    ''')  
    # 4. الفواتير  
    self.cursor.execute('''  
        CREATE TABLE IF NOT EXISTS invoices (  
            id INTEGER PRIMARY KEY AUTOINCREMENT,  
            customer TEXT, amount REAL, date TEXT,  
            status TEXT,  
            ai_processed INTEGER DEFAULT 0,  
            ai_decision TEXT  
        )  
    ''')  
    # 5. المشاريع  
    self.cursor.execute('''  
        CREATE TABLE IF NOT EXISTS projects (  
            id INTEGER PRIMARY KEY AUTOINCREMENT,  
            name TEXT, budget REAL, spent REAL,  
            progress REAL, start_date TEXT, end_date TEXT  
        )  
    ''')  
    # 6. الأصول  
    self.cursor.execute('''  
        CREATE TABLE IF NOT EXISTS assets (  
            id INTEGER PRIMARY KEY AUTOINCREMENT,  
            name TEXT, model TEXT, serial TEXT,  
            status TEXT, assigned_to TEXT  
        )  
    ''')  
    # 7. التذاكر  
    self.cursor.execute('''  
        CREATE TABLE IF NOT EXISTS tickets (  
            id INTEGER PRIMARY KEY AUTOINCREMENT,  
            customer TEXT, subject TEXT, status TEXT,  
            assigned_to TEXT, created_date TEXT,  
            ai_processed INTEGER DEFAULT 0,  
            ai_reply TEXT  
        )  
    ''')  
    # 8. العملاء  
    self.cursor.execute('''  
        CREATE TABLE IF NOT EXISTS customers (  
            id INTEGER PRIMARY KEY AUTOINCREMENT,  
            name TEXT, contact TEXT, phone TEXT,  
            email TEXT, type TEXT  
        )  
    ''')  
    # 9. سجل الأنشطة  
    self.cursor.execute('''  
        CREATE TABLE IF NOT EXISTS activity_logs (  
            id INTEGER PRIMARY KEY AUTOINCREMENT,  
            emp_id INTEGER,  
            action_type TEXT,  
            condition_data TEXT,  
            default_response TEXT,  
            timestamp TEXT  
        )  
    ''')  
    # 10. سجل قرارات الذكاء الاصطناعي  
    self.cursor.execute('''  
        CREATE TABLE IF NOT EXISTS ai_decisions (  
            id INTEGER PRIMARY KEY AUTOINCREMENT,  
            emp_id INTEGER,  
            decision TEXT,  
            details TEXT,  
            status TEXT,  
            timestamp TEXT  
        )  
    ''')  
    self.conn.commit()  

def execute(self, query, params=()):  
    self.cursor.execute(query, params)  
    self.conn.commit()  
    return self.cursor  

def close(self):  
    self.conn.close()

------------------- خيط تنزيل وتثبيت Ollama -------------------

class OllamaSetupThread(QThread):
progress = pyqtSignal(int)
status = pyqtSignal(str)
finished = pyqtSignal(bool, str)

def run(self):  
    try:  
        # 1. التحقق من وجود Ollama  
        self.status.emit("التحقق من وجود Ollama...")  
        if not self.check_ollama():  
            self.status.emit("Ollama غير موجود. جاري التثبيت...")  
            if not self.install_ollama():  
                self.finished.emit(False, "فشل تثبيت Ollama")  
                return  
        else:  
            self.status.emit("Ollama موجود بالفعل")  

        # 2. التحقق من وجود النموذج  
        self.status.emit(f"التحقق من النموذج {MODEL_NAME}...")  
        if not self.check_model():  
            self.status.emit(f"جاري تحميل النموذج {MODEL_NAME}...")  
            if not self.pull_model():  
                self.finished.emit(False, f"فشل تحميل النموذج {MODEL_NAME}")  
                return  
        else:  
            self.status.emit(f"النموذج {MODEL_NAME} موجود بالفعل")  

        self.finished.emit(True, "تم إعداد Ollama والنموذج بنجاح")  

    except Exception as e:  
        self.finished.emit(False, str(e))  

def check_ollama(self):  
    try:  
        response = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)  
        return response.status_code == 200  
    except:  
        return False  

def install_ollama(self):  
    system = platform.system()  
    try:  
        if system == "Windows":  
            # تنزيل المثبت وتشغيله صامتاً  
            installer_path = os.path.join(os.environ['TEMP'], 'OllamaSetup.exe')  
            self.status.emit("تحميل مثبت Ollama...")  
            url = "https://ollama.com/download/OllamaSetup.exe"  
            response = requests.get(url, stream=True)  
            total_size = int(response.headers.get('content-length', 0))  
            with open(installer_path, 'wb') as f:  
                downloaded = 0  
                for chunk in response.iter_content(chunk_size=8192):  
                    f.write(chunk)  
                    downloaded += len(chunk)  
                    if total_size:  
                        progress = int((downloaded / total_size) * 100)  
                        self.progress.emit(progress)  
            self.status.emit("تشغيل المثبت...")  
            subprocess.run([installer_path, '/S'], check=True)  
            time.sleep(5)  
            os.remove(installer_path)  
            return True  

        elif system == "Linux":  
            self.status.emit("تثبيت Ollama عبر curl...")  
            subprocess.run("curl -fsSL https://ollama.com/install.sh | sh", shell=True, check=True)  
            return True  

        elif system == "Darwin":  # macOS  
            self.status.emit("تثبيت Ollama عبر Homebrew...")  
            subprocess.run("brew install ollama", shell=True, check=True)  
            return True  

        else:  
            self.status.emit(f"نظام غير مدعوم: {system}")  
            return False  

    except Exception as e:  
        self.status.emit(f"خطأ في التثبيت: {str(e)}")  
        return False  

def check_model(self):  
    try:  
        response = requests.post(f"{OLLAMA_URL}/api/generate",   
                                json={"model": MODEL_NAME, "prompt": "test", "stream": False},  
                                timeout=10)  
        return response.status_code == 200  
    except:  
        return False  

def pull_model(self):  
    try:  
        # سحب النموذج باستخدام واجهة السحب (pull)  
        response = requests.post(f"{OLLAMA_URL}/api/pull",   
                                json={"name": MODEL_NAME},  
                                stream=True, timeout=600)  
        if response.status_code != 200:  
            return False  
        # عرض التقدم أثناء السحب  
        for line in response.iter_lines():  
            if line:  
                data = json.loads(line)  
                if 'status' in data:  
                    self.status.emit(data['status'])  
                if 'progress' in data and 'total' in data:  
                    progress = int((data['progress'] / data['total']) * 100)  
                    self.progress.emit(progress)  
        return True  
    except Exception as e:  
        self.status.emit(f"خطأ في سحب النموذج: {str(e)}")  
        return False

------------------- خيط تشغيل الذكاء الاصطناعي -------------------

class AIAutoPilotThread(QThread):
progress = pyqtSignal(str)
finished = pyqtSignal()

def __init__(self, db, emp_id, limit, instructions):  
    super().__init__()  
    self.db = db  
    self.emp_id = emp_id  
    self.limit = limit  
    self.instructions = instructions  

def run(self):  
    try:  
        self.progress.emit("بدء تشغيل الوكيل الآلي...")  
        # 1. جلب التذاكر الجديدة  
        tickets = self.db.execute("SELECT id, customer, subject FROM tickets WHERE status='جديد' AND ai_processed=0").fetchall()  
        for ticket in tickets:  
            self.progress.emit(f"معالجة التذكرة #{ticket[0]}")  
            # توليد رد ذكي باستخدام Ollama  
            prompt = f"""  
            أنت وكيل ذكي يتولى مهام الموظف أثناء غيابه.  
            تعليمات الغياب: {self.instructions}  
            حد الموافقة المالية: {self.limit}  
            التذكرة: العميل {ticket[1]}، الموضوع: {ticket[2]}  
            قم بكتابة رد احترافي ولطيف باللغة العربية، مع اقتراح حل مناسب ضمن حدود التعليمات.  
            """  
            ai_reply = self.generate_ai_response(prompt)  
            if ai_reply:  
                self.db.execute("UPDATE tickets SET status='قيد المعالجة', ai_processed=1, ai_reply=? WHERE id=?", (ai_reply, ticket[0]))  
                self.db.execute("INSERT INTO ai_decisions (emp_id, decision, details, status, timestamp) VALUES (?,?,?,?,?)",  
                                (self.emp_id, f"رد تلقائي على تذكرة #{ticket[0]}", f"العميل: {ticket[1]}", "تم التنفيذ", datetime.now().strftime("%Y-%m-%d %H:%M:%S")))  
                self.progress.emit(f"تم الرد على التذكرة #{ticket[0]}")  
            else:  
                self.progress.emit(f"فشل توليد رد للتذكرة #{ticket[0]}")  

        # 2. معالجة الفواتير المعلقة  
        invoices = self.db.execute("SELECT id, customer, amount FROM invoices WHERE status='معلقة' AND ai_processed=0").fetchall()  
        for inv in invoices:  
            self.progress.emit(f"معالجة الفاتورة #{inv[0]}")  
            # استدعاء النموذج لاتخاذ قرار  
            prompt = f"""  
            أنت وكيل ذكي يتولى مهام الموظف أثناء غيابه.  
            تعليمات الغياب: {self.instructions}  
            حد الموافقة المالية: {self.limit}  
            الفاتورة: العميل {inv[1]}، المبلغ: {inv[2]}  
            قرر هل توافق على هذه الفاتورة؟ إذا كان المبلغ أقل من الحد، اكتب "موافقة". إذا كان أكبر، اكتب "تحويل للمدير".  
            """  
            decision = self.generate_ai_response(prompt)  
            if "موافقة" in decision.lower() and inv[2] <= self.limit:  
                self.db.execute("UPDATE invoices SET status='مدفوعة', ai_processed=1, ai_decision='موافقة تلقائية (AI)' WHERE id=?", (inv[0],))  
                self.db.execute("INSERT INTO ai_decisions (emp_id, decision, details, status, timestamp) VALUES (?,?,?,?,?)",  
                                (self.emp_id, f"موافقة تلقائية على فاتورة #{inv[0]}", f"العميل: {inv[1]}, المبلغ: {inv[2]}", "تم التنفيذ", datetime.now().strftime("%Y-%m-%d %H:%M:%S")))  
                self.progress.emit(f"تمت الموافقة على الفاتورة #{inv[0]}")  
            else:  
                self.db.execute("UPDATE invoices SET status='تتطلب موافقة المدير - تجاوزت حد الأتمتة', ai_processed=1, ai_decision='رفض تلقائي (تجاوز الحد)' WHERE id=?", (inv[0],))  
                self.db.execute("INSERT INTO ai_decisions (emp_id, decision, details, status, timestamp) VALUES (?,?,?,?,?)",  
                                (self.emp_id, f"رفض تلقائي للفاتورة #{inv[0]}", f"العميل: {inv[1]}, المبلغ: {inv[2]}", "معلقة - تحتاج موافقة", datetime.now().strftime("%Y-%m-%d %H:%M:%S")))  
                self.progress.emit(f"تم رفض الفاتورة #{inv[0]} (تجاوز الحد)")  

        self.progress.emit("انتهى تشغيل الوكيل الآلي")  

    except Exception as e:  
        self.progress.emit(f"خطأ: {str(e)}")  
    finally:  
        self.finished.emit()  

def generate_ai_response(self, prompt):  
    try:  
        response = requests.post(f"{OLLAMA_URL}/api/generate",  
                                json={  
                                    "model": MODEL_NAME,  
                                    "prompt": prompt,  
                                    "stream": False,  
                                    "options": {"temperature": 0.7}  
                                },  
                                timeout=30)  
        if response.status_code == 200:  
            data = response.json()  
            return data.get('response', '').strip()  
        else:  
            return None  
    except Exception as e:  
        print(f"خطأ في استدعاء Ollama: {e}")  
        return None

------------------- التطبيق الرئيسي -------------------

class MainApp(QMainWindow):
def init(self):
super().init()
self.db = Database()
self.setWindowTitle("نظام الشركة المتكامل - AI Auto-Pilot ERP with Ollama")
self.setGeometry(50, 50, 1400, 800)
self.setStyleSheet("""
QMainWindow { background: #f0f4f8; }
QTabWidget::pane { border: 1px solid #b0bec5; border-radius: 6px; background: white; }
QTabBar::tab { padding: 10px 22px; background: #e3f2fd; border-radius: 4px; margin: 2px; }
QTabBar::tab:selected { background: #1976D2; color: white; }
QTableWidget { gridline-color: #cfd8dc; alternate-background-color: #fafafa; }
QPushButton { background: #1976D2; color: white; padding: 6px 14px; border-radius: 4px; font-weight: bold; }
QPushButton:hover { background: #1565C0; }
QPushButton#danger { background: #d32f2f; }
QPushButton#danger:hover { background: #b71c1c; }
QPushButton#success { background: #2e7d32; }
QPushButton#success:hover { background: #1b5e20; }
QPushButton#warning { background: #f57c00; }
QPushButton#warning:hover { background: #e65100; }
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox { padding: 5px; border: 1px solid #b0bec5; border-radius: 4px; }
QLabel { font-weight: bold; }
QTextEdit { border: 1px solid #b0bec5; border-radius: 4px; padding: 5px; }
QProgressBar { border-radius: 4px; text-align: center; }
QProgressBar::chunk { background: #1976D2; border-radius: 4px; }
""")

self.tabs = QTabWidget()  
    self.tabs.addTab(self.create_hr_tab(), "الموارد البشرية")  
    self.tabs.addTab(self.create_finance_tab(), "المالية")  
    self.tabs.addTab(self.create_planning_tab(), "التخطيط")  
    self.tabs.addTab(self.create_technical_tab(), "الإدارة الفنية")  
    self.tabs.addTab(self.create_customer_tab(), "خدمة الجمهور")  
    self.tabs.addTab(self.create_pr_tab(), "العلاقات العامة")  
    self.tabs.addTab(self.create_ceo_tab(), "مكتب المدير العام")  

    self.tabs.currentChanged.connect(self.on_tab_changed)  

    self.setCentralWidget(self.tabs)  
    self.statusBar().showMessage("جاري التحقق من إعدادات الذكاء الاصطناعي...")  

    # بدء فحص وتثبيت Ollama في الخلفية  
    self.setup_ollama()  

def setup_ollama(self):  
    """التحقق من Ollama وتثبيته إذا لزم الأمر"""  
    self.setup_thread = OllamaSetupThread()  
    self.setup_thread.progress.connect(self.update_setup_progress)  
    self.setup_thread.status.connect(self.update_setup_status)  
    self.setup_thread.finished.connect(self.on_setup_finished)  

    # نافذة تقدم التثبيت  
    self.setup_dialog = QDialog(self)  
    self.setup_dialog.setWindowTitle("إعداد الذكاء الاصطناعي")  
    self.setup_dialog.setModal(True)  
    self.setup_dialog.setFixedSize(400, 200)  
    layout = QVBoxLayout()  
    self.setup_label = QLabel("جاري التحقق من Ollama...")  
    self.setup_progress = QProgressBar()  
    self.setup_progress.setRange(0, 100)  
    layout.addWidget(self.setup_label)  
    layout.addWidget(self.setup_progress)  
    self.setup_cancel_btn = QPushButton("إلغاء")  
    self.setup_cancel_btn.clicked.connect(self.cancel_setup)  
    layout.addWidget(self.setup_cancel_btn)  
    self.setup_dialog.setLayout(layout)  
    self.setup_dialog.show()  

    self.setup_thread.start()  

def update_setup_progress(self, value):  
    self.setup_progress.setValue(value)  

def update_setup_status(self, status):  
    self.setup_label.setText(status)  

def on_setup_finished(self, success, message):  
    self.setup_dialog.close()  
    if success:  
        QMessageBox.information(self, "نجاح", message)  
        self.statusBar().showMessage("الذكاء الاصطناعي جاهز للعمل")  
    else:  
        QMessageBox.warning(self, "تنبيه", f"فشل إعداد الذكاء الاصطناعي:\n{message}\nيمكنك تثبيت Ollama يدوياً من {OLLAMA_INSTALL_URL}")  
        self.statusBar().showMessage("الذكاء الاصطناعي غير متوفر")  

def cancel_setup(self):  
    if hasattr(self, 'setup_thread') and self.setup_thread.isRunning():  
        self.setup_thread.terminate()  
        self.setup_thread.wait()  
    self.setup_dialog.close()  
    QMessageBox.warning(self, "إلغاء", "تم إلغاء إعداد الذكاء الاصطناعي")  

def on_tab_changed(self, index):  
    if self.tabs.tabText(index) == "مكتب المدير العام":  
        self.update_dashboard()  

# ==================== 1. الموارد البشرية ====================  
def create_hr_tab(self):  
    tab = QWidget()  
    layout = QVBoxLayout()  

    toolbar = QHBoxLayout()  
    self.search_hr = QLineEdit(); self.search_hr.setPlaceholderText("بحث باسم أو بريد...")  
    self.search_hr.textChanged.connect(self.load_employees)  
    toolbar.addWidget(self.search_hr)  
    btn_add = QPushButton("إضافة موظف"); btn_add.clicked.connect(self.add_employee)  
    toolbar.addWidget(btn_add)  
    btn_del = QPushButton("حذف"); btn_del.setObjectName("danger"); btn_del.clicked.connect(self.delete_employee)  
    toolbar.addWidget(btn_del)  
    btn_refresh = QPushButton("تحديث"); btn_refresh.clicked.connect(lambda: self.load_employees())  
    toolbar.addWidget(btn_refresh)  
    btn_handover = QPushButton("تفعيل الوكيل الآلي");  
    btn_handover.setObjectName("warning")  
    btn_handover.clicked.connect(self.open_handover_dialog)  
    toolbar.addWidget(btn_handover)  
    layout.addLayout(toolbar)  

    self.hr_table = QTableWidget()  
    self.hr_table.setColumnCount(8)  
    self.hr_table.setHorizontalHeaderLabels(["ID", "الاسم", "القسم", "الوظيفة", "الراتب", "تاريخ التعيين", "الوكيل", "حد الموافقة"])  
    self.hr_table.setSelectionBehavior(QAbstractItemView.SelectRows)  
    layout.addWidget(self.hr_table)  

    sub_tabs = QTabWidget()  
    sub_tabs.addTab(self.create_leave_tab(), "الإجازات")  
    sub_tabs.addTab(self.create_attendance_tab(), "الحضور")  
    layout.addWidget(sub_tabs)  

    tab.setLayout(layout)  
    self.load_employees()  
    return tab  

def load_employees(self):  
    keyword = self.search_hr.text()  
    if keyword:  
        data = self.db.execute("SELECT id, name, department, role, salary, hire_date, auto_pilot, auto_approve_limit FROM employees WHERE name LIKE ? OR email LIKE ?", (f'%{keyword}%', f'%{keyword}%')).fetchall()  
    else:  
        data = self.db.execute("SELECT id, name, department, role, salary, hire_date, auto_pilot, auto_approve_limit FROM employees").fetchall()  
    self.hr_table.setRowCount(len(data))  
    for i, row in enumerate(data):  
        for j, val in enumerate(row):  
            self.hr_table.setItem(i, j, QTableWidgetItem(str(val)))  

def add_employee(self):  
    dialog = QDialog(self); dialog.setWindowTitle("إضافة موظف")  
    layout = QFormLayout()  
    name = QLineEdit(); email = QLineEdit(); phone = QLineEdit()  
    dept = QComboBox(); dept.addItems(["الموارد البشرية", "المالية", "التخطيط", "الإدارة الفنية", "خدمة الجمهور", "العلاقات العامة", "مكتب المدير العام"])  
    role = QComboBox(); role.addItems(["CEO", "HR", "MANAGER", "EMPLOYEE"])  
    salary = QDoubleSpinBox(); salary.setRange(0, 100000); salary.setPrefix("$ ")  
    limit = QDoubleSpinBox(); limit.setRange(0, 10000); limit.setPrefix("$ "); limit.setValue(500)  
    layout.addRow("الاسم:", name); layout.addRow("البريد:", email); layout.addRow("الهاتف:", phone)  
    layout.addRow("القسم:", dept); layout.addRow("الوظيفة:", role); layout.addRow("الراتب:", salary)  
    layout.addRow("حد الموافقة التلقائية:", limit)  
    btn_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)  
    btn_box.accepted.connect(lambda: self.save_employee(name.text(), email.text(), phone.text(), dept.currentText(), role.currentText(), salary.value(), limit.value(), dialog))  
    btn_box.rejected.connect(dialog.reject)  
    layout.addRow(btn_box)  
    dialog.setLayout(layout)  
    dialog.exec_()  

def save_employee(self, name, email, phone, dept, role, salary, limit, dialog):  
    if not name:  
        QMessageBox.warning(self, "تنبيه", "الاسم مطلوب")  
        return  
    self.db.execute("INSERT INTO employees (name, email, phone, department, role, hire_date, salary, auto_approve_limit) VALUES (?,?,?,?,?,?,?,?)",  
                    (name, email, phone, dept, role, datetime.now().strftime("%Y-%m-%d"), salary, limit))  
    dialog.accept()  
    self.load_employees()  
    self.update_dashboard()  

def delete_employee(self):  
    row = self.hr_table.currentRow()  
    if row < 0: return  
    emp_id = int(self.hr_table.item(row, 0).text())  
    reply = QMessageBox.question(self, "تأكيد", "هل أنت متأكد من حذف هذا الموظف؟", QMessageBox.Yes | QMessageBox.No)  
    if reply == QMessageBox.Yes:  
        self.db.execute("DELETE FROM employees WHERE id=?", (emp_id,))  
        self.load_employees()  
        self.update_dashboard()  

def open_handover_dialog(self):  
    row = self.hr_table.currentRow()  
    if row < 0:  
        QMessageBox.warning(self, "تنبيه", "اختر موظفاً أولاً")  
        return  
    emp_id = int(self.hr_table.item(row, 0).text())  
    emp_name = self.hr_table.item(row, 1).text()  

    dialog = QDialog(self)  
    dialog.setWindowTitle(f"تفعيل الوكيل الآلي - {emp_name}")  
    dialog.setMinimumWidth(500)  
    layout = QVBoxLayout()  

    lbl_instructions = QLabel("تعليمات خاصة للذكاء الاصطناعي خلال غيابك:")  
    layout.addWidget(lbl_instructions)  
    instructions = QTextEdit()  
    instructions.setPlaceholderText("مثال: لا توافق على الفواتير إلا إذا كان العميل من قائمة العملاء المميزين...")  
    layout.addWidget(instructions)  

    lbl_limit = QLabel("حد المبلغ المالي للموافقة التلقائية:")  
    layout.addWidget(lbl_limit)  
    limit_spin = QDoubleSpinBox()  
    limit_spin.setRange(0, 100000)  
    limit_spin.setPrefix("$ ")  
    limit_spin.setValue(500)  
    layout.addWidget(limit_spin)  

    btn_activate = QPushButton("تفعيل الوكيل الآلي")  
    btn_activate.setObjectName("success")  
    btn_activate.clicked.connect(lambda: self.activate_auto_pilot(emp_id, instructions.toPlainText(), limit_spin.value(), dialog))  
    layout.addWidget(btn_activate)  

    btn_cancel = QPushButton("إلغاء")  
    btn_cancel.clicked.connect(dialog.reject)  
    layout.addWidget(btn_cancel)  

    dialog.setLayout(layout)  
    dialog.exec_()  

def activate_auto_pilot(self, emp_id, instructions, limit, dialog):  
    self.db.execute("UPDATE employees SET auto_pilot=1, handover_instructions=?, auto_approve_limit=? WHERE id=?",  
                    (instructions, limit, emp_id))  
    self.load_employees()  
    self.update_dashboard()  
    dialog.accept()  
    QMessageBox.information(self, "تم التفعيل", "تم تفعيل الوكيل الآلي للموظف بنجاح")  

def create_leave_tab(self):  
    tab = QWidget()  
    layout = QVBoxLayout()  
    self.leave_table = QTableWidget()  
    self.leave_table.setColumnCount(5)  
    self.leave_table.setHorizontalHeaderLabels(["الموظف", "النوع", "من", "إلى", "الحالة"])  
    layout.addWidget(self.leave_table)  
    btn = QPushButton("طلب إجازة جديد")  
    btn.clicked.connect(self.add_leave)  
    layout.addWidget(btn)  
    tab.setLayout(layout)  
    self.load_leaves()  
    return tab  

def load_leaves(self):  
    data = self.db.execute("SELECT e.name, l.type, l.start_date, l.end_date, l.status FROM leaves l LEFT JOIN employees e ON l.emp_id=e.id").fetchall()  
    self.leave_table.setRowCount(len(data))  
    for i, row in enumerate(data):  
        for j, val in enumerate(row):  
            self.leave_table.setItem(i, j, QTableWidgetItem(str(val) if val else "موظف محذوف"))  

def add_leave(self):  
    dialog = QDialog(self); dialog.setWindowTitle("طلب إجازة")  
    layout = QFormLayout()  
    emp = QComboBox()  
    employees = self.db.execute("SELECT id, name FROM employees").fetchall()  
    for e in employees: emp.addItem(e[1], e[0])  
    ltype = QComboBox(); ltype.addItems(["سنوية", "مرضية", "عارضة"])  
    start = QDateEdit(); start.setCalendarPopup(True); start.setDate(QDate.currentDate())  
    end = QDateEdit(); end.setCalendarPopup(True); end.setDate(QDate.currentDate().addDays(1))  
    btn_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)  
    btn_box.accepted.connect(lambda: self.save_leave(emp.currentData(), ltype.currentText(), start.date().toString("yyyy-MM-dd"), end.date().toString("yyyy-MM-dd"), dialog))  
    btn_box.rejected.connect(dialog.reject)  
    layout.addRow("الموظف:", emp); layout.addRow("النوع:", ltype); layout.addRow("من:", start); layout.addRow("إلى:", end); layout.addRow(btn_box)  
    dialog.setLayout(layout)  
    dialog.exec_()  

def save_leave(self, emp_id, ltype, start, end, dialog):  
    days = (QDate.fromString(end, "yyyy-MM-dd").toJulianDay() - QDate.fromString(start, "yyyy-MM-dd").toJulianDay()) + 1  
    self.db.execute("INSERT INTO leaves (emp_id, type, start_date, end_date, days, status) VALUES (?,?,?,?,?,?)",  
                    (emp_id, ltype, start, end, days, "معلق"))  
    dialog.accept()  
    self.load_leaves()  
    self.update_dashboard()  

def create_attendance_tab(self):  
    tab = QWidget()  
    layout = QVBoxLayout()  
    self.att_table = QTableWidget()  
    self.att_table.setColumnCount(4)  
    self.att_table.setHorizontalHeaderLabels(["الموظف", "التاريخ", "حضور", "انصراف"])  
    layout.addWidget(self.att_table)  
    btn = QPushButton("تسجيل حضور")  
    btn.clicked.connect(self.check_in)  
    layout.addWidget(btn)  
    tab.setLayout(layout)  
    self.load_attendance()  
    return tab  

def load_attendance(self):  
    data = self.db.execute("SELECT e.name, a.date, a.check_in, a.check_out FROM attendance a LEFT JOIN employees e ON a.emp_id=e.id").fetchall()  
    self.att_table.setRowCount(len(data))  
    for i, row in enumerate(data):  
        for j, val in enumerate(row):  
            self.att_table.setItem(i, j, QTableWidgetItem(str(val) if val else "موظف محذوف"))  

def check_in(self):  
    dialog = QDialog(self); dialog.setWindowTitle("تسجيل حضور")  
    layout = QFormLayout()  
    emp = QComboBox()  
    employees = self.db.execute("SELECT id, name FROM employees").fetchall()  
    for e in employees: emp.addItem(e[1], e[0])  
    btn_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)  
    btn_box.accepted.connect(lambda: self.save_attendance(emp.currentData(), dialog))  
    btn_box.rejected.connect(dialog.reject)  
    layout.addRow("الموظف:", emp); layout.addRow(btn_box)  
    dialog.setLayout(layout)  
    dialog.exec_()  

def save_attendance(self, emp_id, dialog):  
    today = datetime.now().strftime("%Y-%m-%d")  
    now = datetime.now().strftime("%H:%M")  
    self.db.execute("INSERT INTO attendance (emp_id, date, check_in) VALUES (?,?,?)", (emp_id, today, now))  
    dialog.accept()  
    self.load_attendance()  
    self.update_dashboard()  

# ==================== 2. المالية ====================  
def create_finance_tab(self):  
    tab = QWidget()  
    layout = QVBoxLayout()  
    toolbar = QHBoxLayout()  
    btn_add = QPushButton("فاتورة جديدة"); btn_add.clicked.connect(self.add_invoice)  
    toolbar.addWidget(btn_add)  
    btn_del = QPushButton("حذف"); btn_del.setObjectName("danger"); btn_del.clicked.connect(self.delete_invoice)  
    toolbar.addWidget(btn_del)  
    btn_refresh = QPushButton("تحديث"); btn_refresh.clicked.connect(self.load_invoices)  
    toolbar.addWidget(btn_refresh)  
    layout.addLayout(toolbar)  

    self.invoice_table = QTableWidget()  
    self.invoice_table.setColumnCount(7)  
    self.invoice_table.setHorizontalHeaderLabels(["ID", "العميل", "المبلغ", "التاريخ", "الحالة", "معالج بـ AI", "قرار AI"])  
    self.invoice_table.setSelectionBehavior(QAbstractItemView.SelectRows)  
    layout.addWidget(self.invoice_table)  

    tab.setLayout(layout)  
    self.load_invoices()  
    return tab  

def load_invoices(self):  
    data = self.db.execute("SELECT id, customer, amount, date, status, ai_processed, ai_decision FROM invoices").fetchall()  
    self.invoice_table.setRowCount(len(data))  
    for i, row in enumerate(data):  
        for j, val in enumerate(row):  
            self.invoice_table.setItem(i, j, QTableWidgetItem(str(val)))  

def add_invoice(self):  
    dialog = QDialog(self); dialog.setWindowTitle("فاتورة جديدة")  
    layout = QFormLayout()  
    customer = QLineEdit()  
    amount = QDoubleSpinBox(); amount.setRange(0, 1000000); amount.setPrefix("$ ")  
    status = QComboBox(); status.addItems(["معلقة", "مدفوعة", "غير مدفوعة"])  
    btn_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)  
    btn_box.accepted.connect(lambda: self.save_invoice(customer.text(), amount.value(), status.currentText(), dialog))  
    btn_box.rejected.connect(dialog.reject)  
    layout.addRow("العميل:", customer); layout.addRow("المبلغ:", amount); layout.addRow("الحالة:", status); layout.addRow(btn_box)  
    dialog.setLayout(layout)  
    dialog.exec_()  

def save_invoice(self, customer, amount, status, dialog):  
    if not customer:  
        QMessageBox.warning(self, "تنبيه", "اسم العميل مطلوب")  
        return  
    self.db.execute("INSERT INTO invoices (customer, amount, date, status, ai_processed, ai_decision) VALUES (?,?,?,?,?,?)",  
                    (customer, amount, datetime.now().strftime("%Y-%m-%d"), status, 0, ""))  
    dialog.accept()  
    self.load_invoices()  
    self.update_dashboard()  
    self.log_activity(None, "invoice_created", f"{customer}:{amount}", "")  

def delete_invoice(self):  
    row = self.invoice_table.currentRow()  
    if row < 0: return  
    inv_id = int(self.invoice_table.item(row, 0).text())  
    reply = QMessageBox.question(self, "تأكيد", "حذف الفاتورة؟", QMessageBox.Yes | QMessageBox.No)  
    if reply == QMessageBox.Yes:  
        self.db.execute("DELETE FROM invoices WHERE id=?", (inv_id,))  
        self.load_invoices()  
        self.update_dashboard()  

# ==================== 3. التخطيط ====================  
def create_planning_tab(self):  
    tab = QWidget()  
    layout = QVBoxLayout()  
    toolbar = QHBoxLayout()  
    btn_add = QPushButton("مشروع جديد"); btn_add.clicked.connect(self.add_project)  
    toolbar.addWidget(btn_add)  
    btn_del = QPushButton("حذف"); btn_del.setObjectName("danger"); btn_del.clicked.connect(self.delete_project)  
    toolbar.addWidget(btn_del)  
    btn_refresh = QPushButton("تحديث"); btn_refresh.clicked.connect(self.load_projects)  
    toolbar.addWidget(btn_refresh)  
    layout.addLayout(toolbar)  

    self.project_table = QTableWidget()  
    self.project_table.setColumnCount(6)  
    self.project_table.setHorizontalHeaderLabels(["ID", "المشروع", "الموازنة", "الصرف", "التقدم %", "المدة"])  
    self.project_table.setSelectionBehavior(QAbstractItemView.SelectRows)  
    layout.addWidget(self.project_table)  

    tab.setLayout(layout)  
    self.load_projects()  
    return tab  

def load_projects(self):  
    data = self.db.execute("SELECT * FROM projects").fetchall()  
    self.project_table.setRowCount(len(data))  
    for i, row in enumerate(data):  
        for j in range(6):  
            self.project_table.setItem(i, j, QTableWidgetItem(str(row[j])))  

def add_project(self):  
    dialog = QDialog(self); dialog.setWindowTitle("مشروع جديد")  
    layout = QFormLayout()  
    name = QLineEdit()  
    budget = QDoubleSpinBox(); budget.setRange(0, 1000000); budget.setPrefix("$ ")  
    spent = QDoubleSpinBox(); spent.setRange(0, 1000000); spent.setPrefix("$ ")  
    progress = QDoubleSpinBox(); progress.setRange(0, 100); progress.setSuffix(" %")  
    start = QDateEdit(); start.setCalendarPopup(True); start.setDate(QDate.currentDate())  
    end = QDateEdit(); end.setCalendarPopup(True); end.setDate(QDate.currentDate().addDays(30))  
    btn_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)  
    btn_box.accepted.connect(lambda: self.save_project(name.text(), budget.value(), spent.value(), progress.value(), start.date().toString("yyyy-MM-dd"), end.date().toString("yyyy-MM-dd"), dialog))  
    btn_box.rejected.connect(dialog.reject)  
    layout.addRow("اسم المشروع:", name); layout.addRow("الموازنة:", budget); layout.addRow("الصرف:", spent)  
    layout.addRow("التقدم:", progress); layout.addRow("بداية:", start); layout.addRow("نهاية:", end); layout.addRow(btn_box)  
    dialog.setLayout(layout)  
    dialog.exec_()  

def save_project(self, name, budget, spent, progress, start, end, dialog):  
    if not name:  
        QMessageBox.warning(self, "تنبيه", "اسم المشروع مطلوب")  
        return  
    self.db.execute("INSERT INTO projects (name, budget, spent, progress, start_date, end_date) VALUES (?,?,?,?,?,?)",  
                    (name, budget, spent, progress, start, end))  
    dialog.accept()  
    self.load_projects()  
    self.update_dashboard()  

def delete_project(self):  
    row = self.project_table.currentRow()  
    if row < 0: return  
    pid = int(self.project_table.item(row, 0).text())  
    reply = QMessageBox.question(self, "تأكيد", "حذف المشروع؟", QMessageBox.Yes | QMessageBox.No)  
    if reply == QMessageBox.Yes:  
        self.db.execute("DELETE FROM projects WHERE id=?", (pid,))  
        self.load_projects()  
        self.update_dashboard()  

# ==================== 4. الإدارة الفنية ====================  
def create_technical_tab(self):  
    tab = QWidget()  
    layout = QVBoxLayout()  
    toolbar = QHBoxLayout()  
    btn_add = QPushButton("إضافة أصل"); btn_add.clicked.connect(self.add_asset)  
    toolbar.addWidget(btn_add)  
    btn_assign = QPushButton("توزيع"); btn_assign.clicked.connect(self.assign_asset)  
    toolbar.addWidget(btn_assign)  
    btn_del = QPushButton("حذف"); btn_del.setObjectName("danger"); btn_del.clicked.connect(self.delete_asset)  
    toolbar.addWidget(btn_del)  
    btn_refresh = QPushButton("تحديث"); btn_refresh.clicked.connect(self.load_assets)  
    toolbar.addWidget(btn_refresh)  
    layout.addLayout(toolbar)  

    self.asset_table = QTableWidget()  
    self.asset_table.setColumnCount(5)  
    self.asset_table.setHorizontalHeaderLabels(["ID", "الأصل", "الموديل", "الحالة", "المسند"])  
    self.asset_table.setSelectionBehavior(QAbstractItemView.SelectRows)  
    layout.addWidget(self.asset_table)  

    tab.setLayout(layout)  
    self.load_assets()  
    return tab  

def load_assets(self):  
    data = self.db.execute("SELECT * FROM assets").fetchall()  
    self.asset_table.setRowCount(len(data))  
    for i, row in enumerate(data):  
        for j in range(5):  
            self.asset_table.setItem(i, j, QTableWidgetItem(str(row[j])))  

def add_asset(self):  
    dialog = QDialog(self); dialog.setWindowTitle("إضافة أصل")  
    layout = QFormLayout()  
    name = QLineEdit(); model = QLineEdit(); serial = QLineEdit()  
    status = QComboBox(); status.addItems(["متاح", "مخصص", "تحت الصيانة"])  
    assigned = QLineEdit(); assigned.setPlaceholderText("اسم الموظف أو فارغ")  
    btn_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)  
    btn_box.accepted.connect(lambda: self.save_asset(name.text(), model.text(), serial.text(), status.currentText(), assigned.text(), dialog))  
    btn_box.rejected.connect(dialog.reject)  
    layout.addRow("الاسم:", name); layout.addRow("الموديل:", model); layout.addRow("الرقم التسلسلي:", serial)  
    layout.addRow("الحالة:", status); layout.addRow("المسند إلى:", assigned); layout.addRow(btn_box)  
    dialog.setLayout(layout)  
    dialog.exec_()  

def save_asset(self, name, model, serial, status, assigned, dialog):  
    if not name:  
        QMessageBox.warning(self, "تنبيه", "اسم الأصل مطلوب")  
        return  
    self.db.execute("INSERT INTO assets (name, model, serial, status, assigned_to) VALUES (?,?,?,?,?)",  
                    (name, model, serial, status, assigned))  
    dialog.accept()  
    self.load_assets()  
    self.update_dashboard()  

def assign_asset(self):  
    row = self.asset_table.currentRow()  
    if row < 0:  
        QMessageBox.warning(self, "تنبيه", "اختر أصلاً أولاً")  
        return  
    asset_id = int(self.asset_table.item(row, 0).text())  
    assigned, ok = QInputDialog.getText(self, "توزيع أصل", "أدخل اسم الموظف:")  
    if ok and assigned:  
        self.db.execute("UPDATE assets SET assigned_to=?, status='مخصص' WHERE id=?", (assigned, asset_id))  
        self.load_assets()  
        self.update_dashboard()  

def delete_asset(self):  
    row = self.asset_table.currentRow()  
    if row < 0: return  
    aid = int(self.asset_table.item(row, 0).text())  
    reply = QMessageBox.question(self, "تأكيد", "حذف الأصل؟", QMessageBox.Yes | QMessageBox.No)  
    if reply == QMessageBox.Yes:  
        self.db.execute("DELETE FROM assets WHERE id=?", (aid,))  
        self.load_assets()  
        self.update_dashboard()  

# ==================== 5. خدمة الجمهور ====================  
def create_customer_tab(self):  
    tab = QWidget()  
    layout = QVBoxLayout()  
    toolbar = QHBoxLayout()  
    btn_add = QPushButton("تذكرة جديدة"); btn_add.clicked.connect(self.add_ticket)  
    toolbar.addWidget(btn_add)  
    btn_resolve = QPushButton("إغلاق"); btn_resolve.clicked.connect(self.resolve_ticket)  
    toolbar.addWidget(btn_resolve)  
    btn_del = QPushButton("حذف"); btn_del.setObjectName("danger"); btn_del.clicked.connect(self.delete_ticket)  
    toolbar.addWidget(btn_del)  
    btn_refresh = QPushButton("تحديث"); btn_refresh.clicked.connect(self.load_tickets)  
    toolbar.addWidget(btn_refresh)  
    layout.addLayout(toolbar)  

    self.ticket_table = QTableWidget()  
    self.ticket_table.setColumnCount(8)  
    self.ticket_table.setHorizontalHeaderLabels(["ID", "العميل", "الموضوع", "الحالة", "المسند", "التاريخ", "معالج بـ AI", "رد AI"])  
    self.ticket_table.setSelectionBehavior(QAbstractItemView.SelectRows)  
    layout.addWidget(self.ticket_table)  

    tab.setLayout(layout)  
    self.load_tickets()  
    return tab  

def load_tickets(self):  
    data = self.db.execute("SELECT id, customer, subject, status, assigned_to, created_date, ai_processed, ai_reply FROM tickets").fetchall()  
    self.ticket_table.setRowCount(len(data))  
    for i, row in enumerate(data):  
        for j, val in enumerate(row):  
            self.ticket_table.setItem(i, j, QTableWidgetItem(str(val)))  

def add_ticket(self):  
    dialog = QDialog(self); dialog.setWindowTitle("تذكرة جديدة")  
    layout = QFormLayout()  
    customer = QLineEdit(); subject = QLineEdit()  
    status = QComboBox(); status.addItems(["جديد", "قيد المعالجة", "مغلق"])  
    assigned = QLineEdit()  
    btn_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)  
    btn_box.accepted.connect(lambda: self.save_ticket(customer.text(), subject.text(), status.currentText(), assigned.text(), dialog))  
    btn_box.rejected.connect(dialog.reject)  
    layout.addRow("العميل:", customer); layout.addRow("الموضوع:", subject)  
    layout.addRow("الحالة:", status); layout.addRow("المسند:", assigned); layout.addRow(btn_box)  
    dialog.setLayout(layout)  
    dialog.exec_()  

def save_ticket(self, customer, subject, status, assigned, dialog):  
    if not customer or not subject:  
        QMessageBox.warning(self, "تنبيه", "العميل والموضوع مطلوبان")  
        return  
    self.db.execute("INSERT INTO tickets (customer, subject, status, assigned_to, created_date, ai_processed, ai_reply) VALUES (?,?,?,?,?,?,?)",  
                    (customer, subject, status, assigned, datetime.now().strftime("%Y-%m-%d"), 0, ""))  
    dialog.accept()  
    self.load_tickets()  
    self.update_dashboard()  
    self.log_activity(None, "ticket_created", f"{customer}:{subject}", "")  

def resolve_ticket(self):  
    row = self.ticket_table.currentRow()  
    if row < 0: return  
    tid = int(self.ticket_table.item(row, 0).text())  
    self.db.execute("UPDATE tickets SET status='مغلق' WHERE id=?", (tid,))  
    self.load_tickets()  
    self.update_dashboard()  

def delete_ticket(self):  
    row = self.ticket_table.currentRow()  
    if row < 0: return  
    tid = int(self.ticket_table.item(row, 0).text())  
    reply = QMessageBox.question(self, "تأكيد", "حذف التذكرة؟", QMessageBox.Yes | QMessageBox.No)  
    if reply == QMessageBox.Yes:  
        self.db.execute("DELETE FROM tickets WHERE id=?", (tid,))  
        self.load_tickets()  
        self.update_dashboard()  

# ==================== 6. العلاقات العامة ====================  
def create_pr_tab(self):  
    tab = QWidget()  
    layout = QVBoxLayout()  
    toolbar = QHBoxLayout()  
    self.search_pr = QLineEdit(); self.search_pr.setPlaceholderText("بحث باسم...")  
    self.search_pr.textChanged.connect(self.load_customers)  
    toolbar.addWidget(self.search_pr)  
    btn_add = QPushButton("إضافة عميل"); btn_add.clicked.connect(self.add_customer)  
    toolbar.addWidget(btn_add)  
    btn_del = QPushButton("حذف"); btn_del.setObjectName("danger"); btn_del.clicked.connect(self.delete_customer)  
    toolbar.addWidget(btn_del)  
    btn_refresh = QPushButton("تحديث"); btn_refresh.clicked.connect(lambda: self.load_customers())  
    toolbar.addWidget(btn_refresh)  
    layout.addLayout(toolbar)  

    self.customer_table = QTableWidget()  
    self.customer_table.setColumnCount(5)  
    self.customer_table.setHorizontalHeaderLabels(["ID", "الاسم", "جهة الاتصال", "الهاتف", "البريد"])  
    self.customer_table.setSelectionBehavior(QAbstractItemView.SelectRows)  
    layout.addWidget(self.customer_table)  

    tab.setLayout(layout)  
    self.load_customers()  
    return tab  

def load_customers(self):  
    keyword = self.search_pr.text()  
    if keyword:  
        data = self.db.execute("SELECT * FROM customers WHERE name LIKE ?", (f'%{keyword}%',)).fetchall()  
    else:  
        data = self.db.execute("SELECT * FROM customers").fetchall()  
    self.customer_table.setRowCount(len(data))  
    for i, row in enumerate(data):  
        for j in range(5):  
            self.customer_table.setItem(i, j, QTableWidgetItem(str(row[j])))  

def add_customer(self):  
    dialog = QDialog(self); dialog.setWindowTitle("إضافة عميل")  
    layout = QFormLayout()  
    name = QLineEdit(); contact = QLineEdit(); phone = QLineEdit(); email = QLineEdit()  
    ctype = QComboBox(); ctype.addItems(["عميل", "مورد", "شريك"])  
    btn_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)  
    btn_box.accepted.connect(lambda: self.save_customer(name.text(), contact.text(), phone.text(), email.text(), ctype.currentText(), dialog))  
    btn_box.rejected.connect(dialog.reject)  
    layout.addRow("الاسم:", name); layout.addRow("جهة الاتصال:", contact); layout.addRow("الهاتف:", phone)  
    layout.addRow("البريد:", email); layout.addRow("النوع:", ctype); layout.addRow(btn_box)  
    dialog.setLayout(layout)  
    dialog.exec_()  

def save_customer(self, name, contact, phone, email, ctype, dialog):  
    if not name:  
        QMessageBox.warning(self, "تنبيه", "الاسم مطلوب")  
        return  
    self.db.execute("INSERT INTO customers (name, contact, phone, email, type) VALUES (?,?,?,?,?)",  
                    (name, contact, phone, email, ctype))  
    dialog.accept()  
    self.load_customers()  
    self.update_dashboard()  

def delete_customer(self):  
    row = self.customer_table.currentRow()  
    if row < 0: return  
    cid = int(self.customer_table.item(row, 0).text())  
    reply = QMessageBox.question(self, "تأكيد", "حذف العميل؟", QMessageBox.Yes | QMessageBox.No)  
    if reply == QMessageBox.Yes:  
        self.db.execute("DELETE FROM customers WHERE id=?", (cid,))  
        self.load_customers()  
        self.update_dashboard()  

# ==================== 7. مكتب المدير العام ====================  
def create_ceo_tab(self):  
    tab = QWidget()  
    layout = QVBoxLayout()  

    label = QLabel("لوحة القيادة التنفيذية - نظرة شاملة على جميع الإدارات")  
    label.setStyleSheet("font-size: 20px; font-weight: bold; color: #0d47a1;")  
    layout.addWidget(label)  

    self.stats_table = QTableWidget()  
    self.stats_table.setColumnCount(2)  
    self.stats_table.setHorizontalHeaderLabels(["المؤشر", "القيمة"])  
    self.stats_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)  
    layout.addWidget(self.stats_table)  

    ai_label = QLabel("سجل القرارات المتخذة بواسطة AI Auto-Pilot")  
    ai_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #1a237e; margin-top: 20px;")  
    layout.addWidget(ai_label)  

    self.ai_decision_table = QTableWidget()  
    self.ai_decision_table.setColumnCount(5)  
    self.ai_decision_table.setHorizontalHeaderLabels(["الموظف", "القرار", "التفاصيل", "الحالة", "التاريخ"])  
    self.ai_decision_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)  
    layout.addWidget(self.ai_decision_table)  

    btn_refresh = QPushButton("تحديث الإحصائيات")  
    btn_refresh.clicked.connect(self.update_dashboard)  
    layout.addWidget(btn_refresh)  

    # زر تشغيل الوكيل الآلي مع خيط منفصل  
    btn_run_ai = QPushButton("تشغيل الوكيل الآلي الآن (باستخدام Ollama)")  
    btn_run_ai.setObjectName("warning")  
    btn_run_ai.clicked.connect(self.run_ai_auto_pilot_threaded)  
    layout.addWidget(btn_run_ai)  

    # مؤشر التقدم لعملية الوكيل  
    self.ai_progress_label = QLabel("")  
    layout.addWidget(self.ai_progress_label)  

    tab.setLayout(layout)  
    self.update_dashboard()  
    return tab  

def update_dashboard(self):  
    stats = [  
        ("إجمالي الموظفين", self.db.execute("SELECT COUNT(*) FROM employees").fetchone()[0]),  
        ("إجمالي الفواتير", self.db.execute("SELECT COUNT(*) FROM invoices").fetchone()[0]),  
        ("إجمالي المشاريع", self.db.execute("SELECT COUNT(*) FROM projects").fetchone()[0]),  
        ("إجمالي الأصول", self.db.execute("SELECT COUNT(*) FROM assets").fetchone()[0]),  
        ("التذاكر المفتوحة", self.db.execute("SELECT COUNT(*) FROM tickets WHERE status!='مغلق'").fetchone()[0]),  
        ("إجمالي العملاء", self.db.execute("SELECT COUNT(*) FROM customers").fetchone()[0]),  
        ("الإجازات المعلقة", self.db.execute("SELECT COUNT(*) FROM leaves WHERE status='معلق'").fetchone()[0]),  
        ("الموظفين مع الوكيل الآلي", self.db.execute("SELECT COUNT(*) FROM employees WHERE auto_pilot=1").fetchone()[0]),  
        ("قرارات AI المنفذة", self.db.execute("SELECT COUNT(*) FROM ai_decisions").fetchone()[0]),  
    ]  
    self.stats_table.setRowCount(len(stats))  
    for i, (key, val) in enumerate(stats):  
        self.stats_table.setItem(i, 0, QTableWidgetItem(key))  
        self.stats_table.setItem(i, 1, QTableWidgetItem(str(val)))  

    ai_data = self.db.execute('''  
        SELECT e.name, a.decision, a.details, a.status, a.timestamp  
        FROM ai_decisions a  
        LEFT JOIN employees e ON a.emp_id = e.id  
        ORDER BY a.timestamp DESC LIMIT 30  
    ''').fetchall()  
    self.ai_decision_table.setRowCount(len(ai_data))  
    for i, row in enumerate(ai_data):  
        for j, val in enumerate(row):  
            self.ai_decision_table.setItem(i, j, QTableWidgetItem(str(val) if val else "موظف محذوف"))  

# ==================== تسجيل الأنشطة ====================  
def log_activity(self, emp_id, action_type, condition_data, default_response=""):  
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")  
    self.db.execute("INSERT INTO activity_logs (emp_id, action_type, condition_data, default_response, timestamp) VALUES (?,?,?,?,?)",  
                    (emp_id, action_type, condition_data, default_response, timestamp))  

# ==================== تشغيل الوكيل الآلي مع خيط ====================  
def run_ai_auto_pilot_threaded(self):  
    # جلب الموظفين المفعل لهم الوكيل  
    employees = self.db.execute("SELECT id, auto_approve_limit, handover_instructions FROM employees WHERE auto_pilot=1").fetchall()  
    if not employees:  
        QMessageBox.information(self, "تنبيه", "لا يوجد موظفون مفعل لهم الوكيل الآلي")  
        return  

    # تشغيل خيط لكل موظف (أو خيط واحد للجميع)  
    self.ai_thread = AIAutoPilotThread(self.db, employees[0][0], employees[0][1], employees[0][2])  
    self.ai_thread.progress.connect(self.update_ai_progress)  
    self.ai_thread.finished.connect(self.on_ai_finished)  
    self.ai_thread.start()  
    self.ai_progress_label.setText("جاري تشغيل الوكيل الآلي...")  

def update_ai_progress(self, message):  
    self.ai_progress_label.setText(message)  

def on_ai_finished(self):  
    self.ai_progress_label.setText("انتهى تشغيل الوكيل الآلي")  
    self.update_dashboard()  
    QMessageBox.information(self, "تم التنفيذ", "تم تشغيل الوكيل الآلي بنجاح")  

# ------------------- الإغلاق الآمن -------------------  
def closeEvent(self, event):  
    reply = QMessageBox.question(self, 'تأكيد الخروج', 'هل أنت متأكد من الخروج؟',  
                                 QMessageBox.Yes | QMessageBox.No, QMessageBox.No)  
    if reply == QMessageBox.Yes:  
        self.db.close()  
        event.accept()  
    else:  
        event.ignore()

------------------- تشغيل التطبيق -------------------

if name == "main":
app = QApplication(sys.argv)
window = MainApp()
window.show()
sys.exit(app.exec_())
