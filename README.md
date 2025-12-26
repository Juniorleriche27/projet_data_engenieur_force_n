# Projet Zindi - Data Engineer Force N

Ce projet nettoie et fusionne des donnees utilisateurs et transactions pour un challenge de detection de fraude.
Le script masque les informations sensibles (PII) et produit un CSV final avec un ordre de colonnes strict.

## Fichiers
- `Blackbox_cleaner1.py` : script principal (fonction `clean_data`).

## Installation

```bash
pip install -r requirements.txt
```

## Utilisation

```python
from Blackbox_cleaner1 import clean_data

clean_data(
    users_path="data/users.json",
    transactions_path="data/transactions.json",
    output_path="output/clean_transactions.csv"
)
```

## Sortie attendue
Le CSV final contient ces colonnes dans cet ordre :

```
ID, user_id, amount, timestamp, payment_method, is_fraud,
first_name, last_name, email, account_created, national_id,
internal_notes, City, Country
```

Toutes les valeurs sont converties en chaines de caracteres.

## Notes
- Dates au format : `DD/MM/YYYY HH:MM:SS`
- PII masque : email et identifiant national
- Les fichiers d'entree ne sont pas versionnes dans GitHub
