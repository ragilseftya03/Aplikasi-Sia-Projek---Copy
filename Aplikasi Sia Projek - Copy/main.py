import os, sys
from datetime import datetime, date
from decimal import Decimal, ROUND_HALF_UP
from database import AuditLog

# PyQt imports
from PyQt5 import QtWidgets, QtCore, QtGui
from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QLineEdit, QPushButton, QVBoxLayout,
    QHBoxLayout, QFormLayout, QMessageBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QComboBox, QDialog, QFileDialog, QDateEdit,
    QFrame, QStackedWidget, QMainWindow, QSizePolicy
)
from PyQt5.QtCore import Qt, QDate

# Import Database Modules
import bcrypt
from sqlalchemy import func
from database import (
    init_db, SessionLocal, D, log_action,
    User, ChartOfAccount, Period, OpeningBalance, Transaction, 
    JournalEntry, Customer, Vendor, Invoice, Asset
)

# reportlab optional
try:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    REPORTLAB = True
except:
    REPORTLAB = False

# --- UTILS (Currency & Config) ---
CURRENCY_FILE = "currency.txt"
DEFAULT_CURRENCY = "IDR"

def load_currency():
    try:
        if os.path.exists(CURRENCY_FILE):
            with open(CURRENCY_FILE,"r",encoding="utf-8") as f:
                c = f.read().strip();
                if c: return c
    except:
        pass
    return DEFAULT_CURRENCY

def save_currency(code):
    try:
        with open(CURRENCY_FILE,"w",encoding="utf-8") as f:
            f.write(code)
    except:
        pass

def format_money(value, currency=None):
    if currency is None:
        currency = load_currency()
    try:
        v = D(value)
        s = f"{v:,.2f}"
        return f"{currency} {s}"
    except:
        return f"{currency} 0.00"

def gen_ref(pref="TX"):
    return f"{pref}-{int(datetime.utcnow().timestamp())}"

def get_active_period():
    fname = "active_period.txt"
    if not os.path.exists(fname): return None
    try:
        pid = int(open(fname,"r").read().strip())
        s = SessionLocal(); p = s.query(Period).get(pid); s.close(); return p
    except:
        return None

def set_active_period(pid:int):
    with open("active_period.txt","w") as f: f.write(str(pid))

def export_table_pdf(title, columns, rows, path):
    if not REPORTLAB:
        raise RuntimeError("reportlab not available")
    c = canvas.Canvas(path, pagesize=A4)
    w,h = A4
    c.setFont("Helvetica-Bold", 14); c.drawString(40, h-40, title)
    y = h-70; c.setFont("Helvetica", 9)
    x_positions = []
    col_width = (w - 80)/len(columns)
    for i in range(len(columns)):
        x_positions.append(40 + i*col_width)
    for xi, col in zip(x_positions, columns):
        c.drawString(xi, y, str(col))
    y -= 14
    for row in rows:
        for xi, cell in zip(x_positions, row):
            c.drawString(xi, y, str(cell))
        y -= 12
        if y < 60:
            c.showPage(); y = h-40
    c.save()

# --- GUI CLASSES ---

class LoginWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Sistem Informasi Akuntansi - Login")
        # Set window maximized (full screen like normal apps)
        self.setWindowState(Qt.WindowMaximized)
        self._build_ui()

    def _build_ui(self):
        # Main wrapper
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # Layout utama background (Vertical)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setAlignment(Qt.AlignCenter) # Center everything
        
        # Background style
        central_widget.setStyleSheet("""
            QWidget {
                background-color: #047857; /* Emerald Green Background */
            }
        """)

        # --- Login Card (Frame di tengah) ---
        self.card = QFrame()
        self.card.setFixedSize(450, 550) # Ukuran fix untuk area login
        self.card.setStyleSheet("""
            QFrame {
                background-color: #ffffff;
                border-radius: 15px;
                padding: 20px;
            }
            QLabel {
                color: #333;
                font-family: 'Segoe UI', sans-serif;
                background-color: transparent;
            }
            QLineEdit {
                border: 2px solid #e5e7eb;
                border-radius: 8px;
                padding: 10px;
                font-size: 14px;
                background-color: #f9fafb;
                color: #1f2937;
            }
            QLineEdit:focus {
                border: 2px solid #059669;
            }
            QPushButton {
                background-color: #059669;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 12px;
                font-weight: bold;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #047857;
            }
            QPushButton#SecondaryBtn {
                background-color: transparent;
                color: #059669;
                border: 1px solid #059669;
            }
            QPushButton#SecondaryBtn:hover {
                background-color: #ecfdf5;
            }
        """)

        card_layout = QVBoxLayout(self.card)
        card_layout.setSpacing(15)
        card_layout.setContentsMargins(40, 40, 40, 40)

        # Title
        lbl_title = QLabel("TripBalance")
        lbl_title.setAlignment(Qt.AlignCenter)
        lbl_title.setStyleSheet("font-size: 28px; font-weight: bold; color: #064e3b; margin-bottom: 5px;")
        card_layout.addWidget(lbl_title)

        lbl_sub = QLabel("Accounting System Login")
        lbl_sub.setAlignment(Qt.AlignCenter)
        lbl_sub.setStyleSheet("font-size: 14px; color: #6b7280; margin-bottom: 20px;")
        card_layout.addWidget(lbl_sub)

        # Form Fields
        self.login_id = QLineEdit()
        self.login_id.setPlaceholderText("Username / Login ID")
        card_layout.addWidget(self.login_id)

        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.Password)
        self.password.setPlaceholderText("Password")
        card_layout.addWidget(self.password)

        # Buttons
        card_layout.addSpacing(10)
        btn_login = QPushButton("SIGN IN")
        btn_login.setCursor(Qt.PointingHandCursor)
        btn_login.clicked.connect(self.login)
        card_layout.addWidget(btn_login)

        btn_register = QPushButton("Create New Account")
        btn_register.setObjectName("SecondaryBtn")
        btn_register.setCursor(Qt.PointingHandCursor)
        btn_register.clicked.connect(self.show_register_dialog)
        card_layout.addWidget(btn_register)
        
        card_layout.addStretch()
        
        # Add card to main layout
        main_layout.addWidget(self.card)

    def show_register_dialog(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Register New User")
        dlg.setFixedSize(400, 300)
        dlg.setStyleSheet("""
            QDialog { background-color: white; }
            QLineEdit { padding: 8px; border: 1px solid #ccc; border-radius: 4px; }
            QPushButton { padding: 8px; background-color: #059669; color: white; border-radius: 4px; }
        """)
        layout = QFormLayout(dlg)
        r_name = QLineEdit()
        r_login = QLineEdit()
        r_pw = QLineEdit(); r_pw.setEchoMode(QLineEdit.Password)
        
        layout.addRow("Full Name:", r_name)
        layout.addRow("Login ID:", r_login)
        layout.addRow("Password:", r_pw)
        
        btn = QPushButton("Register")
        layout.addRow(btn)
        
        def do_reg():
            name = r_name.text().strip(); login = r_login.text().strip(); pw = r_pw.text().strip()
            if not name or not login or not pw:
                QMessageBox.warning(dlg,"Validasi","Lengkapi field"); return
            if len(pw) < 6:
                QMessageBox.warning(dlg,"Password","Minimal 6 karakter"); return
            s = SessionLocal()
            try:
                if s.query(User).filter(User.login_id == login).first():
                    QMessageBox.warning(dlg,"Duplikat","Login ID sudah ada"); return
                hashed = bcrypt.hashpw(pw.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
                s.add(User(name=name, login_id=login, password_hash=hashed)); s.commit()
                QMessageBox.information(dlg,"Sukses","Akun dibuat"); dlg.accept()
            except Exception as e:
                s.rollback(); QMessageBox.critical(dlg,"Error", str(e))
            finally:
                s.close()

        btn.clicked.connect(do_reg)
        dlg.exec_()

    def login(self):
        login = self.login_id.text().strip(); pw = self.password.text().strip()
        if not login or not pw:
            QMessageBox.warning(self,"Validasi","Isi login & password"); return
        s = SessionLocal()
        try:
            u = s.query(User).filter(User.login_id == login).first()
            if not u or not bcrypt.checkpw(pw.encode('utf-8'), u.password_hash.encode('utf-8')):
                QMessageBox.warning(self,"Gagal","Login ID atau password salah"); return
            log_action(u.login_id, "login")
            self.mainw = MainWindow(u); self.mainw.showMaximized(); self.close()
        finally:
            s.close()

# --- MAIN WINDOW & SUB-PAGES (Same Logic, Updated Imports) ---

class MainWindow(QtWidgets.QMainWindow):
    def __init__(self, user):
        super().__init__()
        self.user = user
        self.setWindowTitle(f"TripBalance - {user.name}")
        self.resize(1920, 1080)
        self.pages = {}
        self._build_ui()

    def _build_ui(self):
        self.setStyleSheet("""
            QWidget {
                background-color: #ffffff;
                font-family: Segoe UI, Arial;
                font-size: 10pt;
            }
            QLabel#AppTitle {
                color: #ecfdf5;
                font-size: 18px;
                font-weight: bold;
            }
        """)
        central = QWidget()
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # SIDEBAR
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setMinimumWidth(220)
        sidebar.setMaximumWidth(260)
        sidebar.setStyleSheet("""
            QFrame#Sidebar {
                background-color: #064e3b;
                color: #ecfdf5;
            }
        """)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(16, 16, 16, 16)
        side_layout.setSpacing(10)
        side_layout.addSpacing(16)

        def make_side_button(text, handler):
            btn = QPushButton(text)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #059669;
                    color: #ffffff;
                    padding: 8px 12px;
                    border-radius: 8px;
                    text-align: left;
                    font-weight: 500;
                }
                QPushButton:hover {
                    background-color: #10b981;
                }
            """)
            btn.setMinimumHeight(36)
            btn.clicked.connect(handler)
            side_layout.addWidget(btn)
            return btn

        self.btn_dashboard = make_side_button("Dashboard", lambda: self.switch_page("dashboard"))
        side_layout.addSpacing(6)
        self.btn_period   = make_side_button("Periode", lambda: self.switch_page("period"))
        self.btn_coa      = make_side_button("Chart of Accounts", lambda: self.switch_page("coa"))
        self.btn_opening  = make_side_button("Opening Balances", lambda: self.switch_page("opening"))
        self.btn_journal  = make_side_button("General Journal", lambda: self.switch_page("journal"))
        self.btn_asset    = make_side_button("Assets Depreciation", lambda: self.switch_page("asset"))
        self.btn_ar       = make_side_button("Subsidiary AR", lambda: self.switch_page("ar"))
        self.btn_ap       = make_side_button("Subsidiary AP", lambda: self.switch_page("ap"))
        self.btn_reports  = make_side_button("Reports", lambda: self.switch_page("reports"))
        self.btn_close    = make_side_button("Close Period", lambda: self.switch_page("close_period"))
        side_layout.addStretch()

        # MAIN AREA
        main_area = QFrame()
        main_layout = QVBoxLayout(main_area)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(12)

        header_frame = QFrame()
        header_frame.setStyleSheet("""
            QFrame {
                background-color: #ecfdf5;
                border-radius: 12px;
            }
        """)
        header_layout = QHBoxLayout(header_frame)
        header_layout.setContentsMargins(12, 8, 12, 8)
        lbl_welcome = QLabel(f"Halo, {self.user.name}")
        lbl_welcome.setStyleSheet("font-size:20px; font-weight:bold; color:#064e3b;")
        header_layout.addWidget(lbl_welcome)
        header_layout.addStretch()
        self.currency_combo = QComboBox()
        currencies = ["IDR","USD","EUR","SGD","JPY","CUSTOM"]
        self.currency_combo.addItems(currencies)
        loaded = load_currency()
        if loaded in currencies:
            self.currency_combo.setCurrentText(loaded)
        else:
            self.currency_combo.addItem(loaded); self.currency_combo.setCurrentText(loaded)
        self.currency_combo.currentTextChanged.connect(self.currency_changed)
        lbl_curr = QLabel("Currency:")
        lbl_curr.setStyleSheet("color:#047857; font-weight:500;")
        header_layout.addWidget(lbl_curr)
        header_layout.addWidget(self.currency_combo)
        main_layout.addWidget(header_frame)

        self.stack = QStackedWidget()
        main_layout.addWidget(self.stack)
        self._create_pages()
        for key, widget in self.pages.items():
            self.stack.addWidget(widget)
        self.switch_page("dashboard")
        root.addWidget(sidebar)
        root.addWidget(main_area)
        self.setCentralWidget(central)

    def _create_pages(self):
        dash = QWidget()
        dv = QVBoxLayout(dash)
        dv.setContentsMargins(8, 8, 8, 8)
        dv.setSpacing(8)
        lbl1 = QLabel("Dashboard")
        lbl1.setStyleSheet("font-size:18px; font-weight:bold; color:#064e3b;")
        dv.addWidget(lbl1)
        info = QLabel(
            "Gunakan menu di sebelah kiri untuk mengelola periode, COA, jurnal umum,\n"
            "subsidiary ledger, aset & penyusutan, serta laporan keuangan."
        )
        info.setStyleSheet("color:#047857;")
        dv.addWidget(info)
        dv.addStretch()

        page_period   = PeriodDialog(self)
        page_coa      = COADialog(self)
        page_opening  = OpeningDialog(self)
        page_journal  = GeneralJournalDialog(self, self.user)
        page_asset    = AssetDialog(self)
        page_ar       = SubsidiaryLedgerDialog(self, "customer")
        page_ap       = SubsidiaryLedgerDialog(self, "vendor")
        page_reports  = ReportsDialog(self)
        page_close    = ClosePeriodDialog(self)

        self.pages = {
            "dashboard":    dash,
            "period":       page_period,
            "coa":          page_coa,
            "opening":      page_opening,
            "journal":      page_journal,
            "asset":        page_asset,
            "ar":           page_ar,
            "ap":           page_ap,
            "reports":      page_reports,
            "close_period": page_close,
        }

    def switch_page(self, key: str):
        widget = self.pages.get(key)
        if widget is not None:
            self.stack.setCurrentWidget(widget)

    def currency_changed(self, txt):
        if txt == "CUSTOM":
            cur, ok = QtWidgets.QInputDialog.getText(self, "Custom Currency", "Enter currency code (e.g. IDR, MYR):")
            if ok and cur:
                save_currency(cur.strip().upper())
                if self.currency_combo.findText(cur.strip().upper()) == -1:
                    self.currency_combo.addItem(cur.strip().upper())
                self.currency_combo.setCurrentText(cur.strip().upper())
            else:
                self.currency_combo.setCurrentText(load_currency())
        else:
            save_currency(txt)

# --- DIALOG CLASSES (Copied logic, adjusted imports if needed) ---

class PeriodDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent); self.setWindowTitle("Periods"); self.resize(600,380)
        v=QVBoxLayout()
        self.table = QTableWidget(0,5); self.table.setHorizontalHeaderLabels(["ID","Name","Start","End","Status"]); self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        v.addWidget(self.table)
        f = QFormLayout()
        self.pname = QLineEdit()
        self.pstart = QDateEdit(); self.pstart.setCalendarPopup(True); self.pstart.setDate(QDate.currentDate())
        self.pend = QDateEdit(); self.pend.setCalendarPopup(True); self.pend.setDate(QDate.currentDate())
        f.addRow("Name:", self.pname); f.addRow("Start:", self.pstart); f.addRow("End:", self.pend)
        v.addLayout(f)
        h = QHBoxLayout()
        bcreate = QPushButton("Create"); bcreate.clicked.connect(self.create_period)
        brefresh = QPushButton("Refresh"); brefresh.clicked.connect(self.load_periods)
        bset = QPushButton("Set Active"); bset.clicked.connect(self.set_active)
        h.addWidget(bcreate); h.addWidget(brefresh); h.addWidget(bset)
        v.addLayout(h)
        self.setLayout(v); self.load_periods()
    def load_periods(self):
        self.table.setRowCount(0); s = SessionLocal()
        try:
            for p in s.query(Period).order_by(Period.start_date.desc()).all():
                i = self.table.rowCount(); self.table.insertRow(i)
                self.table.setItem(i,0,QTableWidgetItem(str(p.id))); self.table.setItem(i,1,QTableWidgetItem(p.name))
                self.table.setItem(i,2,QTableWidgetItem(p.start_date.strftime("%Y-%m-%d"))); self.table.setItem(i,3,QTableWidgetItem(p.end_date.strftime("%Y-%m-%d")))
                self.table.setItem(i,4,QTableWidgetItem("Closed" if p.is_closed else "Open"))
        finally:
            s.close()
    def create_period(self):
        name = self.pname.text().strip()
        sd = self.pstart.date().toPyDate(); ed = self.pend.date().toPyDate()
        if sd > ed:
            QMessageBox.warning(self,"Tanggal","Start > End"); return
        s = SessionLocal()
        try:
            s.add(Period(name=name, start_date=sd, end_date=ed)); s.commit(); QMessageBox.information(self,"Sukses","Periode dibuat"); self.load_periods()
        except Exception as e:
            s.rollback(); QMessageBox.critical(self,"Error", str(e))
        finally:
            s.close()
    def set_active(self):
        r = self.table.currentRow()
        if r < 0: QMessageBox.warning(self,"Pilih","Pilih periode"); return
        pid = int(self.table.item(r,0).text()); set_active_period(pid); QMessageBox.information(self,"Sukses","Periode aktif disimpan")

class COADialog(QDialog):
    def __init__(self,parent=None):
        super().__init__(parent); self.setWindowTitle("Chart of Accounts"); self.resize(720,480)
        v=QVBoxLayout(); self.table = QTableWidget(0,4); self.table.setHorizontalHeaderLabels(["ID","Code","Name","Group"]); self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); v.addWidget(self.table)
        f=QFormLayout(); self.code=QLineEdit(); self.name=QLineEdit(); self.group=QComboBox(); self.group.addItems(["Asset","Liability","Equity","Revenue","Expense"]); f.addRow("Code:", self.code); f.addRow("Name:", self.name); f.addRow("Group:", self.group)
        v.addLayout(f)
        h=QHBoxLayout(); badd=QPushButton("Add"); badd.clicked.connect(self.add); bdel=QPushButton("Delete"); bdel.clicked.connect(self.delete); bref=QPushButton("Refresh"); bref.clicked.connect(self.load_coa)
        h.addWidget(badd); h.addWidget(bdel); h.addWidget(bref); v.addLayout(h)
        self.setLayout(v); self.load_coa()
    def load_coa(self):
        self.table.setRowCount(0); s=SessionLocal()
        try:
            for c in s.query(ChartOfAccount).order_by(ChartOfAccount.code).all():
                i=self.table.rowCount(); self.table.insertRow(i); self.table.setItem(i,0,QTableWidgetItem(str(c.id))); self.table.setItem(i,1,QTableWidgetItem(c.code)); self.table.setItem(i,2,QTableWidgetItem(c.name)); self.table.setItem(i,3,QTableWidgetItem(c.group))
        finally: s.close()
    def add(self):
        if not self.code.text().strip() or not self.name.text().strip():
            QMessageBox.warning(self,"Validasi","Isi code & name"); return
        s=SessionLocal()
        try:
            if s.query(ChartOfAccount).filter(func.lower(ChartOfAccount.code)==self.code.text().strip().lower()).first():
                QMessageBox.warning(self,"Duplikat","Code sudah ada"); return
            s.add(ChartOfAccount(code=self.code.text().strip(), name=self.name.text().strip(), group=self.group.currentText())); s.commit(); QMessageBox.information(self,"Sukses","Akun ditambahkan"); self.load_coa()
        except Exception as e: s.rollback(); QMessageBox.critical(self,"Error", str(e))
        finally: s.close()
    def delete(self):
        r=self.table.currentRow();
        if r < 0: QMessageBox.warning(self,"Pilih","Pilih akun"); return
        aid = int(self.table.item(r,0).text()); s=SessionLocal()
        try:
            a = s.query(ChartOfAccount).get(aid); s.delete(a); s.commit(); QMessageBox.information(self,"Terhapus","Akun dihapus"); self.load_coa()
        except Exception as e: s.rollback(); QMessageBox.critical(self,"Error", str(e))
        finally: s.close()

class OpeningDialog(QDialog):
    def __init__(self,parent=None):
        super().__init__(parent); self.setWindowTitle("Opening Balances"); self.resize(960,620)
        v=QVBoxLayout()
        p = get_active_period()
        self.active_label = QLabel(f"Active period: {p.name if p else '(none)'}"); v.addWidget(self.active_label)
        self.table = QTableWidget(0,4); self.table.setHorizontalHeaderLabels(["ID","Account Number","Name","Opening Balance"]); self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); v.addWidget(self.table)
        h = QHBoxLayout(); b_load = QPushButton("Load COA"); b_load.clicked.connect(self.load_coa); b_save = QPushButton("Save & Post Opening"); b_save.clicked.connect(self.save_opening); h.addWidget(b_load); h.addWidget(b_save); v.addLayout(h)
        self.balance_label = QLabel(format_money("0.00")); v.addWidget(self.balance_label)
        self.setLayout(v); self.load_coa()
    def load_coa(self):
        self.table.setRowCount(0); s=SessionLocal()
        try:
            for c in s.query(ChartOfAccount).order_by(ChartOfAccount.code).all():
                i = self.table.rowCount(); self.table.insertRow(i)
                self.table.setItem(i,0,QTableWidgetItem(str(c.id))); self.table.setItem(i,1,QTableWidgetItem(c.code)); self.table.setItem(i,2,QTableWidgetItem(c.name))
                itm = QTableWidgetItem("0.00"); itm.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter); self.table.setItem(i,3, itm)
        finally: s.close()
    def save_opening(self):
        p = get_active_period()
        if not p: QMessageBox.warning(self,"Period","Set active period terlebih dahulu"); return
        s = SessionLocal()
        try:
            s.query(OpeningBalance).filter(OpeningBalance.period_id==p.id).delete()
            for tx in s.query(Transaction).filter(Transaction.ttype=="OPENING", Transaction.period_id==p.id).all():
                s.query(JournalEntry).filter(JournalEntry.transaction_id==tx.id).delete(); s.delete(tx)
            s.commit()
            entries = []
            total_debit = D("0.00"); total_credit = D("0.00")
            for r in range(self.table.rowCount()):
                coa_id = int(self.table.item(r,0).text())
                amt_text = self.table.item(r,3).text().strip().replace(",","")
                amt = D(amt_text)
                s.add(OpeningBalance(coa_id=coa_id, amount=amt, period_id=p.id))
                if amt == D("0.00"):
                    debit = D("0.00"); credit = D("0.00")
                elif amt > 0:
                    debit = amt; credit = D("0.00"); total_debit += debit
                else:
                    debit = D("0.00"); credit = abs(amt); total_credit += credit
                entries.append((coa_id, debit, credit))
            s.commit()
            diff = (total_debit - total_credit).quantize(Decimal("0.01"))
            if diff != D("0.00"):
                oe = s.query(ChartOfAccount).filter(ChartOfAccount.group=="Equity").first()
                if not oe:
                    oe = ChartOfAccount(code="3-3000", name="Opening Equity", group="Equity"); s.add(oe); s.commit()
                if diff > 0:
                    entries.append((oe.id, D("0.00"), diff)); total_credit += diff
                else:
                    entries.append((oe.id, abs(diff), D("0.00"))); total_debit += abs(diff)
            if total_debit != total_credit:
                QMessageBox.critical(self,"Balance Error","Totals not balanced after balancing entry"); s.rollback(); return
            txn = Transaction(ref=gen_ref("OPEN"), ttype="OPENING", date=p.start_date, description=f"Opening balances for {p.name}", period_id=p.id)
            s.add(txn); s.commit()
            for coa_id, debit, credit in entries:
                s.add(JournalEntry(transaction_id=txn.id, coa_id=coa_id, debit=debit, credit=credit))
            s.commit()
            QMessageBox.information(self,"Sukses","Opening balances saved and journal posted")
            self.balance_label.setText(format_money(str(total_debit - total_credit)))
        except Exception as e:
            s.rollback(); QMessageBox.critical(self,"Error", str(e))
        finally:
            s.close()

class GeneralJournalDialog(QDialog):
    def __init__(self, parent=None, user=None):
        super().__init__(parent)
        self.user = user
        self.setWindowTitle("General Journal")
        self.resize(1220,820)
        self._build_ui()
    def _build_ui(self):
        v = QVBoxLayout()
        form = QFormLayout()
        self.ref = QLineEdit(gen_ref("GJ"))
        self.date = QDateEdit(); self.date.setCalendarPopup(True); self.date.setDate(QDate.currentDate())
        self.memo = QLineEdit()
        form.addRow("Ref:", self.ref); form.addRow("Date:", self.date); form.addRow("Memo:", self.memo)
        self.is_adjustment_checkbox = QtWidgets.QCheckBox("Mark as Adjustment (Penyesuaian)")
        form.addRow(self.is_adjustment_checkbox)
        hparty = QHBoxLayout()
        self.party_type = QComboBox(); self.party_type.addItems(["None","Customer","Vendor"])
        self.party_select = QComboBox(); self.party_select.addItem("", "")
        btn_addparty = QPushButton("Add Party"); btn_addparty.clicked.connect(self.add_party_dialog)
        hparty.addWidget(QLabel("Party:")); hparty.addWidget(self.party_type); hparty.addWidget(self.party_select); hparty.addWidget(btn_addparty)
        self.auto_invoice = QtWidgets.QCheckBox("Auto-create Invoice for Customer Revenue"); self.auto_invoice.setChecked(True)
        hparty.addWidget(self.auto_invoice)
        form.addRow(hparty)
        v.addLayout(form)
        self.table = QTableWidget(0,8)
        self.table.setHorizontalHeaderLabels(["Account Number","Name","Debit","Credit","Memo","Party","Tax","CurrencyAmt"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        v.addWidget(self.table)
        btn_h = QHBoxLayout()
        b_add = QPushButton("Add Line"); b_add.clicked.connect(self.add_line)
        b_rm = QPushButton("Remove Line"); b_rm.clicked.connect(self.rm_line)
        b_preview = QPushButton("Preview Totals"); b_preview.clicked.connect(self.preview_totals)
        b_record = QPushButton("Record & Create Invoice if applicable"); b_record.clicked.connect(self.record)
        b_print_last = QPushButton("Print Last Invoice"); b_print_last.clicked.connect(self.print_last_invoice)
        btn_h.addWidget(b_add); btn_h.addWidget(b_rm); btn_h.addWidget(b_preview); btn_h.addWidget(b_record); btn_h.addWidget(b_print_last)
        v.addLayout(btn_h)
        self.tot_label = QLabel("Debit: 0.00   Credit: 0.00   Out of Balance: 0.00")
        v.addWidget(self.tot_label)
        self.setLayout(v)
        self.last_invoice_ref = None
        self.load_parties()
        for _ in range(6):
            self.add_line()
    def load_parties(self):
        self.party_select.clear(); self.party_select.addItem("", "")
        s = SessionLocal()
        try:
            for c in s.query(Customer).order_by(Customer.code).all():
                self.party_select.addItem(f"C:{c.code} - {c.name}", f"customer:{c.id}")
            for v in s.query(Vendor).order_by(Vendor.code).all():
                self.party_select.addItem(f"V:{v.code} - {v.name}", f"vendor:{v.id}")
        finally:
            s.close()
    def add_party_dialog(self):
        dlg = QDialog(self); dlg.setWindowTitle("Add Party"); dlg.resize(420,220)
        layout = QFormLayout(dlg)
        ttype = QComboBox(); ttype.addItems(["Customer","Vendor"])
        code = QLineEdit(); name = QLineEdit(); contact = QLineEdit()
        layout.addRow("Type:", ttype); layout.addRow("Code:", code); layout.addRow("Name:", name); layout.addRow("Contact:", contact)
        b = QHBoxLayout(); ok = QPushButton("Add"); cancel = QPushButton("Cancel"); b.addWidget(ok); b.addWidget(cancel); layout.addRow(b)
        def do_add():
            ctype = ttype.currentText(); cc = code.text().strip(); nm = name.text().strip()
            if not cc or not nm: QMessageBox.warning(dlg,"Validasi","Isi code & name"); return
            s = SessionLocal()
            try:
                if ctype == "Customer":
                    if s.query(Customer).filter(Customer.code==cc).first(): QMessageBox.warning(dlg,"Duplikat","Customer code exists"); return
                    s.add(Customer(code=cc, name=nm, contact=contact.text().strip()))
                else:
                    if s.query(Vendor).filter(Vendor.code==cc).first(): QMessageBox.warning(dlg,"Duplikat","Vendor code exists"); return
                    s.add(Vendor(code=cc, name=nm, contact=contact.text().strip()))
                s.commit(); QMessageBox.information(dlg,"Sukses","Party added"); dlg.accept()
            except Exception as e:
                s.rollback(); QMessageBox.critical(dlg,"Error", str(e))
            finally: s.close()
        ok.clicked.connect(do_add); cancel.clicked.connect(dlg.reject)
        if dlg.exec_():
            self.load_parties()
    def add_line(self):
        r = self.table.rowCount(); self.table.insertRow(r)
        combo = QComboBox(); combo.addItem("", "")
        s = SessionLocal()
        try:
            for c in s.query(ChartOfAccount).order_by(ChartOfAccount.code).all():
                combo.addItem(c.label(), str(c.id))
        finally:
            s.close()
        self.table.setCellWidget(r,0,combo)
        self.table.setItem(r,1,QTableWidgetItem(""))
        self.table.setItem(r,2,QTableWidgetItem("0.00"))
        self.table.setItem(r,3,QTableWidgetItem("0.00"))
        self.table.setItem(r,4,QTableWidgetItem(""))
        self.table.setItem(r,5,QTableWidgetItem(""))
        self.table.setItem(r,6,QTableWidgetItem("0.00"))
        self.table.setItem(r,7,QTableWidgetItem("0.00"))
        combo.currentIndexChanged.connect(lambda idx,row=r,cmb=combo: self.on_acct_changed(row,cmb))
    def on_acct_changed(self,row,combo):
        val = combo.currentData()
        if not val:
            if self.table.item(row,1): self.table.item(row,1).setText("")
            return
        s = SessionLocal()
        try:
            coa = s.query(ChartOfAccount).get(int(val))
            if self.table.item(row,1):
                self.table.item(row,1).setText(coa.name if coa else "")
        finally:
            s.close()
    def rm_line(self):
        r = self.table.currentRow()
        if r >= 0:
            self.table.removeRow(r)
            self.preview_totals()
    def preview_totals(self):
        tot_d = D("0.00"); tot_c = D("0.00")
        for r in range(self.table.rowCount()):
            try:
                d = D(self.table.item(r,2).text().strip()) if self.table.item(r,2) else D("0.00")
                c = D(self.table.item(r,3).text().strip()) if self.table.item(r,3) else D("0.00")
            except:
                d = D("0.00"); c = D("0.00")
            tot_d += d; tot_c += c
        outs = (tot_d - tot_c).quantize(Decimal("0.01"))
        cur = load_currency()
        self.tot_label.setText(f"Debit: {format_money(tot_d, cur)}   Credit: {format_money(tot_c, cur)}   Out of Balance: {format_money(outs, cur)}")
        return tot_d, tot_c, outs
    def validate_lines(self):
        for r in range(self.table.rowCount()):
            combo = self.table.cellWidget(r,0)
            acct = combo.currentData() if combo else None
            d = D(self.table.item(r,2).text().strip()) if self.table.item(r,2) else D("0.00")
            c = D(self.table.item(r,3).text().strip()) if self.table.item(r,3) else D("0.00")
            if (d != D("0.00") or c != D("0.00") or acct):
                if not acct:
                    return False, f"Line {r+1}: Account belum dipilih"
                if d > 0 and c > 0:
                    return False, f"Line {r+1}: Tidak boleh ada debit & credit bersama"
                if d == D("0.00") and c == D("0.00"):
                    return False, f"Line {r+1}: Debit & Credit tidak boleh nol"
        return True, None
    def record(self):
        try:
            tx_date = self.date.date().toPyDate()
        except:
            QMessageBox.warning(self,"Date","Gunakan tanggal valid"); return
        ok, msg = self.validate_lines()
        if not ok:
            QMessageBox.warning(self,"Validation", msg); return
        tot_d, tot_c, outs = self.preview_totals()
        if outs != D("0.00"):
            QMessageBox.warning(self,"Not Balanced","Journal belum seimbang"); return
        s = SessionLocal()
        try:
            entries = []
            for r in range(self.table.rowCount()):
                combo = self.table.cellWidget(r,0)
                coa_id = int(combo.currentData()) if combo and combo.currentData() else None
                if not coa_id:
                    continue
                debit = D(self.table.item(r,2).text().strip()) if self.table.item(r,2) else D("0.00")
                credit = D(self.table.item(r,3).text().strip()) if self.table.item(r,3) else D("0.00")
                memo = self.table.item(r,4).text().strip() if self.table.item(r,4) else ""
                party_line = self.table.item(r,5).text().strip() if self.table.item(r,5) else ""
                party_type = None; party_id = None
                if party_line:
                    if ":" in party_line:
                        t,k = party_line.split(":",1)
                        if t.lower() == "c":
                            cobj = s.query(Customer).filter(Customer.code==k.strip()).first()
                            if cobj: party_type="customer"; party_id = cobj.id
                        if t.lower() == "v":
                            vobj = s.query(Vendor).filter(Vendor.code==k.strip()).first()
                            if vobj: party_type="vendor"; party_id = vobj.id
                entries.append((coa_id, debit, credit, memo, party_type, party_id))
            party_data = self.party_select.currentData()
            party_type = None; party_id = None
            if party_data and ":" in str(party_data):
                partype, pid = str(party_data).split(":"); party_type = partype; party_id = int(pid)
            period = get_active_period()
            period_id = period.id if period and (period.start_date <= tx_date <= period.end_date) else None
            is_adj_flag = bool(self.is_adjustment_checkbox.isChecked())
            txn = Transaction(ref=self.ref.text().strip(), ttype="GENERAL", date=tx_date, description=self.memo.text().strip(), period_id=period_id, is_adjustment=is_adj_flag)
            s.add(txn); s.commit()
            for coa_id, debit, credit, memo, pltype, plid in entries:
                je = JournalEntry(transaction_id=txn.id, coa_id=coa_id, debit=debit, credit=credit, memo=memo, party_type=pltype, party_id=plid)
                s.add(je)
            s.commit()
            created_invoice_ref = None
            if self.auto_invoice.isChecked() and (party_type == "customer"):
                rev_lines = []
                for je in s.query(JournalEntry).filter(JournalEntry.transaction_id==txn.id).all():
                    cobj = s.query(ChartOfAccount).get(je.coa_id)
                    if cobj and cobj.group == "Revenue" and D(je.credit) > D("0.00"):
                        rev_lines.append((je.coa_id, D(je.credit), je.memo))
                if rev_lines:
                    total = sum([r[1] for r in rev_lines])
                    inv_ref = gen_ref("INV")
                    inv = Invoice(ref=inv_ref, date=tx_date, customer_id=party_id, total=total, txn_id=txn.id, status="OPEN")
                    s.add(inv); s.commit()
                    for je in s.query(JournalEntry).filter(JournalEntry.transaction_id==txn.id).all():
                        if any(je.coa_id == rl[0] and D(je.credit) == rl[1] for rl in rev_lines):
                            je.invoice_id = inv.id; s.add(je)
                    s.commit()
                    created_invoice_ref = inv.ref
                    self.last_invoice_ref = created_invoice_ref
            s.add(AuditLog(user_login=self.user.login_id if self.user else None, action=f"Recorded journal {txn.ref} (is_adjustment={is_adj_flag})")); s.commit()
            QMessageBox.information(self,"Sukses", f"Journal recorded. Invoice: {created_invoice_ref if created_invoice_ref else 'N/A'}")
        except Exception as e:
            s.rollback(); QMessageBox.critical(self,"Error", str(e))
        finally:
            s.close()
    def print_last_invoice(self):
        s = SessionLocal()
        try:
            inv = None
            if self.last_invoice_ref:
                inv = s.query(Invoice).filter(Invoice.ref==self.last_invoice_ref).first()
            if not inv:
                txref = self.ref.text().strip()
                tx = s.query(Transaction).filter(Transaction.ref==txref).first()
                if tx:
                    inv = s.query(Invoice).filter(Invoice.txn_id == tx.id).first()
            if not inv:
                QMessageBox.warning(self,"No Invoice","Tidak ada invoice untuk dicetak dari dialog ini"); return
            entries = s.query(JournalEntry).filter(JournalEntry.invoice_id == inv.id).all()
            cur = load_currency()
            if REPORTLAB:
                path = QFileDialog.getSaveFileName(self, "Save Invoice PDF", f"{inv.ref}.pdf", "PDF Files (*.pdf)")[0]
                if not path: return
                c = canvas.Canvas(path, pagesize=A4); w,h = A4
                c.setFont("Helvetica-Bold",14); c.drawString(50,h-50,"INVOICE")
                c.setFont("Helvetica",10); c.drawString(50,h-70,f"Ref: {inv.ref}"); c.drawString(200,h-70,f"Date: {inv.date}")
                c.drawString(50,h-90,f"Customer: {inv.customer.name if inv.customer else ''}")
                y = h-120; c.setFont("Helvetica-Bold",10); c.drawString(50,y,"Description"); c.drawRightString(520,y,"Amount"); y -= 16
                c.setFont("Helvetica",10)
                for e in entries:
                    amt = (D(e.credit) - D(e.debit)).copy_abs()
                    desc = e.memo or (e.coa.name if e.coa else "")
                    c.drawString(50,y, str(desc)); c.drawRightString(520,y, f"{cur} {amt:,.2f}"); y -= 14
                    if y < 60:
                        c.showPage(); y = h-50
                c.setFont("Helvetica-Bold",11); c.drawRightString(520,y-10, f"Total: {cur} {inv.total:,.2f}")
                c.save()
                QMessageBox.information(self,"Saved", f"Invoice saved to {path}")
            else:
                path = QFileDialog.getSaveFileName(self, "Save Invoice CSV", f"{inv.ref}.csv", "CSV Files (*.csv)")[0]
                if not path: return
                with open(path,"w", encoding="utf-8") as f:
                    f.write("Ref,Date,Customer,Description,Amount,Currency\n")
                    for e in entries:
                        amt = (D(e.credit) - D(e.debit)).copy_abs()
                        desc = e.memo or (e.coa.name if e.coa else "")
                        f.write(f"{inv.ref},{inv.date},{inv.customer.name if inv.customer else ''},{desc},{amt},{load_currency()}\n")
                QMessageBox.information(self,"Saved","CSV exported (reportlab not installed).")
        except Exception as e:
            QMessageBox.critical(self,"Error", str(e))
        finally:
            s.close()

class AssetDialog(QDialog):
    def __init__(self,parent=None):
        super().__init__(parent); self.setWindowTitle("Assets & Depreciation"); self.resize(940,520)
        v=QVBoxLayout(); f=QFormLayout()
        self.aname = QLineEdit(); self.acost = QLineEdit("0.00")
        self.adate = QDateEdit(); self.adate.setCalendarPopup(True); self.adate.setDate(QDate.currentDate())
        self.alife = QLineEdit("60")
        self.coa_asset = QComboBox(); self.coa_acc = QComboBox(); self.coa_depr = QComboBox()
        s = SessionLocal()
        try:
            for c in s.query(ChartOfAccount).order_by(ChartOfAccount.code).all():
                self.coa_asset.addItem(c.label(), c.id); self.coa_acc.addItem(c.label(), c.id); self.coa_depr.addItem(c.label(), c.id)
        finally: s.close()
        f.addRow("Name:", self.aname); f.addRow("Cost:", self.acost); f.addRow("Acq Date:", self.adate); f.addRow("Life (months):", self.alife)
        f.addRow("Asset COA:", self.coa_asset); f.addRow("Accum Depr COA:", self.coa_acc); f.addRow("Depr Expense COA:", self.coa_depr)
        v.addLayout(f)
        h = QHBoxLayout(); badd = QPushButton("Add Asset"); badd.clicked.connect(self.add_asset); bdepr = QPushButton("Post Monthly Depreciation"); bdepr.clicked.connect(self.run_depr)
        h.addWidget(badd); h.addWidget(bdepr); v.addLayout(h)
        self.table = QTableWidget(0,6); self.table.setHorizontalHeaderLabels(["ID","Name","Cost","AcqDate","Life","AccumDepr"]); self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); v.addWidget(self.table)
        self.setLayout(v); self.load_assets()
    def load_assets(self):
        self.table.setRowCount(0); s = SessionLocal()
        try:
            for a in s.query(Asset).all():
                r = self.table.rowCount(); self.table.insertRow(r)
                self.table.setItem(r,0,QTableWidgetItem(str(a.id))); self.table.setItem(r,1,QTableWidgetItem(a.name)); self.table.setItem(r,2,QTableWidgetItem(format_money(a.cost)))
                self.table.setItem(r,3,QTableWidgetItem(a.acquisition_date.strftime("%Y-%m-%d"))); self.table.setItem(r,4,QTableWidgetItem(str(a.useful_life_months))); self.table.setItem(r,5,QTableWidgetItem(format_money(a.accumulated_depr)))
        finally:
            s.close()
    def add_asset(self):
        try:
            cost = D(self.acost.text().strip()); acq = self.adate.date().toPyDate(); life = int(self.alife.text().strip())
        except:
            QMessageBox.warning(self,"Format","Periksa input"); return
        s = SessionLocal()
        try:
            a = Asset(name=self.aname.text().strip(), acquisition_date=acq, cost=cost, useful_life_months=life, accumulated_depr=D("0.00"),
                      coa_id=self.coa_asset.currentData(), acc_coa_id=self.coa_acc.currentData(), depr_exp_coa_id=self.coa_depr.currentData())
            s.add(a); s.commit(); QMessageBox.information(self,"Sukses","Asset ditambahkan"); self.load_assets()
        except Exception as e:
            s.rollback(); QMessageBox.critical(self,"Error", str(e))
        finally:
            s.close()
    def run_depr(self):
        s = SessionLocal()
        try:
            for a in s.query(Asset).all():
                if a.useful_life_months <= 0: continue
                monthly = (D(a.cost) / Decimal(a.useful_life_months)).quantize(Decimal("0.01"))
                if monthly <= D("0.00"): continue
                txn = Transaction(ref=gen_ref("DEP"), ttype="DEPR", date=date.today(), description=f"Depreciation - {a.name}", is_adjustment=True, period_id=get_active_period().id if get_active_period() else None)
                s.add(txn); s.commit()
                dep_coa = s.query(ChartOfAccount).get(a.depr_exp_coa_id) if a.depr_exp_coa_id else s.query(ChartOfAccount).filter(ChartOfAccount.group=="Expense").first()
                acc_coa = s.query(ChartOfAccount).get(a.acc_coa_id) if a.acc_coa_id else s.query(ChartOfAccount).filter(ChartOfAccount.code.ilike("%acc%")).first()
                if not dep_coa or not acc_coa:
                    s.rollback(); QMessageBox.critical(self,"COA Missing","Tentukan akun depreciation & accumulated dep"); return
                s.add(JournalEntry(transaction_id=txn.id, coa_id=dep_coa.id, debit=monthly, credit=0))
                s.add(JournalEntry(transaction_id=txn.id, coa_id=acc_coa.id, debit=0, credit=monthly))
                a.accumulated_depr = D(a.accumulated_depr) + monthly; s.add(a)
            s.commit(); QMessageBox.information(self,"Sukses","Depreciation posted")
            self.load_assets()
        except Exception as e:
            s.rollback(); QMessageBox.critical(self,"Error", str(e))
        finally:
            s.close()

class SubsidiaryLedgerDialog(QDialog):
    def __init__(self,parent=None, party_type="customer"):
        super().__init__(parent)
        self.party_type = party_type
        self.setWindowTitle(f"Subsidiary Ledger - {party_type.capitalize()}")
        self.resize(920,600)
        v=QVBoxLayout(); h=QHBoxLayout()
        self.party = QComboBox(); self.party.addItem("", "")
        s = SessionLocal()
        try:
            if party_type == "customer":
                for c in s.query(Customer).order_by(Customer.code).all(): self.party.addItem(f"{c.code} - {c.name}", c.id)
            else:
                for vobj in s.query(Vendor).order_by(Vendor.code).all(): self.party.addItem(f"{vobj.code} - {vobj.name}", vobj.id)
        finally: s.close()
        self.start = QDateEdit(); self.start.setCalendarPopup(True); self.start.setDate(QDate.currentDate().addMonths(-1))
        self.end = QDateEdit(); self.end.setCalendarPopup(True); self.end.setDate(QDate.currentDate())
        bview = QPushButton("View"); bview.clicked.connect(self.view); bprint = QPushButton("Print PDF/CSV"); bprint.clicked.connect(self.print_report)
        h.addWidget(QLabel("Party:")); h.addWidget(self.party); h.addWidget(QLabel("From:")); h.addWidget(self.start); h.addWidget(QLabel("To:")); h.addWidget(self.end); h.addWidget(bview); h.addWidget(bprint); v.addLayout(h)
        self.table = QTableWidget(0,6); self.table.setHorizontalHeaderLabels(["Date","Ref","Desc","Debit","Credit","Running"]); self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        v.addWidget(self.table); self.setLayout(v)
    def view(self):
        pid = self.party.currentData()
        if not pid: QMessageBox.warning(self,"Pilih","Pilih party"); return
        s = SessionLocal()
        try:
            sd = self.start.date().toPyDate(); ed = self.end.date().toPyDate()
            entries = s.query(JournalEntry).join(Transaction).filter(JournalEntry.party_type==self.party_type, JournalEntry.party_id==pid, Transaction.date>=sd, Transaction.date<=ed).order_by(Transaction.date).all()
            self.table.setRowCount(0); run = D("0.00")
            for e in entries:
                i = self.table.rowCount(); self.table.insertRow(i)
                self.table.setItem(i,0,QTableWidgetItem(str(e.transaction.date))); self.table.setItem(i,1,QTableWidgetItem(e.transaction.ref if e.transaction else ""))
                self.table.setItem(i,2,QTableWidgetItem(e.memo or "")); self.table.setItem(i,3,QTableWidgetItem(format_money(e.debit))); self.table.setItem(i,4,QTableWidgetItem(format_money(e.credit)))
                run += D(e.debit) - D(e.credit); self.table.setItem(i,5,QTableWidgetItem(format_money(run)))
        finally:
            s.close()
    def print_report(self):
        pid = self.party.currentData()
        if not pid: QMessageBox.warning(self,"Pilih","Pilih party"); return
        s = SessionLocal()
        try:
            sd = self.start.date().toPyDate(); ed = self.end.date().toPyDate()
            party = s.query(Customer).get(pid) if self.party_type=="customer" else s.query(Vendor).get(pid)
            entries = s.query(JournalEntry).join(Transaction).filter(JournalEntry.party_type==self.party_type, JournalEntry.party_id==pid, Transaction.date>=sd, Transaction.date<=ed).order_by(Transaction.date).all()
            rows = []
            run = D("0.00")
            for e in entries:
                run += D(e.debit) - D(e.credit)
                rows.append([str(e.transaction.date), e.transaction.ref if e.transaction else "", e.memo or "", format_money(e.debit), format_money(e.credit), format_money(run)])
            if REPORTLAB:
                path = QFileDialog.getSaveFileName(self,"Save Statement PDF", f"{party.name}_statement.pdf","PDF Files (*.pdf)")[0]
                if not path: return
                export_table_pdf(f"Statement - {party.name}", ["Date","Ref","Desc","Debit","Credit","Running"], rows, path)
                QMessageBox.information(self,"Saved", f"Saved to {path}")
            else:
                path = QFileDialog.getSaveFileName(self,"Save Statement CSV", f"{party.name}_statement.csv","CSV Files (*.csv)")[0]
                if not path: return
                with open(path,"w", encoding="utf-8") as f:
                    f.write("Date,Ref,Desc,Debit,Credit,Running\n")
                    for r in rows:
                        f.write(",".join(r) + "\n")
                QMessageBox.information(self,"Saved","Saved CSV (reportlab not installed)")
        finally:
            s.close()

class LedgerDetailDialog(QDialog):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setWindowTitle("Ledger Detail (grouped per account)")
        self.resize(1100,700)
        v=QVBoxLayout()
        h=QHBoxLayout()
        self.coa_select = QComboBox(); self.coa_select.addItem("", "")
        s = SessionLocal()
        try:
            for c in s.query(ChartOfAccount).order_by(ChartOfAccount.code).all(): self.coa_select.addItem(c.label(), c.id)
        finally: s.close()
        self.start = QDateEdit(); self.start.setCalendarPopup(True); self.start.setDate(QDate.currentDate().addMonths(-1))
        self.end = QDateEdit(); self.end.setCalendarPopup(True); self.end.setDate(QDate.currentDate())
        bview = QPushButton("View Ledger"); bview.clicked.connect(self.view)
        bprint = QPushButton("Print PDF/CSV"); bprint.clicked.connect(self.print_report)
        h.addWidget(QLabel("Account:")); h.addWidget(self.coa_select); h.addWidget(QLabel("From:")); h.addWidget(self.start); h.addWidget(QLabel("To:")); h.addWidget(self.end); h.addWidget(bview); h.addWidget(bprint)
        v.addLayout(h)
        self.table = QTableWidget(0,6); self.table.setHorizontalHeaderLabels(["Date","Ref","Desc","Debit","Credit","Running"]); self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        v.addWidget(self.table); self.setLayout(v)
    def view(self):
        aid = self.coa_select.currentData()
        if not aid: QMessageBox.warning(self,"Pilih","Pilih account"); return
        sd = self.start.date().toPyDate(); ed = self.end.date().toPyDate()
        s = SessionLocal()
        try:
            opening = D("0.00")
            obs = s.query(OpeningBalance).join(OpeningBalance.period).filter(OpeningBalance.coa_id==aid, Period.start_date < sd).all()
            for ob in obs: opening += D(ob.amount)
            entries_before = s.query(JournalEntry).join(Transaction).filter(JournalEntry.coa_id==aid, Transaction.date < sd).all()
            for e in entries_before:
                opening += D(e.debit) - D(e.credit)
            entries = s.query(JournalEntry).join(Transaction).filter(JournalEntry.coa_id==aid, Transaction.date>=sd, Transaction.date<=ed).order_by(Transaction.date).all()
            self.table.setRowCount(0)
            i = self.table.rowCount(); self.table.insertRow(i)
            self.table.setItem(i,0,QTableWidgetItem("")); self.table.setItem(i,1,QTableWidgetItem("")); self.table.setItem(i,2,QTableWidgetItem("Opening Balance"))
            self.table.setItem(i,3,QTableWidgetItem(format_money(D("0.00")))); self.table.setItem(i,4,QTableWidgetItem(format_money(D("0.00")))); self.table.setItem(i,5,QTableWidgetItem(format_money(opening)))
            run = opening
            for e in entries:
                i = self.table.rowCount(); self.table.insertRow(i)
                self.table.setItem(i,0,QTableWidgetItem(str(e.transaction.date))); self.table.setItem(i,1,QTableWidgetItem(e.transaction.ref if e.transaction else ""))
                self.table.setItem(i,2,QTableWidgetItem(e.memo or ""))
                self.table.setItem(i,3,QTableWidgetItem(format_money(e.debit))); self.table.setItem(i,4,QTableWidgetItem(format_money(e.credit)))
                run += D(e.debit) - D(e.credit)
                self.table.setItem(i,5,QTableWidgetItem(format_money(run)))
        finally:
            s.close()
    def print_report(self):
        aid = self.coa_select.currentData()
        if not aid: QMessageBox.warning(self,"Pilih","Pilih account"); return
        sd = self.start.date().toPyDate(); ed = self.end.date().toPyDate()
        s = SessionLocal()
        try:
            coa = s.query(ChartOfAccount).get(aid)
            rows = []
            opening = D("0.00")
            obs = s.query(OpeningBalance).join(OpeningBalance.period).filter(OpeningBalance.coa_id==aid, Period.start_date < sd).all()
            for ob in obs: opening += D(ob.amount)
            entries_before = s.query(JournalEntry).join(Transaction).filter(JournalEntry.coa_id==aid, Transaction.date < sd).all()
            for e in entries_before: opening += D(e.debit) - D(e.credit)
            rows.append(["","", "Opening Balance", format_money(0), format_money(0), format_money(opening)])
            run = opening
            entries = s.query(JournalEntry).join(Transaction).filter(JournalEntry.coa_id==aid, Transaction.date>=sd, Transaction.date<=ed).order_by(Transaction.date).all()
            for e in entries:
                run += D(e.debit) - D(e.credit)
                rows.append([str(e.transaction.date), e.transaction.ref if e.transaction else "", e.memo or "", format_money(e.debit), format_money(e.credit), format_money(run)])
            title = f"Ledger Detail - {coa.label()}"
            if REPORTLAB:
                path = QFileDialog.getSaveFileName(self,"Save Ledger PDF", f"{coa.code}_ledger.pdf", "PDF Files (*.pdf)")[0]
                if not path: return
                export_table_pdf(title, ["Date","Ref","Desc","Debit","Credit","Running"], rows, path)
                QMessageBox.information(self,"Saved", f"Saved to {path}")
            else:
                path = QFileDialog.getSaveFileName(self,"Save Ledger CSV", f"{coa.code}_ledger.csv", "CSV Files (*.csv)")[0]
                if not path: return
                with open(path,"w", encoding="utf-8") as f:
                    f.write("Date,Ref,Desc,Debit,Credit,Running\n")
                    for r in rows: f.write(",".join(r) + "\n")
                QMessageBox.information(self,"Saved","Saved CSV (reportlab not installed)")
        finally:
            s.close()

class ReportsDialog(QDialog):
    def __init__(self,parent=None):
        super().__init__(parent); self.setWindowTitle("Reports"); self.resize(1160,720)
        v=QVBoxLayout()
        h=QHBoxLayout()
        bgl = QPushButton("General Ledger"); bgl.clicked.connect(self.show_gl)
        btb = QPushButton("Trial Balance"); btb.clicked.connect(self.show_tb)
        bis = QPushButton("Income Statement"); bis.clicked.connect(self.show_is)
        bbs = QPushButton("Balance Sheet"); bbs.clicked.connect(self.show_bs)
        bjr = QPushButton("Journal Report"); bjr.clicked.connect(self.show_journal)
        bledger = QPushButton("Ledger Detail"); bledger.clicked.connect(self.open_ledger)
        h.addWidget(bgl); h.addWidget(btb); h.addWidget(bis); h.addWidget(bbs); h.addWidget(bjr); h.addWidget(bledger)
        self.adjust_combo = QComboBox()
        self.adjust_combo.addItems(["All (incl. adjustments)", "Before Adjustments (exclude penyesuaian)", "Adjustments Only (penyesuaian saja)"])
        h.addStretch(); h.addWidget(QLabel("Adjustment Filter:")); h.addWidget(self.adjust_combo)
        v.addLayout(h)
        btn_export = QPushButton("Export Current View to PDF/CSV"); btn_export.clicked.connect(self.export_current_view)
        v.addWidget(btn_export)
        self.table = QTableWidget(0,6); self.table.setHorizontalHeaderLabels(["Date","Ref","COA","Desc","Debit","Credit"]); self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        v.addWidget(self.table); self.setLayout(v)
        self.current_report = None

    def _adj_filter_clause(self, tx_alias=None):
        choice = self.adjust_combo.currentText()
        if "Before Adjustments" in choice:
            return (Transaction.is_adjustment == False)
        if "Adjustments Only" in choice:
            return (Transaction.is_adjustment == True)
        return None

    def open_ledger(self):
        LedgerDetailDialog(self).exec_()
    def export_current_view(self):
        cols = [self.table.horizontalHeaderItem(i).text() for i in range(self.table.columnCount())]
        rows = []
        for r in range(self.table.rowCount()):
            row = []
            for c in range(self.table.columnCount()):
                item = self.table.item(r,c)
                row.append(item.text() if item else "")
            rows.append(row)
        name = self.current_report or "report"
        if REPORTLAB:
            path = QFileDialog.getSaveFileName(self, "Save Report PDF", f"{name}.pdf", "PDF Files (*.pdf)")[0]
            if not path: return
            export_table_pdf(name, cols, rows, path)
            QMessageBox.information(self,"Saved", f"Saved to {path}")
        else:
            path = QFileDialog.getSaveFileName(self, "Save Report CSV", f"{name}.csv", "CSV Files (*.csv)")[0]
            if not path: return
            with open(path,"w", encoding="utf-8") as f:
                f.write(",".join(cols) + "\n")
                for r in rows:
                    f.write(",".join(r) + "\n")
            QMessageBox.information(self,"Saved","Saved CSV (reportlab not installed)")

    def show_gl(self):
        self.current_report = "General Ledger"
        self.table.setColumnCount(6); self.table.setHorizontalHeaderLabels(["Date","Ref","COA","Desc","Debit","Credit"]); self.table.setRowCount(0)
        s = SessionLocal()
        try:
            adj_clause = self._adj_filter_clause()
            if adj_clause is None:
                entries = s.query(JournalEntry).join(Transaction).order_by(Transaction.date).all()
            else:
                entries = s.query(JournalEntry).join(Transaction).filter(adj_clause).order_by(Transaction.date).all()
            for je in entries:
                tx = je.transaction
                i=self.table.rowCount(); self.table.insertRow(i)
                self.table.setItem(i,0,QTableWidgetItem(str(tx.date if tx else ""))); self.table.setItem(i,1,QTableWidgetItem(tx.ref if tx and tx.ref else ""))
                coa = s.query(ChartOfAccount).get(je.coa_id)
                self.table.setItem(i,2,QTableWidgetItem(coa.label() if coa else str(je.coa_id))); self.table.setItem(i,3,QTableWidgetItem(je.memo or ""))
                self.table.setItem(i,4,QTableWidgetItem(format_money(je.debit))); self.table.setItem(i,5,QTableWidgetItem(format_money(je.credit)))
        finally:
            s.close()

    def show_tb(self):
        self.current_report = "Trial Balance"
        self.table.setColumnCount(4); self.table.setHorizontalHeaderLabels(["COA","Debit","Credit","Balance"]); self.table.setRowCount(0)
        s = SessionLocal()
        try:
            adj_clause = self._adj_filter_clause()
            for c in s.query(ChartOfAccount).order_by(ChartOfAccount.code).all():
                debit = D("0.00"); credit = D("0.00")
                if adj_clause is None:
                    entries = s.query(JournalEntry).filter(JournalEntry.coa_id==c.id).all()
                else:
                    entries = s.query(JournalEntry).join(Transaction).filter(JournalEntry.coa_id==c.id, adj_clause).all()
                for je in entries:
                    debit += D(je.debit); credit += D(je.credit)
                bal = debit - credit
                i=self.table.rowCount(); self.table.insertRow(i)
                self.table.setItem(i,0,QTableWidgetItem(c.label())); self.table.setItem(i,1,QTableWidgetItem(format_money(debit))); self.table.setItem(i,2,QTableWidgetItem(format_money(credit))); self.table.setItem(i,3,QTableWidgetItem(format_money(bal)))
        finally:
            s.close()

    def show_is(self):
        self.current_report = "Income Statement"
        self.table.setColumnCount(3); self.table.setHorizontalHeaderLabels(["Account","Amount","Type"]); self.table.setRowCount(0)
        s = SessionLocal()
        try:
            adj_clause = self._adj_filter_clause()
            revs = s.query(ChartOfAccount).filter(ChartOfAccount.group=="Revenue").all()
            exps = s.query(ChartOfAccount).filter(ChartOfAccount.group=="Expense").all()
            total_rev = D("0.00"); total_exp = D("0.00")
            for r in revs:
                debit = D("0.00"); credit = D("0.00")
                if adj_clause is None:
                    entries = s.query(JournalEntry).filter(JournalEntry.coa_id==r.id).all()
                else:
                    entries = s.query(JournalEntry).join(Transaction).filter(JournalEntry.coa_id==r.id, adj_clause).all()
                for e in entries:
                    debit += D(e.debit); credit += D(e.credit)
                amt = credit - debit
                i=self.table.rowCount(); self.table.insertRow(i); self.table.setItem(i,0,QTableWidgetItem(r.label())); self.table.setItem(i,1,QTableWidgetItem(format_money(amt))); self.table.setItem(i,2,QTableWidgetItem("Revenue"))
                total_rev += amt
            for ex in exps:
                debit = D("0.00"); credit = D("0.00")
                if adj_clause is None:
                    entries = s.query(JournalEntry).filter(JournalEntry.coa_id==ex.id).all()
                else:
                    entries = s.query(JournalEntry).join(Transaction).filter(JournalEntry.coa_id==ex.id, adj_clause).all()
                for e in entries:
                    debit += D(e.debit); credit += D(e.credit)
                amt = debit - credit
                i=self.table.rowCount(); self.table.insertRow(i); self.table.setItem(i,0,QTableWidgetItem(ex.label())); self.table.setItem(i,1,QTableWidgetItem(format_money(amt))); self.table.setItem(i,2,QTableWidgetItem("Expense"))
                total_exp += amt
            i=self.table.rowCount(); self.table.insertRow(i); self.table.setItem(i,0,QTableWidgetItem("NET INCOME")); self.table.setItem(i,1,QTableWidgetItem(format_money((total_rev-total_exp))))
        finally:
            s.close()

    def show_bs(self):
        self.current_report = "Balance Sheet"
        self.table.setColumnCount(3); self.table.setHorizontalHeaderLabels(["Account","Amount","Side"]); self.table.setRowCount(0)
        s = SessionLocal()
        try:
            adj_clause = self._adj_filter_clause()
            assets = s.query(ChartOfAccount).filter(ChartOfAccount.group=="Asset").all()
            liabs = s.query(ChartOfAccount).filter(ChartOfAccount.group=="Liability").all()
            equity = s.query(ChartOfAccount).filter(ChartOfAccount.group=="Equity").all()
            total_assets = D("0.00"); total_le = D("0.00")
            for a in assets:
                debit = D("0.00"); credit = D("0.00")
                if adj_clause is None:
                    entries = s.query(JournalEntry).filter(JournalEntry.coa_id==a.id).all()
                else:
                    entries = s.query(JournalEntry).join(Transaction).filter(JournalEntry.coa_id==a.id, adj_clause).all()
                for e in entries:
                    debit += D(e.debit); credit += D(e.credit)
                bal = debit - credit
                i=self.table.rowCount(); self.table.insertRow(i); self.table.setItem(i,0,QTableWidgetItem(a.label())); self.table.setItem(i,1,QTableWidgetItem(format_money(bal))); self.table.setItem(i,2,QTableWidgetItem("Asset")); total_assets+=bal
            for l in liabs+equity:
                debit = D("0.00"); credit = D("0.00")
                if adj_clause is None:
                    entries = s.query(JournalEntry).filter(JournalEntry.coa_id==l.id).all()
                else:
                    entries = s.query(JournalEntry).join(Transaction).filter(JournalEntry.coa_id==l.id, adj_clause).all()
                for e in entries:
                    debit += D(e.debit); credit += D(e.credit)
                bal = credit - debit
                i=self.table.rowCount(); self.table.insertRow(i); self.table.setItem(i,0,QTableWidgetItem(l.label())); self.table.setItem(i,1,QTableWidgetItem(format_money(bal))); self.table.setItem(i,2,QTableWidgetItem("Liab/Equity")); total_le += bal
            i=self.table.rowCount(); self.table.insertRow(i); self.table.setItem(i,0,QTableWidgetItem("TOTAL Assets vs Liab+Equity")); self.table.setItem(i,1,QTableWidgetItem(f"{format_money(total_assets)} vs {format_money(total_le)}"))
        finally:
            s.close()

    def show_journal(self):
        self.current_report = "Journal Report"
        self.table.setRowCount(0); s = SessionLocal()
        try:
            adj_clause = self._adj_filter_clause()
            if adj_clause is None:
                txs = s.query(Transaction).order_by(Transaction.date.desc()).limit(500).all()
            else:
                txs = s.query(Transaction).filter(adj_clause).order_by(Transaction.date.desc()).limit(500).all()
            for tx in txs:
                for je in tx.entries:
                    i=self.table.rowCount(); self.table.insertRow(i)
                    self.table.setItem(i,0,QTableWidgetItem(str(tx.date))); self.table.setItem(i,1,QTableWidgetItem(tx.ref if tx.ref else ""))
                    coa = s.query(ChartOfAccount).get(je.coa_id)
                    self.table.setItem(i,2,QTableWidgetItem(coa.label() if coa else str(je.coa_id))); self.table.setItem(i,3,QTableWidgetItem(tx.description or ""))
                    self.table.setItem(i,4,QTableWidgetItem(format_money(je.debit))); self.table.setItem(i,5,QTableWidgetItem(format_money(je.credit)))
        finally:
            s.close()

class ClosePeriodDialog(QDialog):
    def __init__(self,parent=None):
        super().__init__(parent); self.setWindowTitle("Close Period"); self.resize(520,240)
        v = QVBoxLayout(); v.addWidget(QLabel("Closing will transfer nominal account balances to Retained Earnings (Equity)."))
        bclose = QPushButton("Close Active Period"); bclose.clicked.connect(self.close_period); v.addWidget(bclose); self.setLayout(v)
    def close_period(self):
        p = get_active_period()
        if not p: QMessageBox.warning(self,"Period","Set active period first"); return
        s = SessionLocal()
        try:
            revs = s.query(ChartOfAccount).filter(ChartOfAccount.group=="Revenue").all()
            exps = s.query(ChartOfAccount).filter(ChartOfAccount.group=="Expense").all()
            entries = []
            total_rev = D("0.00"); total_exp = D("0.00")
            for r in revs:
                debit = sum([D(e.debit) for e in s.query(JournalEntry).join(Transaction).filter(JournalEntry.coa_id==r.id, Transaction.date <= p.end_date).all()])
                credit = sum([D(e.credit) for e in s.query(JournalEntry).join(Transaction).filter(JournalEntry.coa_id==r.id, Transaction.date <= p.end_date).all()])
                bal = credit - debit
                if bal != D("0.00"):
                    entries.append((r.id, bal, D("0.00"))); total_rev += bal
            for e in exps:
                debit = sum([D(j.debit) for j in s.query(JournalEntry).join(Transaction).filter(JournalEntry.coa_id==e.id, Transaction.date <= p.end_date).all()])
                credit = sum([D(j.credit) for j in s.query(JournalEntry).join(Transaction).filter(JournalEntry.coa_id==e.id, Transaction.date <= p.end_date).all()])
                bal = debit - credit
                if bal != D("0.00"):
                    entries.append((e.id, D("0.00"), bal)); total_exp += bal
            txn = Transaction(ref=gen_ref("CLOSE"), ttype="CLOSE", date=p.end_date, description=f"Closing {p.name}", is_adjustment=True, period_id=p.id)
            s.add(txn); s.commit()
            re = s.query(ChartOfAccount).filter(ChartOfAccount.group=="Equity").first()
            if not re:
                re = ChartOfAccount(code="3-3000", name="Retained Earnings", group="Equity"); s.add(re); s.commit()
            for coa_id, dr, cr in entries:
                s.add(JournalEntry(transaction_id=txn.id, coa_id=coa_id, debit=dr, credit=cr))
            net = total_rev - total_exp
            if net > D("0.00"):
                s.add(JournalEntry(transaction_id=txn.id, coa_id=re.id, debit=D("0.00"), credit=net))
            else:
                s.add(JournalEntry(transaction_id=txn.id, coa_id=re.id, debit=abs(net), credit=D("0.00")))
            p.is_closed = True; s.add(p); s.commit()
            QMessageBox.information(self,"Sukses","Period closed and closing entries posted")
        except Exception as e:
            s.rollback(); QMessageBox.critical(self,"Error", str(e))
        finally:
            s.close()

# --- MAIN EXECUTION ---
def main():
    init_db()
    if not os.path.exists(CURRENCY_FILE):
        save_currency(DEFAULT_CURRENCY)
    
    app = QApplication(sys.argv)
    app.setStyle("Fusion") # Optional: Makes it look cleaner across platforms
    
    win = LoginWindow()
    win.show()
    
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()