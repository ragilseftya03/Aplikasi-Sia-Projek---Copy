import os
from datetime import datetime, date
from decimal import Decimal, ROUND_HALF_UP, getcontext

# SQLAlchemy Imports
from sqlalchemy import create_engine, Column, Integer, String, Boolean, DateTime, Date, Text, Numeric, ForeignKey, func
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
import bcrypt

# Konfigurasi Decimal
getcontext().prec = 28

def D(v):
    try:
        return Decimal(str(v)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except:
        return Decimal("0.00")

# Config & DB Setup
DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///app.db")
Base = declarative_base()
engine = create_engine(DATABASE_URL, echo=False, future=True)
SessionLocal = sessionmaker(bind=engine)

# --- MODELS ---

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    name = Column(String(150), nullable=False)
    login_id = Column(String(255), nullable=False, unique=True, index=True)
    password_hash = Column(String(200), nullable=False)
    role = Column(String(50), default="user")
    created_at = Column(DateTime, default=datetime.utcnow)

class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True)
    user_login = Column(String(255), nullable=True)
    action = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

class ChartOfAccount(Base):
    __tablename__ = "coa"
    id = Column(Integer, primary_key=True)
    code = Column(String(50), nullable=False, unique=True)
    name = Column(String(255), nullable=False)
    group = Column(String(50), nullable=False)  # Asset, Liability, Equity, Revenue, Expense
    is_contra = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    def label(self): return f"{self.code} - {self.name}"

class Period(Base):
    __tablename__ = "periods"
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    is_closed = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

class OpeningBalance(Base):
    __tablename__ = "opening_balances"
    id = Column(Integer, primary_key=True)
    coa_id = Column(Integer, ForeignKey("coa.id"), nullable=False)
    amount = Column(Numeric(18,2), nullable=False)
    period_id = Column(Integer, ForeignKey("periods.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    coa = relationship("ChartOfAccount")
    period = relationship("Period")

class Transaction(Base):
    __tablename__ = "transactions"
    id = Column(Integer, primary_key=True)
    ref = Column(String(100), nullable=True)
    ttype = Column(String(50), nullable=False)
    date = Column(Date, nullable=False)
    description = Column(Text, nullable=True)
    is_adjustment = Column(Boolean, default=False)
    period_id = Column(Integer, ForeignKey("periods.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    period = relationship("Period")
    entries = relationship("JournalEntry", back_populates="transaction")

class JournalEntry(Base):
    __tablename__ = "journal_entries"
    id = Column(Integer, primary_key=True)
    transaction_id = Column(Integer, ForeignKey("transactions.id"), nullable=False)
    coa_id = Column(Integer, ForeignKey("coa.id"), nullable=False)
    debit = Column(Numeric(18,2), default=0)
    credit = Column(Numeric(18,2), default=0)
    memo = Column(String(255), nullable=True)
    party_type = Column(String(20), nullable=True)
    party_id = Column(Integer, nullable=True)
    invoice_id = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    transaction = relationship("Transaction", back_populates="entries")
    coa = relationship("ChartOfAccount")

class Customer(Base):
    __tablename__ = "customers"
    id = Column(Integer, primary_key=True)
    code = Column(String(50), unique=True, nullable=False)
    name = Column(String(255), nullable=False)
    contact = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class Vendor(Base):
    __tablename__ = "vendors"
    id = Column(Integer, primary_key=True)
    code = Column(String(50), unique=True, nullable=False)
    name = Column(String(255), nullable=False)
    contact = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class Invoice(Base):
    __tablename__ = "invoices"
    id = Column(Integer, primary_key=True)
    ref = Column(String(100), nullable=False, unique=True)
    date = Column(Date, nullable=False)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    total = Column(Numeric(18,2), nullable=False)
    txn_id = Column(Integer, ForeignKey("transactions.id"), nullable=True)
    status = Column(String(20), default="OPEN")
    created_at = Column(DateTime, default=datetime.utcnow)
    customer = relationship("Customer")

class Asset(Base):
    __tablename__ = "assets"
    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False)
    acquisition_date = Column(Date, nullable=False)
    cost = Column(Numeric(18,2), nullable=False)
    useful_life_months = Column(Integer, nullable=False)
    accumulated_depr = Column(Numeric(18,2), default=0)
    coa_id = Column(Integer, ForeignKey("coa.id"), nullable=True)
    acc_coa_id = Column(Integer, ForeignKey("coa.id"), nullable=True)
    depr_exp_coa_id = Column(Integer, ForeignKey("coa.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

# --- DB INIT FUNCTION ---
def init_db():
    Base.metadata.create_all(engine)
    s = SessionLocal()
    try:
        if not s.query(User).filter(User.login_id=="admin").first():
            hashed = bcrypt.hashpw("admin123".encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
            s.add(User(name="Administrator", login_id="admin", password_hash=hashed, role="admin"))
        if s.query(ChartOfAccount).count() == 0:
            defaults = [
                ("1-1100","Cash","Asset"),
                ("1-1200","Trade Debtors (AR)","Asset"),
                ("1-1500","Accumulated Depreciation","Asset"),
                ("2-2100","Trade Creditors (AP)","Liability"),
                ("3-3000","Owners Equity","Equity"),
                ("4-4000","Sales Revenue","Revenue"),
                ("5-5000","Salary Expense","Expense"),
                ("5-5100","Depreciation Expense","Expense"),
            ]
            for code,name,grp in defaults:
                s.add(ChartOfAccount(code=code, name=name, group=grp))
        if s.query(Customer).count() == 0:
            s.add(Customer(code="CUST001", name="PT Wisata Sejahtera", contact="081200001"))
        if s.query(Vendor).count() == 0:
            s.add(Vendor(code="VEND001", name="CV Transportindo", contact="081200002"))
        s.commit()
    except Exception as e:
        s.rollback()
        print("init_db seed error:", e)
    finally:
        s.close()

def log_action(user, action):
    s = SessionLocal()
    try:
        s.add(AuditLog(user_login=user, action=action)); s.commit()
    finally:
        s.close()