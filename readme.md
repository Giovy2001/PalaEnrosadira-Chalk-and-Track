# 🧗 Chalk & Track

Web app semi-ufficiale di **PalaEnrosadira** per tracciare, esplorare e condividere blocchi di boulder in palestra.

---

## Funzionalità

### 👤 Utenti
- Creazione profilo e accesso mediante token firmato, con sessione lato server.
- Profilo con punti, tag in base al punteggio, grado più elevato e blocchi creati/completati.
- Cambio colore del profilo (8 colori) sincronizzato con il database.
- Trasferimento del profilo tra dispositivi con codice monouso (utile per l'app aggiunta a Home su iOS).
- Recupero ownership con richiesta approvata o rifiutata dagli admin configurati in `ADMIN_USERS`.
- Admin: pubblicazione di blocchi per conto di qualsiasi utente, con attribuzione dei punti al tracciatore scelto.

### 🧩 Blocchi di Boulder
- Creazione in tre passaggi: foto → prese → nome/grado/descrizione.
- Foto caricate ma non finalizzate restano come bozze: riprendi o scarta dalla fase foto.
- Selezione e drag delle prese con tipologia (start, middle, zone, top) e vincoli (piede, solo mani, ecc.).
- Grado opzionale, modificabile in seguito.
- Visualizzazione dettagli con legenda e bete: gli utenti autenticati possono aggiungerle, solo l'autore del blocco può modificarle ed eliminarle.
- Modifica ed eliminazione riservate all'autore (verifica lato server).

### 🔍 Esplora e Archivio
- Feed dei blocchi recenti, con esclusione di quelli già completati e vista a schermo intero.
- Archivio con filtri per nome, autore e difficoltà, ricerca approssimata opzionale e date ISO.
- Punti e storico dei completamenti aggiornati automaticamente.

---

## Tech Stack

**Backend**: Python 3.12, Flask (application factory), libsql (SQLite locale / Turso), Vercel Blob, Pillow.

**Frontend**: HTML + Jinja2 (template base condiviso), CSS statici, JavaScript vanilla.

**Deploy**: Vercel serverless (`@vercel/python`), cron settimanale di pulizia delle bozze scadute e dei blob orfani.

---

## Sviluppo locale

```bash
python -m venv .venv
.\.venv\Scripts\activate        # Windows
pip install -r requirements-dev.txt
cp .env.example .env            # compilare SECRET_KEY (obbligatoria anche in locale)
python main.py                  # http://127.0.0.1:8080
```

Il file `.env` viene caricato automaticamente all'avvio. Le variabili già
presenti nella shell hanno la priorità su quelle del file; su Vercel non serve
un `.env`: le variabili vanno configurate nel pannello del progetto.

La modalità locale viene rilevata da `APP_ENV=local` (predefinito fuori da Vercel).
Il database locale si trova in `static/local_database/sql_database.db`.
Per azzerarlo: `python static/local_database/wipe_database.py`.
Le icone PWA e quelle dei 8 colori profilo si rigenerano con `python scripts/generate_icons.py`.

### Test e verifiche

```bash
pip install -r requirements-dev.txt
python -m pytest -q
python scripts/verify_deploy.py
```

I test usano un database temporaneo e non toccano mai i dati locali.
`verify_deploy.py` controlla dipendenze pinnate, workflow CI, `vercel.json`,
`.env.example` e documentazione; con `--require-env` verifica anche le variabili
sensibili presenti nella shell.

---

## Deploy su Vercel

### Variabili d'ambiente

Configurare queste variabili nel progetto Vercel (Environment Variables), per
Production e Preview. Su Vercel `APP_ENV` non serve: `main.py` rileva
automaticamente l'ambiente serverless e usa Turso + Blob.

| Variabile | Descrizione |
|---|---|
| `SECRET_KEY` | Segreto per sessioni e token (obbligatorio) |
| `TURSO_DATABASE_URL` | URL del database Turso |
| `TURSO_AUTH_TOKEN` | Token di autenticazione Turso |
| `BLOB_READ_WRITE_TOKEN` | Token di Vercel Blob |
| `CRON_SECRET` | Segreto per il cron di pulizia; se vuoto il cron è disabilitato |
| `PENDING_IMAGE_TTL_DAYS` | Giorni di grazia prima che bozze e blob orfani siano eliminati (default 7) |
| `ALLOW_LEGACY_CLAIM` | `1` solo per la migrazione una tantum dei profili senza token, poi `0` |
| `ADMIN_USERS` | Username separati da virgole autorizzati ad approvare i recuperi profilo e a pubblicare vie per conto di altri utenti; se vuoto l'area admin è disabilitata |

Generare i segreti con:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Da dashboard: **Project Settings → Environment Variables**. In alternativa, con
Vercel CLI (richiede il login e i permessi sul progetto):

```bash
vercel env add SECRET_KEY production
vercel env add TURSO_DATABASE_URL production
vercel env add TURSO_AUTH_TOKEN production
vercel env add BLOB_READ_WRITE_TOKEN production
vercel env add CRON_SECRET production
```

Non committare mai i valori reali: `.env` è ignorato da git e `.env.example`
contiene solo segnaposto vuoti. Se un token è già stato esposto, ruotarlo.

### Branch protetto e verifica

- Collegare il deploy di produzione a un branch protetto (`main`, oppure
  `develop` se è quello scelto come produzione); `unstable` è solo di sviluppo.
- Su GitHub proteggere il branch richiedendo il passaggio del job `quality`
  della CI (syntax check, verifica configurazione e pytest) prima del merge.
- Dopo il merge, verificare il deploy con `GET /health`: deve rispondere
  `{"status":"ok"}`.
- Il cron `/api/database_cleanup` è chiamato da Vercel con il segreto configurato;
  senza `CRON_SECRET` risponde 401 e non cancella nulla.

Prima di un deploy manuale, con le variabili esportate nella shell:

```bash
python scripts/verify_deploy.py --require-env
```

Le migrazioni dello schema vengono applicate automaticamente all'avvio
(`scripts/database_sql/migrations.py`): non è più necessario droppare le tabelle a mano.

---

## Sicurezza

- L'identità non si basa più su `localStorage`: le scritture richiedono una sessione
  Flask o un token firmato (`itsdangerous`) associato all'utente nel database.
- `localStorage` conserva solo una preferenza di interfaccia e il token per
  ripristinare la sessione dopo un cold start.
- Modifica/eliminazione delle route sono protette da `require_author()` lato server.
- Cron di pulizia protetto da `CRON_SECRET` (header `Authorization: Bearer ...`, `x-vercel-cron`, `x-vercel-cron-secret` o `x-cron-secret` con valore uguale al segreto).
- Nessun segreto è versionato: vedere `.env.example` e `.gitignore`.
