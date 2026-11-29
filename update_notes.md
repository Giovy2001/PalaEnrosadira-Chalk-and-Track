# UPDATE #25 - Gestione utenti per gli admin ✅

    [x] Nel profilo admin compare un secondo pulsante stretch, "Gestione
        utenti", con le stesse icone di "Richieste di recupero" ma tinta
        terziaria (avorio) invece che blu
    [x] Nuova pagina `/admin/users` (solo admin): unisce due account eliminando
        quello sorgente e trasferendo vie, bozze foto, punti e blocchi
        completati; colore e token dell'account di destinazione restano invariati
    [x] L'operazione è una singola transazione SQL (`sql_admin.merge_account`):
        se qualsiasi passaggio fallisce, nessun dato viene modificato
    [x] Codici di accesso e richieste di recupero del vecchio account vengono
        revocati, così un nome riutilizzato non eredita credenziali valide
    [x] I nuovi account nascono con un hash token casuale: un vecchio token
        firmato non può più autenticare un nome ricreato (utile per rinominare)
    [x] Conferma esplicita lato server: non si può eliminare il proprio account
        admin; 400 per account inesistenti, uguali o conferma mancante
    [x] Nuovi test funzionali e guard (stile admin, due pulsanti, modulo)

# UPDATE #24 - Pagina codice di trasferimento rinnovata ✅

    [x] La pagina del codice di trasferimento usa ora la stessa grammatica
        visiva delle schermate admin e di recupero: eyebrow con icona, titolo
        accessibile, scheda risultato con badge, codice in risalto e
        pulsante copia a tutta larghezza
    [x] Nuovo foglio dedicato `static/css/transfer.css`, senza toccare gli
        stili condivisi del profilo
    [x] Il pulsante copia aggiorna solo l'etichetta: l'icona resta visibile
        anche dopo "Copiato" o il fallback di selezione (vale anche per l'admin)
    [x] Nuovi test di guardia per layout e comportamento del pulsante

# UPDATE #23 - Nome utente immutabile ✅

    [x] Rimosso il modulo "Aggiorna nome" dal profilo: il nome utente viene
        mostrato in sola lettura e non è più modificabile dopo la creazione
    [x] Rimosso anche il relativo ramo POST di `/profile` (non rinominava
        alcun record, ma permetteva di cambiare identità): ora la pagina
        accetta solo GET
    [x] Invariati trasferimento tra dispositivi, recupero profilo e creazione
        utente; aggiornati i commenti resi obsoleti

# UPDATE #22 - Admin può gestire tutte le vie ✅

    [x] `require_author` considera anche gli admin configurati: modifica nome,
        grado, descrizione, prese ed eliminazione consentite su vie altrui
    [x] Vista blocco: gli admin vedono gli stessi strumenti dell'autore, con
        intestazione "Strumenti amministratore" e gestione bete abilitata
    [x] In modifica il selettore "Pubblica come" resta nascosto: l'autore
        originale non viene cambiato e non compare una select vuota
    [x] Utenti non admin continuano a ricevere 403 sulle vie altrui
    [x] Nuovi test di copertura per modifica, prese, eliminazione e bete

# UPDATE #21 - Area admin sistemata graficamente ✅

    [x] Accesso all'area admin nel profilo: pulsante pieno con sfondo secondario,
        icone e bordi arrotondati, distaccato dal testo e dagli altri controlli
    [x] Selettore colore del profilo più spaziato, con hover e stato attivo
    [x] Elenco richieste: schede con avatar, stato colorato e azioni allineate;
        contatore richieste e stato vuoto con messaggio dedicato
    [x] Dettaglio richiesta: dati in riquadri leggibili, note separate e
        decisioni affiancate con icone di conferma/rifiuto
    [x] Esito approvazione: codice in risalto, pulsante copia e indicazioni chiare
    [x] Titoli di pagina rimossi dalle schermate admin (mantenuti solo per gli
        screen reader) e selettore "Pubblica come" reso blocco admin riconoscibile
    [x] Nuovi test di guardia per la UI admin e stili condivisi

# UPDATE #20 - Bozze foto e lente prese ✅

    [x] Nuova tabella `pending_images`: ogni foto caricata e non finalizzata
        diventa una bozza con autore e data, visibile nella fase "Seleziona foto"
    [x] Bozze riprendibili dalla fase prese e scartabili con verifica di autore;
        la foto non viene cancellata se è già usata da una via
    [x] Finalizzazione: rimossa solo la bozza, l'immagine resta perché ora è
        referenziata dalla route
    [x] Cron di pulizia più sicuro: mai cancellate route, solo bozze scadute e
        blob orfani con almeno 7 giorni di età (`PENDING_IMAGE_TTL_DAYS`)
    [x] Pulizia annullata se l'elenco immagini è vuoto o la paginazione incompleta
    [x] Lente di ingrandimento fissa (120 px) per la presa selezionata: foto
        ingrandita + anello + constraint, visibile in creazione e modifica
    [x] Schermata di caricamento foto rivista: spaziature coerenti tra stepper,
        errori, input, messaggi, pulsanti e bozze; hint più leggibili, input
        file con bordo tratteggiato e focus visibile
    [x] Finalizzazione: gli admin possono scegliere qualsiasi utente come
        tracciatore della via; nome, grado e punti vengono attribuiti
        all'utente selezionato, con validazione lato server

# UPDATE #19 - Vista blocco e legenda ✅

    [x] Pinch-zoom riabilitato nella vista del blocco: `touch-action` sovrascritto
        solo dentro `.route-hero`, mantenendo il drag bloccato in creazione
    [x] Legenda sempre su due colonne separate ("Colori" e "Lettere"), anche su
        telefono, con pannelli distinti e intestazioni dedicate
    [x] Nav: dimensione del testo e gap impostati su 0 per ridurre lo spazio tra
        l'icona e il testo

# UPDATE #18 - Allineamenti UI ✅

    [x] Bottom nav: icona abbassata e distanziata dall'etichetta di una dimensione
        del testo (1em), con il gruppo spostato verso il basso nel pulsante
    [x] Spaziatura superiore uniforme in tutte le tab: gestita dalla shell (.page),
        con annullamento dei margini del primo figlio e hero via ancora a filo
    [x] Titoli rimossi anche da "Seleziona prese" e "Finalizza blocco"
    [x] Profilo: rimossa la causa reale del disallineamento (`.panel + .panel`
        aggiungeva un margine alla seconda cella); etichette e valori ora partono
        dalla stessa quota; "Punteggio" allineato alla cima dell'immagine profilo

# UPDATE #17 - Rifiniture UI ✅

    [x] Titoli rimossi dalle tab Esplora, Crea (fase 1) e Archivio per una UI più pulita
    [x] Bottom nav: icone rialzate e target più alti, senza sovrapposizione col testo
    [x] Profilo: le due celle statistiche ora hanno sempre la stessa altezza
    [x] Dettaglio blocco: foto a tutto schermo senza bordi con fade verso lo sfondo,
        "Segna come completato" a piena larghezza, pulsanti autore con sfondo e centrati
    [x] Creazione blocco: Annulla/Continua con stessa forma, Presa/Finalizza affiancati,
        spaziatura corretta tra le intestazioni dei campi

# UPDATE #16 - Design system The Vertical Tactical ✅

    [x] `design.md` aggiunto come fonte di verità: token riconciliati, regole
        No-Line, tonal layering, gradiente anodizzato e scale tipografiche
    [x] Palette riscritta in `palette.css` (surface, on-*, fixed, raggi, spaziature,
        ombra calda, 8 colori profilo ricalibrati) e icone PWA rigenerate
    [x] Shell condivisa: Arimo, grain al 2%, selezione testo ripristinata,
        focus-visible e bottom nav senza bordi
    [x] Componenti comuni in `components.css`: bottoni primary/secondary/ghost/danger,
        card con titolo sovrapposto, alert, chip, grade badge, stepper e legenda
    [x] UI uniforme su esplora, archivio, profilo, auth/admin, creazione in 3 step,
        dettaglio via in modalità scura e pagine di errore con layout condiviso
    [x] Bete modificate inline senza `prompt()`; prese e legenda usano gli stessi
        token semantici
    [x] `static/css/index.css` rimosso (non linkato); nuovi test di guardia del
        design system; pytest 154 test e verify_deploy superati

# UPDATE #15 - Fase 7: Test, CI e documentazione ✅

Completata sul branch `unstable`.

    [x] Test pytest: CRUD SQL completo (utenti, route, prese e bete), validazione
        input HTTP (creazione/modifica route, login/logout, completamenti, bete),
        autorizzazione (modifica/eliminazione/completamento/profilo) e cleanup
        cron funzionale (orfani, safety check, modalità remota forzata)
    [x] GitHub Actions: Python 3.12, dipendenze pinnate installate esplicitamente
        da requirements.txt/requirements-dev.txt, syntax check, verifica della
        configurazione di rilascio e pytest; concurrency e permessi minimi
    [x] `scripts/verify_deploy.py`: controllo di versioni pinnate, workflow CI,
        vercel.json, .env.example, documentazione, igiene git e — con
        `--require-env` — delle variabili sensibili prima del deploy
    [x] Documentazione aggiornata: readme con configurazione Vercel/CLI, branch
        protetti e checklist di verifica; TODO storici riconciliati con lo stato
        reale e promesse non mantenute rimosse dallo scope attivo
    [x] Procedura operatore per env Vercel e branch protection (richiede accesso
        al progetto Vercel/GitHub: non eseguibile dal solo repository)
    [x] Verifica finale: pytest (132 test), compileall, `node --check` e script
        di deploy

---

# UPDATE #14 - Fase 6: Manutenzione e qualità frontend ✅

Completata sul branch `unstable`.

    [x] Template base condiviso: tutte le pagine usano `{% extends "base.html" %}`,
        nav estratta in `templates/partials/bottom_nav.html`, CSS `input.css`
        linkato una sola volta e script di configurazione spostati nel blocco
        `<head>` (nessun inline script nel `<body>`)
    [x] JavaScript in closure con esportazione esplicita su `window` e guardie
        `typeof`/elemento mancante in holds, bete e profilo; rimosso lo script
        obsoleto `static/js/username.js` (identità localStorage)
    [x] CSS ripulito: nessuna variabile `--tw-*` non definita, nessuna
        dichiarazione invalida (`grid-template-rows`, `line-height` in px),
        `touch-action: none` limitato a `#holdContainer`, pulsante "Torna"
        limitato a `.back`, media query mobile per Archivio ed Esplora
    [x] Python ripulito: import inutilizzati rimossi, docstring e annotation
        del tipo di ritorno su tutte le funzioni del codice applicativo,
        corretto il typo in `_checked_username` e l'abort importato a livello
        modulo
    [x] Rimosso il passaggio inutile di `grades` alla pagina route; nessun
        file `.pyc` tracciato (già coperto da `.gitignore`)
    [x] Test pytest: layout condiviso, script/asset JS, guardie, CSS,
        docstring/annotation e import inutilizzati (84 test totali)

---

# UPDATE #13 - Fase 5: Esplora, Archivio, Bete e nav ✅

Completata sul branch `unstable`, insieme ai residui delle fasi 1-2.

    [x] Esplora: helper del feed testabile (recenti in testa, coda mescolata),
        esclusione dei completati, caso vuoto e toggle a schermo intero
    [x] Archivio: ricerca approssimata opzionale con difflib (nessuna estensione
        SQL, compatibile con Turso), date ISO mostrate nelle card, filtri conservati
    [x] Bete: UI e endpoint JSON per aggiunta/modifica/eliminazione; autore della
        route come policy, verifica di appartenenza anti-IDOR, limiti di lunghezza
    [x] Bottom nav con stato attivo contestuale anche in `use_condition` e nelle
        pagine route
    [x] Residui fasi 1-2: sessione con utente eliminato respinta, validazione di
        `/backend_search_routes` (400 invece di 500), cron accetta anche
        l'header letterale `x-vercel-cron`
    [x] Test pytest: feed/fuzzy/bete/nav, validazione search, header cron
        (70 test totali)

---

# UPDATE #12 - Fase 4: creazione/modifica route robusta ✅

Completata sul branch `unstable`. La maggior parte della fase era già presente; sono stati chiusi i residui di validazione, upload, URL e messaggi d'errore.

    [x] Prese serializzate su submit, coordinate/dimensioni numeriche e finite;
        almeno una presa richiesta sia in creazione sia in modifica
    [x] holdId inizializzato dalle prese caricate, pointercancel e release del
        pointer capture; posizione delle prese esistenti corretta in modifica
    [x] Upload: whitelist MIME/formato Pillow, Image.verify(), errori visibili
        (400/413) e delete con containment del percorso locale
    [x] Sessione di creazione scaduta segnalata in UI invece di redirect silenzioso
    [x] URL generati con url_for nei template; URL JS iniettati dal server
    [x] Errori UI con role="alert": niente alert()/console.error nei flussi coinvolti
    [x] Test pytest: MIME/corrupt/oversized upload, prese non finite, modifiche
        vuote, path traversal, asset UI (43 test totali)

---

# FIX - CSS della bottom nav e dell'archivio mancanti

    [x] Ripristinato `static/css/bottom-nav.css` (linkato da base.html ma assente):
        nav fissa in basso, voci allineate, stato attivo e safe-area iOS
    [x] Ripristinato `static/css/home/archive.css` (_linked_ ma assente)
    [x] Test che verifica che tutti i CSS linkati dalle pagine pubbliche siano serviti

---

# FIX - Creazione blocco bloccata al passaggio prese → nome

    [x] `auth.restore_from_request()` non riscrive più la sessione quando il token
        inviato dal form è già quello autenticato: non cancella più
        `pending_image_url` e `pending_holds` durante il flusso di creazione
    [x] `login()` conserva lo stato temporaneo quando l'identità resta la stessa;
        lo ripulisce solo in caso di cambio utente
    [x] Test end-to-end: upload → prese → finalizza → salvataggio → archivio

---

# UPDATE #11 - Fase 3: profilo e statistiche reali ✅

Completata sul branch `unstable`. La logica dati era già presente; sono stati ripristinati gli asset mancanti e aggiunti test di accettazione.

    [x] Grado salvato in creazione/modifica e mostrato nel profilo (mappa gradi
        condivisa dal server tramite `window.GRADES`)
    [x] Blocchi completati e "I miei blocchi" letti dal DB, con stati vuoti espliciti
    [x] Punti assegnati una sola volta per completamento e `last_seen_date` aggiornato
    [x] Ripristinato `static/css/palette.css` (linkato ma assente): ciclo colore 0→7→0
        con swatch, avatar, favicon, icone PWA e manifest per colore sincronizzati
    [x] Generate icone mancanti (PWA + 8 profili) via `scripts/generate_icons.py`
    [x] Manifest completo (`name`, `start_url`, `scope`, display standalone)
    [x] Zero immagini esterne Stitch nelle pagine del profilo
    [x] Test pytest: asset/PWA, punteggio una sola volta, gradi, limiti colore,
        profilo da dati server (33 test totali)

---

# UPDATE #10 - Fase 2: identità e autorizzazione server-side ✅

Completata sul branch `unstable`, con verifica delle difese già presenti e chiusura dei residui lato UI/validazione.

    [x] Sessione Flask firmata + token opaco firmato; localStorage solo preferenza UI/cache
    [x] Identità del server injectata in `window.APP_USER`: nav e profilo non leggono più
        il nome utente da localStorage come fonte di verità; il profilo attende il
        ripristino asincrono della sessione prima di decidere se redirectare
    [x] Token non accettato più nella query string (solo header, form e sessione)
    [x] require_author su /route_<id> POST, /edit_route_<id> e /edit_holds_<id>
    [x] Verifica esistenza utente nel DB a ogni richiesta autenticata
    [x] Username non vuoto, unico, max 40 caratteri e senza caratteri di controllo;
        errori visibili nelle pagine di creazione/aggiornamento profilo
    [x] Nessun auto-submit del nome a ogni tasto; invio solo tramite pulsante
    [x] Whitelist color_id (0-7); get_profile risponde JSON anche per utente assente
    [x] Test pytest: token in query ignorato, sessione senza token, autorizzazione
        su prese, colore altrui bloccato, username lungo rifiutato (28 test totali)

---

# UPDATE #9 - Fase 1: fondamenta dati affidabili ✅

Completata sul branch `unstable`. Il grosso della fase era già presente; sono stati chiusi i gap rimasti e aggiunti i test di accettazione.

    [x] Migrazioni versionate e idempotenti (schema_migrations, ora alla versione 4)
    [x] PRAGMA foreign_keys=ON e ON DELETE CASCADE su holds/betas, con ricostruzione
        delle tabelle esistenti senza perdita di dati (migrazione 4)
    [x] Indici su routes.author, routes.creation_date, holds.route_id, betas.route_id
    [x] Transazioni con rollback su add_route, add_holds, edit_holds, del_route
    [x] del_route rimuove anche le bete; immagine eliminata solo dopo il commit
    [x] Date ISO 8601, whitelist degli UPDATE dinamici, 404 per route inesistente
    [x] JSON di prese/immagine passato via POST body e sessione, non più in query string
    [x] Test pytest: ordinamento cronologico, cascade delle FK, rollback, idempotenza
        delle migrazioni e upgrade da schema storico (22 test totali)

---

# UPDATE #8 - Deploy, sicurezza e completamento funzionalità ✅

Completato sul branch `develop`. Dettagli nel piano: `~/.opencode/plan/chalk-and-track-piano-completamento.md`.

    [x] Sblocco deploy: main.py riscritto (nessun TypeError), modalità DB scelta prima della connessione
    [x] Configurazione centralizzata in settings.py + app factory in app.py
    [x] Endpoint /health
    [x] Cron /api/database_cleanup protetto con CRON_SECRET e force modalità remota
    [x] .gitignore versionato; .pyc rimossi da git; token da ruotare su Vercel
    [x] Dipendenze pinnate (requirements.txt / requirements-dev.txt)
    [x] Migrazioni versionate e idempotenti (schema_migrations): NON serve più droppare le tabelle
    [x] Transazioni con rollback; del_route rimuove anche bete e immagini
    [x] Date ISO 8601; get_route inesistente → 404
    [x] Identità server-side (sessione + token firmato); require_author su modifica/eliminazione
    [x] Whitelist color_id e username; get_profile gestisce utente inesistente
    [x] Profilo reale: punti, gradi, blocchi creati e completati dal DB
    [x] Grado aggiunto al salvataggio e alla modifica
    [x] Creazione/modifica prese robusta (submit, pointercancel, hold_id, size numerico)
    [x] Esplora e Archivio funzionanti con filtri
    [x] Betas: CRUD corretto, endpoint JSON di inserimento/modifica/eliminazione e UI
    [x] Template base condiviso, nav su tutte le pagine, CSS ripulito, manifest PWA completato
    [x] Test pytest (18 test) + GitHub Actions CI
    [x] readme.md aggiornato

    [x] Funzionalità fuori dallo scope iniziale, ora chiuse:
        [x] Ricerca fuzzy nell'archivio (difflib, opzionale)
        [x] Feed fullscreen stile TikTok per Esplora
        [ ] Accettazione obbligatoria delle condizioni d'uso: rimossa dallo
            scope (pagina informativa presente, nessun gate all'iscrizione)

---

# UPDATE #2.5 - GitHub Restyling
    this will be merged to main with update #3

    [x] Create readme
    [x] Rename to PalaEnrosadira - Chalk & Track


TODO UPDATE #3 - App sections rework

    [x] IMPORTANTE: Sono state fatte molte modifiche agli script del database, bisogna controllare tutte le volte che venivano chiamate le funzioni
    [x] Aggiungere abilità di usare progression_id "zone" e constraint_id "only_hand","only_foot","foot","only_volume","no_volume","normal"


    [x] Inserire nel databse tutte le cose necessarie per la nuova app
        [x] users
            [x] creare una nuova table users
            [x] user_id, user_name, user_icon, user_color, creation_date, last_seen_date, points, serialized_completed_routes
            [x] Test delle funzionalità
        [x] betas
            [x] creare una nuova table betas
            [x] beta_id, route_id, title, body
            [x] Foreign reference alla route (come holds)
        [x] routes
            [x] aggiungere difficoltà (opzionale)
            [x] Foreign reference a user_id
        [x] holds
            [x] rinominare use e type per essere più comprensibili
            [x] valutare di aggiungere altre informazioni

    [x] Palette comune definita in CSS (`:root`) e sincronizzata col profilo

    [x] Implementate le quattro sezioni della bottom nav:
        [x] Esplora: feed reale dei blocchi (con casualità e vista fullscreen)
        [x] Crea: visibile solo con identità validata lato server
        [x] Archivio: filtri, ricerca approssimata e date ISO
        [x] Profilo: icona, colore e statistiche lette dal database

    [x] Icona del sito, favicon e manifest PWA presenti
    [x] `localStorage` usa `chalk_and_track_username` solo come preferenza UI;
        l'identità autorevole è sessione/token lato server


TODO UPDATE #4 - Rework Route creation

    [x] Creation in tre passaggi confermata (foto → prese → dettagli)
    [x] Scroll riattivato e zoom disabilitato solo su `#holdContainer`
    [x] Drag delle prese con `pointercancel` e rilascio del pointer capture

    [ ] Idee esplorative NON pianificate (non sono promesse di rilascio):
        [ ] Processing immagine lato client e fase unica "pagina lunga"
        [ ] Zoom con gesture pizzicata e cambio tipo con long-press
        [ ] Foto scurita/desaturata, contorni colorati e targhette vincoli
        [ ] Drag continuo fuori dall'immagine / de-selezione assistita


TODO UPDATE #5 - Archivio

    [x] Filtri per autore / nome / difficoltà implementati
    [x] Ricerca intelligente con difflib (refusi e accenti), opzionale


TODO UPDATE #6 - Esplora

    [x] Solo blocchi non completati dall'utente autenticato
    [x] Esplora esclusivamente a schermo intero, senza vista griglia
    [x] Feed stile TikTok: swipe/scorri verticale per cambiare blocco
    [x] Blocco casuali senza fine: al termine la sequenza ricomincia
    [x] Foto intera e centrata, senza scroll né zoom
    [x] Titolo, tracciatore e pulsante per aprire la visualizzazione completa
    [x] Stato vuoto esplicito con invito a creare un blocco


TODO UPDATE #7 - pulizia del codice

    [x] JS con guardie e import/utility verificati: nessun `console.error`
    [x] Template base, CSS e JS riordinati; script obsoleti rimossi
    [x] Type hints e docstring su tutte le funzioni del codice applicativo
    [x] Commenti obsoleti su cookie/query string rimossi
    [x] Convenzioni di nome riviste dove necessario
    [x] Cache Python e `.pyc` non tracciati da git
