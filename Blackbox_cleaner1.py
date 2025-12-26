"""
Simple data cleaning script for the Zindi fraud detection challenge.

Goal:
- Clean and standardize user + transaction data
- Mask PII (email, national ID)
- Return a merged CSV with a strict column order

Constraints:
- Only use: pandas, numpy, re, json, dateutil.parser, pathlib
- No print or visual output
- All output values must be strings
- Dates formatted as DD/MM/YYYY HH:MM:SS
"""

import pandas as pd
import numpy as np
import re
import json
from dateutil.parser import parse
from pathlib import Path


# -------------------------
# Helpers
# -------------------------

def _safe_str(value):
    """Return a safe string without None/NaN."""
    if value is None:
        return ''
    if isinstance(value, float) and np.isnan(value):
        return ''
    return str(value)


def _format_date(value):
    """Format date to DD/MM/YYYY HH:MM:SS. Empty if invalid."""
    s = _safe_str(value).strip()
    if s == '':
        return ''
    try:
        dt = parse(s, dayfirst=True, fuzzy=True)
        return dt.strftime('%d/%m/%Y %H:%M:%S')
    except Exception:
        return ''


def _mask_email(value):
    """Mask email: first letter + ****@domain. Empty if invalid."""
    s = _safe_str(value).strip().lower()
    if s == '':
        return ''
    if '@' not in s:
        return ''
    local, domain = s.split('@', 1)
    if local == '':
        local_masked = '****'
    else:
        local_masked = local[0] + '****'
    return local_masked + '@' + domain


def _mask_national_id(value):
    """Keep first 3 digits + XXXX. Empty if not enough digits."""
    s = _safe_str(value).strip()
    if s == '':
        return ''
    digits = re.sub(r'[^0-9]', '', s)
    if len(digits) >= 3:
        return digits[:3] + 'XXXX'
    return ''


def _load_json_df(path_str):
    """Load a JSON file into a DataFrame. Return empty DF if failed."""
    try:
        return pd.read_json(path_str, orient='records')
    except Exception:
        try:
            with open(path_str, 'r', encoding='utf-8') as f:
                txt = f.read().strip()
                if txt == '':
                    return pd.DataFrame()
                data = json.loads(txt)
                return pd.DataFrame(data)
        except Exception:
            return pd.DataFrame()


def _rename_columns(df, mapping):
    """Rename columns based on normalized names."""
    cols_norm = {}
    for col in df.columns:
        norm = re.sub(r'[^a-z0-9]', '', col.lower())
        cols_norm[norm] = col

    rename_map = {}
    for target, candidates in mapping.items():
        if target in df.columns:
            continue
        for cand in candidates:
            cand_norm = re.sub(r'[^a-z0-9]', '', cand.lower())
            if cand_norm in cols_norm:
                rename_map[cols_norm[cand_norm]] = target
                break

    if rename_map:
        return df.rename(columns=rename_map)
    return df


def _extract_city_country(value):
    """Extract city, country from dict or string."""
    if isinstance(value, dict):
        return _safe_str(value.get('city', '')), _safe_str(value.get('country', ''))

    s = _safe_str(value).strip()
    if s == '':
        return '', ''

    try:
        parsed = json.loads(s)
        if isinstance(parsed, dict):
            return _safe_str(parsed.get('city', '')), _safe_str(parsed.get('country', ''))
    except Exception:
        pass

    if ',' in s:
        parts = [p.strip() for p in s.split(',', 1)]
        city = parts[0]
        country = parts[1] if len(parts) > 1 else ''
        return city, country

    return '', ''


# -------------------------
# Main function
# -------------------------

