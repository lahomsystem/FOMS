"""FOMS DB 관리 스크립트. 관리자 계정을 처음 만들 때는 ``tools/ops/bootstrap_admin.py`` 를 쓴다."""
import sys
import os
import argparse
import getpass
from sqlalchemy import text

# Add project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from db import db_session, engine, init_db
try:
    from wdcalculator_db import init_wdcalculator_db, get_wdcalculator_db
except ImportError:
    init_wdcalculator_db = None
    get_wdcalculator_db = None

def fix_sequences():
    if engine.dialect.name != 'postgresql':
        print(f"Skipping sequence fix: Database is {engine.dialect.name}, not postgresql.")
        return

    print("Fixing DB sequences...")
    try:
        session = db_session()
        tables = [
            'users', 'orders', 'access_logs', 'security_logs', 
            'order_events', 'order_tasks', 'order_attachments'
        ]
        for table in tables:
            try:
                sql = text(f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), coalesce(max(id), 1), true) FROM {table}")
                session.execute(sql)
                print(f"Fixed {table}")
            except Exception as e:
                print(f"Error {table}: {e}")
        
        # WDCalculator tables
        if get_wdcalculator_db:
            try:
                wd_tables = ['estimates', 'estimate_histories', 'estimate_order_matches']
                wd_db = get_wdcalculator_db()
                for table in wd_tables:
                    try:
                        sql = text(f"SELECT setval(pg_get_serial_sequence('wdcalculator.{table}', 'id'), coalesce(max(id), 1), true) FROM wdcalculator.{table}")
                        wd_db.execute(sql)
                        print(f"Fixed wdcalculator.{table}")
                    except Exception as e:
                        print(f"Error wd.{table}: {e}")
                wd_db.commit()
            except Exception as e:
                 print(f"WD DB Error: {e}")
        
        session.commit()
        print("Sequence fix completed.")
    except Exception as e:
        print(f"Fatal Error: {e}")
    finally:
        session.close()

def optimize_db():
    print("Optimizing DB (creating indexes)...")
    try:
        session = db_session()
        indexes = [
            # (Index Name, Table, Column)
            ('ix_orders_customer_name', 'orders', 'customer_name'),
            ('ix_orders_phone', 'orders', 'phone'),
            ('ix_orders_status', 'orders', 'status'),
            ('ix_order_attachments_order_id', 'order_attachments', 'order_id')
        ]
        
        for idx_name, table, col in indexes:
            # PostgreSQL specific syntax for safe index creation
            if engine.dialect.name == 'postgresql':
                sql = f"CREATE INDEX IF NOT EXISTS {idx_name} ON {table} ({col});"
            else:
                # SQLite doesn't support IF NOT EXISTS in all versions, but Standard SQL:
                sql = f"CREATE INDEX IF NOT EXISTS {idx_name} ON {table} ({col});"
            
            try:
                session.execute(text(sql))
                print(f"Checked/Created index: {idx_name}")
            except Exception as e:
                print(f"Skipped index {idx_name}: {e}")
            
        session.commit()
        print("Optimization completed.")
    except Exception as e:
        print(f"Error: {e}")
    finally:
        session.close()

def init_tables():
    print("Initializing tables...")
    try:
        init_db()
        if init_wdcalculator_db:
            print("Initializing WDCalculator DB...")
            init_wdcalculator_db()

        print("Tables initialization completed.")
    except Exception as e:
        print(f"Initialization Error: {e}")


def reset_admin_password() -> None:
    """admin 계정 비밀번호를 화면에 안 보이게 입력받아 바꾼다. 약한 비밀번호는 거부한다."""
    from models import User
    from foms.services.security.password_policy import WeakPasswordError, set_strong_password

    session = db_session()
    try:
        admin = session.query(User).filter_by(username='admin').first()
        if admin is None:
            raise SystemExit("admin 계정이 없습니다. tools/ops/bootstrap_admin.py 로 만드세요.")
        password = getpass.getpass("새 비밀번호: ")
        if password != getpass.getpass("한 번 더: "):
            raise SystemExit("두 번 입력한 비밀번호가 다릅니다.")
        set_strong_password(admin, password)
        session.commit()
        print("admin 비밀번호를 바꿨습니다.")
    except WeakPasswordError as exc:
        raise SystemExit(str(exc)) from exc
    finally:
        session.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="FOMS Database Administration Tool")
    parser.add_argument('action', choices=['fix-sequences', 'optimize', 'init', 'reset-admin'], help="Action to perform")
    args = parser.parse_args()
    
    if args.action == 'fix-sequences':
        fix_sequences()
    elif args.action == 'optimize':
        optimize_db()
    elif args.action == 'init':
        init_tables()
    elif args.action == 'reset-admin':
        reset_admin_password()