def clean_data(users_path: str, transactions_path: str, output_path: str) -> pd.DataFrame:
    """
    Clean, standardize, and merge users.json and transactions.json.

    Inputs:
    - users_path, transactions_path: JSON input files
    - output_path: CSV output path

    Output:
    - Final DataFrame (all values as strings)
    """

    # Load
    users = _load_json_df(users_path)
    tx = _load_json_df(transactions_path)

    # Normalize columns
    user_map = {
        'user_id': ['user_id', 'userid', 'customer_id', 'customerid'],
        'first_name': ['first_name', 'firstname', 'given_name', 'givenname'],
        'last_name': ['last_name', 'lastname', 'surname', 'familyname'],
        'email': ['email', 'email_address', 'e-mail'],
        'account_created': ['account_created', 'created_at'],
        'national_id': ['national_id', 'id_number', 'idnumber'],
        'internal_notes': ['internal_notes', 'internalnotes', 'notes', 'note'],
        'location': ['location'],
        'city': ['city'],
        'country': ['country']
    }

    tx_map = {
        'tx_id': ['tx_id', 'txid', 'transaction_id', 'transactionid', 'id'],
        'user_id': ['user_id', 'userid', 'customer_id', 'customerid'],
        'amount': ['amount', 'amt', 'value'],
        'timestamp': ['timestamp', 'time', 'transaction_time', 'transactiontime'],
        'payment_method': ['payment_method', 'paymentmethod', 'payment'],
        'is_fraud': ['is_fraud', 'isfraud', 'fraud']
    }

    users = _rename_columns(users, user_map)
    tx = _rename_columns(tx, tx_map)

    # Ensure user_id
    if 'user_id' not in users.columns:
        users['user_id'] = ''
    if 'user_id' not in tx.columns:
        tx['user_id'] = ''

    # Ensure tx_id
    if 'tx_id' not in tx.columns:
        tx['tx_id'] = ['TXN{:05d}'.format(i) for i in range(len(tx))]

    # Standardize IDs
    users['user_id'] = users['user_id'].apply(lambda x: _safe_str(x).upper().strip())
    tx['user_id'] = tx['user_id'].apply(lambda x: _safe_str(x).upper().strip())
    tx['tx_id'] = tx['tx_id'].apply(lambda x: _safe_str(x).upper().strip())

    # Remove duplicates
    users = users.drop_duplicates(subset=['user_id'], keep='first')
    tx = tx.drop_duplicates(subset=['tx_id'], keep='first')

    # Location handling
    if 'location' in users.columns:
        cities = []
        countries = []
        for v in users['location'].tolist():
            cty, ctr = _extract_city_country(v)
            cities.append(cty)
            countries.append(ctr)
        users['City'] = cities
        users['Country'] = countries
        users = users.drop(columns=['location'])

    if 'city' in users.columns and 'City' not in users.columns:
        users['City'] = users['city']
    if 'country' in users.columns and 'Country' not in users.columns:
        users['Country'] = users['country']

    # Ensure user columns
    for col in ['first_name', 'last_name', 'email', 'account_created', 'national_id', 'internal_notes', 'City', 'Country']:
        if col not in users.columns:
            users[col] = ''

    users['first_name'] = users['first_name'].apply(lambda x: _safe_str(x).strip().title())
    users['last_name'] = users['last_name'].apply(lambda x: _safe_str(x).strip().title())

    # Ensure tx columns
    for col in ['amount', 'timestamp', 'payment_method', 'is_fraud']:
        if col not in tx.columns:
            tx[col] = ''

    # is_fraud to int 0/1
    def _to_int_flag(value):
        s = _safe_str(value).strip().lower()
        if s in ('1', 'true', 'yes', 'y'):
            return 1
        try:
            return int(float(s)) if s != '' else 0
        except Exception:
            return 0

    tx['is_fraud'] = tx['is_fraud'].apply(_to_int_flag)

    # payment_method normalization
    tx['payment_method'] = tx['payment_method'].apply(
        lambda x: re.sub(r'[_\-]+', ' ', _safe_str(x)).title().strip()
    )

    # amount numeric
    def _safe_amount(value):
        s = _safe_str(value).strip()
        if s == '':
            return 0.00
        try:
            val = float(s)
            if np.isfinite(val) and val >= 0:
                return round(val, 2)
            return 0.00
        except Exception:
            return 0.00

    tx['amount'] = tx['amount'].apply(_safe_amount)

    # Merge
    merged = pd.merge(tx, users, on='user_id', how='left', suffixes=('_tx', '_user'))

    # ID column name
    if 'tx_id' in merged.columns:
        merged = merged.rename(columns={'tx_id': 'ID'})
    if 'ID' not in merged.columns:
        merged['ID'] = merged.index.map(lambda i: 'TXN{:05d}'.format(i))

    # Mask PII
    merged['email'] = merged.get('email', '').apply(_mask_email)
    merged['national_id'] = merged.get('national_id', '').apply(_mask_national_id)

    # Format dates
    merged['timestamp'] = merged.get('timestamp', '').apply(_format_date)
    merged['account_created'] = merged.get('account_created', '').apply(_format_date)

    # Required order
    required_order = [
        'ID', 'user_id', 'amount', 'timestamp', 'payment_method', 'is_fraud',
        'first_name', 'last_name', 'email', 'account_created', 'national_id',
        'internal_notes', 'City', 'Country'
    ]

    for col in required_order:
        if col not in merged.columns:
            merged[col] = ''

    final_df = merged[required_order].copy()

    # Final string conversion
    def _format_amount_value(value):
        try:
            return '{:.2f}'.format(float(value))
        except Exception:
            return '0.00'

    final_df['amount'] = final_df['amount'].apply(_format_amount_value)
    final_df['is_fraud'] = final_df['is_fraud'].apply(
        lambda x: '1' if str(x).strip() in ('1', 'True', 'true') else '0'
    )

    for col in final_df.columns:
        if col in ('amount', 'is_fraud'):
            continue
        final_df[col] = final_df[col].apply(lambda v: _safe_str(v).strip())

    final_df = final_df.replace({'nan': ''})
    final_df = final_df[final_df['ID'].astype(str).str.strip() != ''].reset_index(drop=True)

    # Save
    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    final_df.to_csv(str(out_path), index=False)

    return final_df

"""End of module."""
